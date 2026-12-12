# Order otomatis ke akun MT5 lewat EA SniperOrder: satu sinyal = satu order 0,01 lot, SL/TP terpasang di broker.
# EA bertanya ke server tiap beberapa detik (poll), server menjawab baris perintah teks; EA melapor balik (report).
import time
from datetime import datetime, timedelta

from . import config, db, notify
from .engine.core import NY, wib_s
from .engine.rules import px
from .strategies import label

LATE = {'POLA GANDA': 120, 'SMT': 120, 'P1': 30, 'B1': 30, 'T1': 180}   # menit sesudah waktu masuk sinyal
STATE = {'baru': 'menunggu EA', 'buka': 'terbuka', 'tutup': 'selesai', 'lewat': 'dilewati', 'gagal': 'gagal'}


def enabled():
    return bool(db.setting('auto_trade', False))


def friday_close(t):
    """Jumat 16:50 New York berikutnya (detik UTC): posisi harian ditutup sebelum celah akhir pekan, sama dengan backtest."""
    d = datetime.fromtimestamp(t * 60, NY)
    f = (d + timedelta(days=(4 - d.weekday()) % 7)).replace(hour=16, minute=50, second=0, microsecond=0)
    return int(f.timestamp())                     # Jumat sesudah 16:50 -> sudah lewat, order tidak dibuat


def cent(cur):
    """Akun cent: mata uang USC (umum) atau CNT (E-Global)."""
    cur = str(cur or '').upper()
    return cur.startswith('USC') or cur == 'CNT'


def sen(profit, spec):
    """Hasil dalam sen: akun cent sudah sen, akun dolar dikali 100."""
    return profit if cent((spec or {}).get('currency', 'USC')) else profit * 100


def spec_ok(spec):
    """0,01 lot boleh bernilai paling banyak 1 sen per $1 gerak emas."""
    if not spec or not spec.get('value'):
        return False
    v = float(spec['value'])
    usd = v / 100 if cent(spec.get('currency')) else v
    return usd <= 0.0101 and float(spec.get('vol_min') or 0.01) <= config.ORDER_LOT and spec.get('hedging') is not False


def create(s, sid, now):
    """Dipanggil pekerja saat sinyal live baru tercatat."""
    if config.MODE != 'mt5' or not enabled() or now - s['t_entry'] > LATE[s['kind']]:
        return
    max_px = s['entry'] + s['side'] * s['s'] / 3 if s['kind'] in ('POLA GANDA', 'SMT') else 0
    close_at = None if s['kind'] == 'T1' else min(s['tend'] * 60, friday_close(s['t_entry']))
    if close_at is not None and close_at < time.time() + 600:
        return
    c = db.conn()
    c.execute('INSERT OR IGNORE INTO orders (sig_id,sig_key,kind,side,cls,lot,sl,tp,max_px,valid_until,close_at,state,created,updated) '
              'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (sid, f'{s["kind"]}|{s["side"]}|{s["t_entry"]}', s['kind'], s['side'], s['cls'], config.ORDER_LOT, s['sl'], s['tp_px'] or 0,
               max_px, (s['t_entry'] + LATE[s['kind']]) * 60, close_at, 'baru', int(time.time()), int(time.time())))
    c.commit()


def signal_done(sig_key, status):
    """Sinyal selesai karena waktu atau aturan keluar T1 -> minta EA menutup posisinya."""
    if status in ('waktu', 'keluar'):
        c = db.conn()
        c.execute("UPDATE orders SET close_req=1, updated=? WHERE sig_key=? AND state='buka'", (int(time.time()), sig_key))
        c.commit()


def _f(v):
    return f'{v:.2f}' if v else '0'


def poll(body):
    """Laporan singkat EA (akun, simbol, saldo) -> baris perintah untuk EA."""
    spec = body.get('spec') or {}
    ok = spec_ok(spec)
    prev = db.kv_get('ea') or {}
    db.kv_set('ea', dict(spec=spec, ok=ok, balance=body.get('balance'), equity=body.get('equity'), positions=body.get('positions'),
                         seen=int(time.time())))
    if spec and not ok and prev.get('ok', True):
        notify.send(f'Order otomatis DITAHAN: 0,01 lot {spec.get("symbol")} bernilai {spec.get("value")} {spec.get("currency")} '
                    f'per $1 gerak emas (batas 1 sen). Cek akun di MT5.')
    c = db.conn(); now = int(time.time())
    for o in c.execute("SELECT * FROM orders WHERE state='baru' AND valid_until<?", (now,)).fetchall():
        _finish(o, 'lewat', msg='EA tidak mengambil order sebelum batas telat')
    lines = [f'ON|{1 if enabled() and ok else 0}']
    if enabled() and ok:
        for o in c.execute("SELECT * FROM orders WHERE state='baru' ORDER BY id").fetchall():
            lines.append(f'OPEN|{o["id"]}|{o["side"]}|{_f(o["sl"])}|{_f(o["tp"])}|{_f(o["max_px"])}|{o["valid_until"]}|{o["close_at"] or 0}')
    for o in c.execute("SELECT * FROM orders WHERE state='buka'").fetchall():
        lines.append(f'{"CLOSE" if o["close_req"] else "WATCH"}|{o["id"]}|{o["ticket"]}|{o["close_at"] or 0}')
    return '\n'.join(lines) + '\n'


def _finish(o, state, msg=''):
    c = db.conn()
    c.execute('UPDATE orders SET state=?, msg=?, updated=? WHERE id=?', (state, msg, int(time.time()), o['id']))
    c.commit()
    notify.send(f'Order {STATE[state]}: {label(o["kind"])} {"BELI" if o["side"] > 0 else "JUAL"} · {msg}')


def report(body):
    c = db.conn()
    o = c.execute('SELECT * FROM orders WHERE id=?', (int(body.get('id') or 0),)).fetchone()
    if o is None:
        return dict(ok=False)
    ev = body.get('event'); now = int(time.time())
    name = f'{label(o["kind"])} {"BELI" if o["side"] > 0 else "JUAL"}'
    if ev == 'opened' and o['state'] in ('baru', 'lewat', 'gagal'):
        c.execute("UPDATE orders SET state='buka', ticket=?, open_px=?, open_t=?, msg='', updated=? WHERE id=?",
                  (body.get('ticket'), body.get('price'), body.get('time') or now, now, o['id']))
        c.commit()
        lot = f'{o["lot"]:.2f}'.replace('.', ',')
        notify.send(f'Order dibuka: {name} {lot} lot di {px(body.get("price") or 0)}\n'
                    f'SL {px(o["sl"])} · {"TP " + px(o["tp"]) if o["tp"] else "tanpa TP"} · tiket #{body.get("ticket")}')
    elif ev == 'closed' and o['state'] == 'buka':
        spec = (db.kv_get('ea') or {}).get('spec')
        s = round(sen(float(body.get('profit') or 0), spec), 1)
        why = body.get('reason') or ''
        if why == 'EA':                           # EA menutup: waktu habis, atau aturan keluar T1
            why = 'aturan keluar' if o['kind'] == 'T1' else 'waktu habis'
        c.execute("UPDATE orders SET state='tutup', close_px=?, close_t=?, profit=?, profit_sen=?, reason=?, updated=? WHERE id=?",
                  (body.get('price'), body.get('time') or now, body.get('profit'), s, why, now, o['id']))
        c.commit()
        notify.send(f'Order ditutup ({why or "-"}): {name} di {px(body.get("price") or 0)} · hasil {f"{s:+.1f}".replace(".", ",")} sen')
    elif ev in ('skip', 'fail') and o['state'] == 'baru':
        _finish(o, 'lewat' if ev == 'skip' else 'gagal', msg=str(body.get('msg') or '')[:200])
    return dict(ok=True)


def rows(page=0, per=15):
    c = db.conn()
    n = c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
    out = []
    for o in c.execute('SELECT o.*, s.r, s.sl_dist, s.status sig_status FROM orders o LEFT JOIN signals s ON s.id=o.sig_id '
                       'ORDER BY o.id DESC LIMIT ? OFFSET ?', (per, page * per)).fetchall():
        d = dict(o)
        d['when'] = wib_s(d['created'] // 60, '%a %d %b %H:%M')
        d['state_w'] = STATE.get(d['state'], d['state'])
        d['sig_sen'] = round(d['r'] * d['sl_dist'], 1) if d['r'] is not None and d['sl_dist'] else None   # 0,01 lot cent = 1 sen per $1
        out.append(d)
    tot = c.execute("SELECT COUNT(*) n, SUM(profit_sen) s FROM orders WHERE state='tutup'").fetchone()
    return dict(n=n, per=per, rows=out, closed=tot['n'], total_sen=round(tot['s'] or 0, 1),
                open=c.execute("SELECT COUNT(*) FROM orders WHERE state='buka'").fetchone()[0])
