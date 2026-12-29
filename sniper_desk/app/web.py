# Dashboard web: 7 menu (Beranda, Sinyal, Chart, Data, Jurnal, Backtest, Pengaturan) + API JSON.
import asyncio
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse

from fastapi import Body, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response

from . import backtest, config, db, orders
from .engine.core import nyoff, wib_s

app = FastAPI(title='Sniper XAU Desk')
STATIC = os.path.join(os.path.dirname(__file__), 'static')
NOCACHE = {'Cache-Control': 'no-cache'}   # halaman selalu dicek ke server: tampilan baru langsung terpakai, sesi habis langsung ke /masuk


@app.middleware('http')
async def auth(request: Request, call_next):
    if request.url.path in ('/api/feed', '/api/ea/poll', '/api/ea/report'):
        # EA di VPS Windows: masuk dengan kunci rahasia FEED_TOKEN, bukan kata sandi dashboard
        tok = request.headers.get('x-feed-token', '')
        if not (config.FEED_TOKEN and secrets.compare_digest(tok, config.FEED_TOKEN)):
            return Response(status_code=401)
        return await call_next(request)
    if config.DASH_PASSWORD and request.url.path != '/masuk':
        # masuk lewat halaman /masuk (kue sesi 30 hari); kotak sandi bawaan browser tidak dipakai lagi karena Chrome kadang tidak menampilkannya
        ok = sesi_ok(request.cookies.get(COOKIE))
        h = request.headers.get('authorization', '')
        if not ok and h.startswith('Basic '):
            try:
                u, _, p = base64.b64decode(h[6:]).decode().partition(':')
                ok = sandi_ok(u, p)
            except Exception:
                ok = False
        if not ok:
            if request.url.path.startswith('/api/'):
                return JSONResponse({'error': 'belum masuk'}, status_code=401)
            return RedirectResponse('/masuk', status_code=303)
    return await call_next(request)


COOKIE = 'sxd_masuk'
MASUK_HARI = 30
GAGAL = {}                                        # alamat -> waktu salah sandi (rem tebak sandi: 10 kali per 15 menit)


def sandi_ok(u, p):
    return secrets.compare_digest(u.strip().lower().encode(), config.DASH_USER.lower().encode()) and \
        secrets.compare_digest(p.encode(), config.DASH_PASSWORD.encode())


def sesi_token(exp):
    """Tanda masuk = batas waktu + tanda tangan dari kata sandi dasbor (sandi diganti = semua sesi keluar)."""
    sig = hmac.new(config.DASH_PASSWORD.encode(), f'{config.DASH_USER}|{exp}'.encode(), hashlib.sha256).hexdigest()
    return f'{exp}.{sig}'


def sesi_ok(tok):
    exp = (tok or '').partition('.')[0]
    return exp.isdigit() and int(exp) > time.time() and secrets.compare_digest(tok.encode(), sesi_token(int(exp)).encode())


@app.get('/masuk')
def masuk_page():
    return FileResponse(os.path.join(STATIC, 'masuk.html'), headers=NOCACHE)


@app.post('/masuk')
async def masuk(request: Request):
    ip = request.headers.get('cf-connecting-ip') or (request.client.host if request.client else '?')
    now = time.time()
    xs = [t for t in GAGAL.get(ip, []) if t > now - 900]
    if len(xs) >= 10:
        return RedirectResponse('/masuk?tunggu=1', status_code=303)
    f = urllib.parse.parse_qs((await request.body()).decode(errors='ignore'))
    if config.DASH_PASSWORD and sandi_ok((f.get('user') or [''])[0], (f.get('pass') or [''])[0]):
        GAGAL.pop(ip, None)
        r = RedirectResponse('/', status_code=303)
        r.set_cookie(COOKIE, sesi_token(int(now) + MASUK_HARI * 86400), max_age=MASUK_HARI * 86400, httponly=True,
                     samesite='lax', secure='https' in request.headers.get('cf-visitor', ''))
        return r
    GAGAL[ip] = xs + [now]
    await asyncio.sleep(1)
    return RedirectResponse('/masuk?salah=1', status_code=303)


@app.get('/keluar')
def keluar():
    r = RedirectResponse('/masuk', status_code=303)
    r.delete_cookie(COOKIE)
    return r


def sig_dict(r):
    d = dict(r)
    d['side_w'] = 'BELI' if d['side'] > 0 else 'JUAL'
    d['entry_wib'] = wib_s(d['t_entry'], '%a %d %b %H:%M')
    d['exit_wib'] = wib_s(d['exit_t'], '%a %d %b %H:%M') if d['exit_t'] else None
    d['r20'] = round(d['r'] * 20, 1) if d['r'] is not None else None
    d['float20'] = round(d['float_r'] * 20, 1) if d['float_r'] is not None else None
    d['sen'] = round(d['r'] * d['sl_dist'], 1) if d['r'] is not None and d['sl_dist'] else None          # sen per 0,01 lot
    d['float_sen'] = round(d['float_r'] * d['sl_dist'], 1) if d['float_r'] is not None and d['sl_dist'] else None
    o = db.conn().execute('SELECT id, side, state, open_px, ticket, profit_sen, reason, msg FROM orders WHERE sig_id=?', (d['id'],)).fetchone()
    if o:                                         # order nyata bot untuk sinyal ini (0,01 lot cent: $1 gerak = 1 sen)
        o = dict(o, state_w=orders.STATE.get(o['state'], o['state']))
        if o['state'] == 'buka' and o['open_px']:
            last = db.conn().execute("SELECT c FROM candles WHERE sym='XAU' AND tf='M1' ORDER BY t DESC LIMIT 1").fetchone()
            o['run_sen'] = round(o['side'] * (last['c'] - o['open_px']), 1) if last else None
    d['order'] = o
    return d


@app.get('/')
def index():
    return FileResponse(os.path.join(STATIC, 'index.html'), headers=NOCACHE)


@app.get('/lama')
def index_lama():
    """Tampilan lama, cadangan selama masa transisi tampilan baru."""
    return FileResponse(os.path.join(STATIC, 'lama.html'), headers=NOCACHE)


@app.post('/api/ide')
def ide_strategi(body: dict = Body(default={})):
    """Ide strategi dari tombol Ajukan strategi: disimpan dan dikabarkan ke Telegram, diuji lewat chat dengan Claude."""
    from . import notify
    text = str(body.get('text') or '').strip()[:2000]
    if not text:
        return dict(ok=False)
    xs = (db.kv_get('ide_strategi') or [])[-99:]
    xs.append(dict(t=int(time.time()), text=text))
    db.kv_set('ide_strategi', xs)
    notify.send(f'Ide strategi baru dari aplikasi:\n{text}')
    return dict(ok=True, n=len(xs))


@app.get('/api/beranda')
def beranda():
    st = db.kv_get('state', {}) or {}
    act = db.conn().execute("SELECT * FROM signals WHERE status='aktif' AND source!='riwayat' ORDER BY t_entry DESC").fetchall()
    now = st.get('now') or int(time.time() // 60)
    cal = [dict(e, wib=wib_s(e['t'], '%a %d %b %H:%M')) for e in (db.kv_get('calendar', []) or []) if now - 60 <= e['t'] <= now + 36 * 60]
    return dict(state=st, now_wib=wib_s(now, '%a %d %b %Y %H:%M'), active=[sig_dict(r) for r in act], calendar=cal,
                mode=config.MODE, telegram=bool(config.TG_TOKEN and config.TG_CHAT), oanda=bool(config.OANDA_TOKEN), auto_trade=orders.enabled(),
                modal=float(db.setting('modal', config.MODAL)))


@app.get('/api/signals')
def signals(status: str = '', limit: int = 100, riwayat: int = 0):
    q = 'SELECT * FROM signals WHERE 1=1' + ('' if riwayat else " AND source!='riwayat'")
    a = []
    if status == 'aktif':
        q += " AND status='aktif'"
    elif status == 'selesai':
        q += " AND status!='aktif'"
    rows = db.conn().execute(q + ' ORDER BY t_entry DESC LIMIT ?', a + [limit]).fetchall()
    return [sig_dict(r) for r in rows]


@app.post('/api/signal/{sid}/taken')
def taken(sid: int, body: dict = Body(default={})):
    db.conn().execute('UPDATE signals SET taken=1, taken_px=? WHERE id=?', (body.get('price'), sid))
    db.conn().commit()
    return dict(ok=True)


@app.get('/api/candles')
def candles(tf: int = 60, n: int = 200, inst: str = 'XAU'):
    st = db.kv_get('state', {}) or {}
    if inst != 'XAU':                         # pasar non-LIVE: candle dari kolom chart di daftar instrumen (tanpa sinyal & level bot)
        from .instruments import INSTRUMENTS
        x = next((x for x in INSTRUMENTS if x['id'] == inst), {})
        sym, ctf = x.get('chart'), x.get('chart_tf', 'H1')
        if not sym:
            return dict(bars=[], signals=[], levels=[])
        if ctf == 'H1':
            tf = max(tf, 60)
        now = db.last_t(sym, ctf) or 0
        rows = db.candles(sym, ctf, now - min(n * tf, 160 * 1440), now)
        st = {}
    else:
        now = st.get('now') or db.last_t('XAU', 'M1') or 0
        rows = db.candles('XAU', 'M1', now - min(n * tf, 160 * 1440), now)
    out = {}
    for r in rows:
        b = (r['t'] + nyoff(r['t']) + 360) // 1440 if tf == 1440 else r['t'] // tf
        x = out.get(b)
        if x is None:
            out[b] = [r['t'], r['o'], r['h'], r['l'], r['c']]
        else:
            x[2] = max(x[2], r['h']); x[3] = min(x[3], r['l']); x[4] = r['c']
    bars = [dict(time=v[0] * 60 + 7 * 3600, open=v[1], high=v[2], low=v[3], close=v[4]) for v in out.values()][-n:]
    t_from = bars[0]['time'] // 60 - 420 if bars else now
    sigs = db.conn().execute("SELECT * FROM signals WHERE t_entry>=? AND source!='riwayat' ORDER BY t_entry", (t_from,)).fetchall() if inst == 'XAU' else []
    return dict(bars=bars, signals=[sig_dict(r) for r in sigs], levels=st.get('levels', []))


@app.get('/api/candles/trade')
def candles_trade(t0: int, t1: int):
    """Candle emas di sekitar satu trade (menit UTC masuk & keluar) untuk chart contoh di halaman strategi: ukuran candle dipilih
    supaya tampil sekitar 40-120 candle, ditambah sedikit candle sebelum masuk dan sesudah keluar."""
    span = max(t1 - t0, 30)
    tf = next((x for x in (1, 5, 15, 30, 60, 240, 1440) if span / x <= 90), 1440)
    pad = max(10 * tf, span // 6)
    rows = db.candles('XAU', 'M1', t0 - pad, t1 + pad)
    out = {}
    for r in rows:
        b = (r['t'] + nyoff(r['t']) + 360) // 1440 if tf == 1440 else r['t'] // tf
        x = out.get(b)
        if x is None:
            out[b] = [b * tf if tf < 1440 else r['t'], r['o'], r['h'], r['l'], r['c']]
        else:
            x[2] = max(x[2], r['h']); x[3] = min(x[3], r['l']); x[4] = r['c']
    hi = max((r['h'] for r in rows if t0 <= r['t'] <= t1), default=None)
    lo = min((r['l'] for r in rows if t0 <= r['t'] <= t1), default=None)
    return dict(tf=tf, hi=hi, lo=lo, bars=[dict(time=v[0] * 60 + 7 * 3600, open=v[1], high=v[2], low=v[3], close=v[4]) for v in out.values()])


@app.get('/api/data')
def data():
    c = db.conn()
    g = c.execute('SELECT * FROM gld ORDER BY date DESC LIMIT 21').fetchall()
    y = c.execute('SELECT * FROM y2 ORDER BY date DESC LIMIT 61').fetchall()
    gld = dict(date=g[0]['date'], tonnes=g[0]['tonnes'], ch20=round((g[0]['tonnes'] / g[20]['tonnes'] - 1) * 100, 2)) if len(g) > 20 and g[20]['tonnes'] else None
    y2 = dict(date=y[0]['date'], val=y[0]['val'], ch60=round(y[0]['val'] - y[60]['val'], 2)) if len(y) > 60 else None
    st = db.kv_get('state', {}) or {}
    return dict(xmkt=db.kv_get('xmkt', {}), btc=db.kv_get('btc'), cot=db.kv_get('cot', []), calendar=db.kv_get('calendar', []),
                gld=gld, y2=y2, context=st.get('context'), mode=config.MODE)


@app.get('/api/instruments')
def instrument_list():
    from . import instruments
    return instruments.summary()


@app.get('/api/jurnal')
def jurnal(riwayat: int = 0, inst: str = ''):
    q = "SELECT * FROM signals WHERE status!='aktif'" + ('' if riwayat else " AND source!='riwayat'") + (' AND inst=?' if inst else '')
    rows = [sig_dict(r) for r in db.conn().execute(q + ' ORDER BY exit_t', [inst] if inst else []).fetchall()]
    tr = [dict(r20=r['r20'] or 0, sen=r['sen'] or 0, exit_t=r['exit_t'], kind=r['kind'], cls=r['cls']) for r in rows]
    out = dict(all=backtest.stats(tr), progress=len(rows), target=100, rows=list(reversed(rows)), sen=backtest.sen_block(tr))
    out['kind_cls'] = backtest.kind_cls(tr)
    for key in ('kind', 'cls'):
        g = {}
        for t in tr:
            g.setdefault(t[key], []).append(t)
        out[key] = {k: {x: v for x, v in backtest.stats(v).items() if x != 'curve'} for k, v in g.items()}
    return out


@app.post('/api/backtest')
def run_backtest(body: dict = Body(default={})):
    """Jalankan backtest dan simpan hasilnya (tombol Jalankan / Perbarui sampai hari ini)."""
    try:
        return backtest.run_and_save(body.get('kinds'), body.get('start', '2024-07-01'), body.get('end') or None,
                                     body.get('max_class', 'VERY HIGH'))
    except Exception as e:
        return JSONResponse(dict(error=str(e)), status_code=500)


@app.get('/api/backtests')
def list_backtests(limit: int = 30):
    rows = db.conn().execute('SELECT id, created, params, summary FROM backtests ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    return [dict(id=r['id'], created=wib_s(r['created'] // 60, '%Y-%m-%d %H:%M'), params=json.loads(r['params']),
                 summary=json.loads(r['summary'])) for r in rows]


@app.get('/api/backtests/{bid}')
def get_backtest(bid: int):
    r = db.conn().execute('SELECT * FROM backtests WHERE id=?', (bid,)).fetchone()
    if not r:
        return JSONResponse(dict(error='tidak ada'), status_code=404)
    out = json.loads(r['result'])
    out.update(id=r['id'], params=json.loads(r['params']), created=wib_s(r['created'] // 60, '%Y-%m-%d %H:%M'))
    return out


@app.get('/api/backtests/{bid}/trades')
def backtest_trades(bid: int, kind: str = '', cls: str = '', side: int = 0, status: str = '', year: str = '',
                    page: int = 0, per: int = 15, fk: str = ''):
    """Trade satu backtest dengan filter; database hanya mengirim satu halaman, ringkasan dihitung di SQL."""
    c = db.conn()
    w, a = ['bt_id=?'], [bid]
    for col, v in (('kind', kind), ('cls', cls), ('status', status), ('yr', year)):
        if v:
            w.append(f'{col}=?'); a.append(v)
    if side:
        w.append('side=?'); a.append(1 if side > 0 else -1)
    where = ' AND '.join(w)
    per = max(1, min(per, 100))
    sm = c.execute(f'SELECT COUNT(*) n, SUM(r20>0) win, SUM(r20) total, SUM(CASE WHEN r20>0 THEN r20 ELSE 0 END) pos, '
                   f'SUM(CASE WHEN r20<0 THEN -r20 ELSE 0 END) neg FROM backtest_trades WHERE {where}', a).fetchone()
    sm_sen = c.execute(f'SELECT SUM(sen) s FROM backtest_trades WHERE {where}', a).fetchone()['s']
    rows = c.execute(f'SELECT * FROM backtest_trades WHERE {where} ORDER BY t_entry DESC LIMIT ? OFFSET ?',
                     a + [per, max(0, page) * per]).fetchall()
    fw, fa = ('bt_id=? AND kind=?', (bid, fk)) if fk else ('bt_id=?', (bid,))   # fk: pilihan saring khusus satu strategi (halaman strategi)
    facets = {col: [r[0] for r in c.execute(f'SELECT DISTINCT {col} FROM backtest_trades WHERE {fw} ORDER BY 1', fa)]
              for col in ('kind', 'cls', 'status', 'yr')}
    n = sm['n'] or 0
    summary = dict(n=n, win=round(100 * (sm['win'] or 0) / n, 1) if n else None, total=round(sm['total'] or 0, 1),
                   avg=round((sm['total'] or 0) / n, 2) if n else None, pf=round(sm['pos'] / sm['neg'], 2) if sm['neg'] else None,
                   total_sen=round(sm_sen, 1) if sm_sen is not None else None)
    return dict(summary=summary, page=page, per=per, facets=facets,
                # status 'waktu' ditutup di harga penutupan candle terakhir: jam tutupnya = menit candle itu + 1
                rows=[dict(dict(r), when=wib_s(r['t_entry'], '%Y-%m-%d %H:%M'),
                           exit_when=wib_s(r['exit_t'] + (r['status'] == 'waktu'), '%Y-%m-%d %H:%M') if r['exit_t'] else None) for r in rows])


@app.get('/api/strategies')
def strategies():
    """Penjelasan strategi + hasil per strategi dari backtest tersimpan terakhir."""
    from .arsip import ARSIP
    from .strategies import AKTIF, UJI12, UMUM
    r = db.conn().execute('SELECT id, created, result FROM backtests ORDER BY id DESC LIMIT 1').fetchone()
    res = json.loads(r['result']) if r else {}
    last = res.get('kind', {})
    return dict(items=[dict(s, label=f"{s['name']} · {s['tag']}", result=last.get(s['kind']), uji12=UJI12.get(s['kind']), umum=UMUM.get(s['kind'])) for s in AKTIF], sen=res.get('sen'),
                params=json.loads(db.conn().execute('SELECT params FROM backtests WHERE id=?', (r['id'],)).fetchone()['params']) if r else None,
                arsip=[dict(a, result=last.get(a.get('kind'))) for a in ARSIP],
                backtest=dict(id=r['id'], created=wib_s(r['created'] // 60, '%Y-%m-%d %H:%M')) if r else None,
                modal=float(db.setting('modal', config.MODAL)), risk=config.RISK_PCT)   # untuk lot saran di contoh simulasi


@app.post('/api/feed')
def feed(body: dict = Body(default={})):
    """Candle tertutup dari EA SniperFeedWeb. Waktu dalam detik UTC: gold = M1 emas, others = H1 pasar lain, fx = M1 valas."""
    from .instruments import FX
    from .sources.mt5file import OTHERS
    from .sources.replay import server_to_utc
    # EA mengurangi selisih jam server SAAT INI dari semua candle; candle musim panas Eropa jadi meleset 1 jam.
    # Kembalikan ke jam server, lalu ubah ke UTC dengan aturan jam server broker (sama dengan file ekspor).
    st = body.get('status') or db.kv_get('mt5') or {}
    off_min = int(st.get('offset', 3600)) // 60

    def rows(xs):
        return [(server_to_utc(int(r[0]) // 60 + off_min), float(r[1]), float(r[2]), float(r[3]), float(r[4]), int(r[5]), float(r[6]))
                for r in xs if len(r) >= 7]
    n = 0
    if body.get('gold'):
        g = rows(body['gold']); db.put_candles('XAU', 'M1', g); n = len(g)
    for base, xs in (body.get('others') or {}).items():
        sym = OTHERS.get(base + '_H1')
        if sym and xs:
            db.put_candles(sym, 'H1', rows(xs))
    for base, xs in (body.get('fx') or {}).items():
        if base in FX and xs:
            db.put_candles(base, 'M1', rows(xs))
    if body.get('status'):
        db.kv_set('mt5', dict(body['status'], received=int(time.time())))
    return dict(ok=True, gold=n)


@app.get('/api/settings')
def get_settings():
    s = db.kv_get('settings', {}) or {}
    return dict(modal=s.get('modal', config.MODAL), notify_max_class=s.get('notify_max_class', config.NOTIFY_MAX_CLASS),
                quiet_hours=s.get('quiet_hours', config.QUIET_HOURS), mode=config.MODE, oanda=bool(config.OANDA_TOKEN),
                telegram=bool(config.TG_TOKEN and config.TG_CHAT), risk=config.RISK_PCT, mt5=db.kv_get('mt5'),
                auto_trade=orders.enabled(), ea=db.kv_get('ea'), lot=config.ORDER_LOT)


@app.post('/api/settings')
def set_settings(body: dict = Body(default={})):
    s = db.kv_get('settings', {}) or {}
    if 'modal' in body:
        s['modal'] = float(body['modal'])
    if body.get('notify_max_class') in config.CLASSES:
        s['notify_max_class'] = body['notify_max_class']
    if 'quiet_hours' in body:
        s['quiet_hours'] = str(body['quiet_hours'])
    if 'auto_trade' in body:
        if bool(body['auto_trade']) != orders.enabled():
            db.kv_set('auto_changed', dict(on=bool(body['auto_trade']), t=int(time.time()), by='aplikasi'))
        s['auto_trade'] = bool(body['auto_trade'])
    db.kv_set('settings', s)
    return get_settings()


@app.post('/api/ea/poll')
def ea_poll(body: dict = Body(default={})):
    return PlainTextResponse(orders.poll(body))


@app.post('/api/ea/report')
def ea_report(body: dict = Body(default={})):
    return orders.report(body)


@app.get('/api/orders')
def order_list(page: int = 0, inst: str = '', per: int = 15):
    return orders.rows(max(0, page), per=min(max(per, 1), 500), inst=inst)


@app.post('/api/telegram/test')
def telegram_test():
    from . import notify
    return dict(ok=notify.send(f'Tes Sniper XAU Desk ({wib_s(int(time.time() // 60))} WIB): bot tersambung, sinyal akan dikirim ke sini.'))


@app.get('/api/review')
def review_page():
    """Halaman Review: aturan keputusan, angka 7 hari terakhir, arsip review mingguan, buku pengembangan."""
    from . import review
    return review.page()


@app.get('/api/guard')
def guard_status():
    from . import guard
    return guard.status()


@app.post('/api/guard/report')
def guard_report():
    from . import guard, notify
    return dict(ok=notify.send(guard.weekly_text(time.time())))
