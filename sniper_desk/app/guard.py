# Mata Kedua: penjaga kesehatan tiap menit (A1–A11), laporan pagi, dan rapor Sabtu ke Telegram.
# Penjaga hanya melapor; tidak pernah mematikan order otomatis.
import logging
import socket
import ssl
import time
from datetime import datetime, timedelta

from . import config, db, notify, orders
from .engine.core import NY
from .strategies import label

log = logging.getLogger('guard')

NAMES = {'A1': 'EA harga mengirim', 'A2': 'EA order melapor', 'A3': 'MT5 tersambung dan harga emas bergerak',
         'A4': 'Algo Trading menyala', 'A5': 'Sinyal tercatat tepat waktu', 'A6': 'Harga pasar lain masuk akal',
         'A7': 'EA mengambil order', 'A8': 'Posisi MT5 cocok dengan Jurnal', 'A9': 'Situs, domain, dan sertifikat',
         'A10': 'Jadwal rilis AS terbaru', 'A11': 'Margin akun aman'}
GRACE = {'A3': 120, 'A8': 180, 'A9': 900, 'A11': 120}                    # detik rusak berturut-turut sebelum dikabarkan
REMIND = 3600                                     # pengingat tiap 60 menit selama belum pulih
RANGES = {'XAG_USD': ('Perak', 10, 200), 'EUR_USD': ('Euro', 0.5, 2), 'GBP_USD': ('Pound', 0.5, 2.5),
          'USD_JPY': ('Yen', 50, 300), 'USD_CAD': ('Dolar Kanada', 0.8, 2), 'USD_CHF': ('Franc Swiss', 0.4, 2)}
LATE_MIN = {'T1': 90}                             # T1 baru bisa dihitung sesudah candle harian tutup + jeda harian
COST_MAX, DD_MAX, SKIP_MAX = 3.0, 666.0, 0.10     # batas tanda merah rapor (sen per trade, sen, porsi order)
CAL_MAX_H = 13                                    # A10: jadwal ForexFactory diambil ulang tiap 6 jam; lebih dari 13 jam = gagal 2 kali
MARGIN_MIN = 300.0                                # A11: level margin (%) di bawah ini dikabarkan; broker margin call di 50%


def nf(v, d=1, sign=False):
    s = f'{v:{"+" if sign else ""},.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


def ago(sec):
    sec = max(0, int(sec))
    return f'{sec} detik' if sec < 120 else f'{sec // 60} menit' if sec < 7200 else f'{sec // 3600} jam'


def wib(ts):
    return datetime.utcfromtimestamp(ts) + timedelta(hours=7)


BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']


def tgl(ts):
    w = wib(ts)
    return f'{w.day} {BULAN[w.month - 1]}'


def market_open(ts):
    """Emas buka Minggu 18:00 – Jumat 17:00 New York, jeda harian 17:00–18:00, tutup 25 Des dan 1 Jan."""
    d = datetime.fromtimestamp(ts, NY)
    if (d.month, d.day) in ((12, 25), (1, 1)):
        return False
    wd, h = d.weekday(), d.hour
    if wd == 5 or (wd == 6 and h < 18) or (wd == 4 and h >= 17):
        return False
    return h != 17


def is_open(now):
    return market_open(now) and market_open(now - 300)   # 5 menit pertama sesudah buka belum dinilai


# ---------- pemeriksaan ----------
def _cert_days(host):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=10) as s, ctx.wrap_socket(s, server_hostname=host) as t:
        return (ssl.cert_time_to_seconds(t.getpeercert()['notAfter']) - time.time()) / 86400


def site_check(now):
    """A9 (dicek tiap 10 menit, juga saat pasar tutup): situs bisa dibuka dari luar lewat alamat publiknya. Rusak bila tidak terbuka.
    Sisa umur domain & sertifikat hanya ditampilkan sebagai keterangan (tanpa pengingat, atas permintaan Haris 21 Des 2026)."""
    import requests
    cache = db.kv_get('a9') or {}
    if now - cache.get('t', 0) < 600:
        return tuple(cache['res'])
    host = config.SITE_URL.split('//')[-1].split('/')[0]
    try:
        code = requests.get(config.SITE_URL + '/masuk', timeout=20).status_code
    except Exception as e:
        code = type(e).__name__
    try:
        cert = _cert_days(host)
    except Exception:
        cert = None
    dom = (datetime.strptime(config.DOMAIN_EXPIRES, '%Y-%m-%d').timestamp() - now) / 86400 if config.DOMAIN_EXPIRES else None
    up = code == 200
    parts = [f'{host} {"terbuka" if up else f"TIDAK TERBUKA dari luar ({code})"}',
             f'domain habis {config.DOMAIN_EXPIRES} ({int(dom)} hari lagi)' if dom is not None else 'tanggal domain belum diisi',
             f'sertifikat {int(cert)} hari lagi' if cert is not None else 'sertifikat tidak terbaca']
    res = (up, ' · '.join(parts))
    db.kv_set('a9', dict(t=int(now), res=list(res)))
    return res


def checks(now):
    """Hasil A1–A11: ok True (sehat) / False (rusak) / None (tidak dicek), plus keterangan."""
    c = db.conn(); op = is_open(now); auto = orders.enabled()
    mt5 = db.kv_get('mt5') or {}; ea = db.kv_get('ea') or {}; spec = ea.get('spec') or {}
    R = {}
    closed = (None, 'pasar tutup')

    if not op:
        R['A1'] = closed
    else:
        a = now - (mt5.get('received') or 0)
        R['A1'] = (a <= 120, f'kiriman harga terakhir {ago(a)} lalu')

    if not auto:
        R['A2'] = (None, 'order otomatis OFF')
    elif not op:
        R['A2'] = closed
    else:
        a = now - (ea.get('seen') or 0)
        R['A2'] = (a <= 60, f'laporan EA terakhir {ago(a)} lalu')
    ea_alive = ea.get('seen') and now - ea['seen'] <= 60

    if not op:
        R['A3'] = closed
    elif R['A1'][0] is False:
        R['A3'] = (None, 'menunggu EA harga (A1)')
    else:
        lag = int(now // 60) - (db.last_t('XAU', 'M1') or 0)
        if mt5.get('connected') is False:
            R['A3'] = (False, 'MT5 tertulis tidak tersambung ke broker')
        else:
            R['A3'] = (lag <= 3, f'candle emas terakhir {ago(lag * 60)} lalu')

    if not auto:
        R['A4'] = (None, 'order otomatis OFF')
    elif not ea_alive:
        R['A4'] = (None, 'menunggu EA order (A2)')
    else:
        R['A4'] = (spec.get('trade_allowed') is not False, 'menyala' if spec.get('trade_allowed') is not False
                   else 'Algo Trading mati di MT5: order tidak bisa dibuka')

    late = late_signals(now)
    R['A5'] = (not late, f'{len(late)} sinyal telat dalam 24 jam terakhir' if late else 'semua sinyal 24 jam terakhir tepat waktu')

    if not op:
        R['A6'] = closed
    else:
        R['A6'] = others_ok(c)

    R['A9'] = site_check(now)
    R['A10'] = calendar_ok(now)
    R['A11'] = margin_ok(ea, ea_alive)

    if not ea_alive:
        R['A7'] = (None, 'menunggu EA order (A2)')
    else:
        stuck = c.execute("SELECT kind, side, created FROM orders WHERE state='baru' AND created<? ORDER BY id",
                          (now - 120,)).fetchall()
        R['A7'] = (not stuck, 'semua order sudah diambil EA' if not stuck else
                   f'{label(stuck[0]["kind"])} {"BELI" if stuck[0]["side"] > 0 else "JUAL"} belum dibuka EA sejak '
                   f'{ago(now - stuck[0]["created"])} lalu (cek tab Experts: DITAHAN?)')

    if not ea_alive:
        R['A8'] = (None, 'menunggu EA order (A2)')
    else:
        n_db = c.execute("SELECT COUNT(*) FROM orders WHERE state='buka'").fetchone()[0]
        n_mt5 = int(ea.get('positions') or 0)
        R['A8'] = (n_db == n_mt5, f'MT5 {n_mt5} posisi, Jurnal {n_db} order terbuka')
    return R


def calendar_ok(now):
    """A10: jadwal rilis AS minggu ini (ForexFactory) berhasil diambil dalam 13 jam terakhir. Tembus level besar & P1 memakainya untuk
    menghindari rilis besar; tanpa jadwal, bot bisa masuk tepat saat NFP/CPI."""
    at = db.kv_get('calendar_at'); cal = db.kv_get('calendar') or []
    if not at:
        return (False, 'jadwal rilis belum pernah berhasil diambil')
    a = now - at; hi = [x for x in cal if x.get('impact') == 'High']
    nxt = min((x['t'] for x in hi if x['t'] * 60 > now), default=None)
    info = f'diambil {ago(a)} lalu, {len(hi)} rilis bintang 3 minggu ini' + (f', berikutnya {tgl(nxt * 60)} {wib(nxt * 60):%H:%M} WIB' if nxt else '')
    return (a <= CAL_MAX_H * 3600 and bool(cal), info if a <= CAL_MAX_H * 3600 else f'jadwal rilis BASI: {info}')


def margin_ok(ea, alive):
    """A11: level margin akun (ekuitas / margin terpakai) dari EA SniperOrder 1.02. Tanpa posisi terbuka margin = 0 (aman)."""
    if not alive:
        return (None, 'menunggu EA order (A2)')
    if ea.get('margin_level') is None:
        return (None, 'EA SniperOrder belum versi 1.02 (belum melaporkan margin)')
    if not ea.get('margin'):
        return (True, 'tidak ada posisi terbuka')
    lv = float(ea['margin_level'])
    info = f'level margin {nf(lv, 0)}% · ekuitas {nf(ea.get("equity") or 0, 0)} · margin terpakai {nf(ea["margin"], 0)} · {ea.get("positions_all", "?")} posisi di akun'
    return (lv >= MARGIN_MIN, info if lv >= MARGIN_MIN else f'MARGIN TIPIS (batas {nf(MARGIN_MIN, 0)}%, margin call 50%): {info}')


def late_signals(now):
    out = []
    for r in db.conn().execute("SELECT key, kind, side, t_entry, created FROM signals WHERE source!='riwayat' AND created>?",
                               (now - 86400,)).fetchall():
        if r['created'] - r['t_entry'] * 60 > LATE_MIN.get(r['kind'], 15) * 60:
            out.append(dict(r))
    return out


def others_ok(c):
    gold = c.execute("SELECT t, c FROM candles WHERE sym='XAU' AND tf='M1' ORDER BY t DESC LIMIT 1").fetchone()
    bad = []
    for sym, (name, lo, hi) in RANGES.items():
        r = c.execute("SELECT t, c FROM candles WHERE sym=? AND tf='H1' ORDER BY t DESC LIMIT 1", (sym,)).fetchone()
        if r is None:
            bad.append(f'{name} tidak ada data')
        elif not lo <= r['c'] <= hi or (gold and abs(r['c'] - gold['c']) < 0.005 * gold['c']):
            bad.append(f'{name} {nf(r["c"], 4)} tidak masuk akal')
        elif gold and gold['t'] - r['t'] > 180:
            bad.append(f'{name} berhenti sejak {ago((gold["t"] - r["t"]) * 60)} lalu')
    return (not bad, '; '.join(bad) if bad else 'perak dan 5 mata uang wajar')


# ---------- kabar ----------
def tick(now=None):
    now = now or time.time()
    st = db.kv_get('guard') or {}
    res = checks(now)
    for k, (ok, detail) in res.items():
        p = st.get(k) or {}
        e = dict(ok=ok, detail=detail, since=p.get('since', now) if p.get('ok') == ok else now, sent=p.get('sent', 0))
        if ok is False:
            if k == 'A5':
                e['sent'] = _late_alerts(now, p.get('keys', []), e)
            elif not e['sent'] and now - e['since'] >= GRACE.get(k, 0):
                notify.send(f'PERINGATAN {k} · {NAMES[k]}\n{detail}'); e['sent'] = now
            elif e['sent'] and now - e['sent'] >= REMIND:
                notify.send(f'MASIH RUSAK {k} · {NAMES[k]} (sejak {ago(now - e["since"])} lalu)\n{detail}'); e['sent'] = now
        else:
            if ok is True and p.get('ok') is False and p.get('sent') and k != 'A5':
                notify.send(f'PULIH {k} · {NAMES[k]}\n{detail}')
            e['sent'] = 0                         # None (pasar tutup / tidak dicek): diam, dinilai ulang saat buka
        if k == 'A5':
            e['keys'] = [s['key'] for s in late_signals(now)]
        st[k] = e
    st['checked'] = now
    db.kv_set('guard', st)
    _scheduled(now, res)


def _late_alerts(now, seen, e):
    for s in late_signals(now):
        if s['key'] not in seen:
            notify.send(f'PERINGATAN A5 · {NAMES["A5"]}\n{label(s["kind"])} {"BELI" if s["side"] > 0 else "JUAL"} '
                        f'jam masuk {tgl(s["t_entry"] * 60)} {wib(s["t_entry"] * 60):%H:%M} WIB baru tercatat {tgl(s["created"])} {wib(s["created"]):%H:%M} WIB '
                        f'({ago(s["created"] - s["t_entry"] * 60)} terlambat); order otomatis bisa terlewat.')
    return now


def _scheduled(now, res):
    w = wib(now); day = w.strftime('%Y-%m-%d')
    if w.hour == 6 and w.minute >= 30 and market_open(now) and db.kv_get('guard_morning') != day:
        db.kv_set('guard_morning', day); notify.send(morning_text(now, res))
    if w.weekday() == 5 and w.hour == 7 and db.kv_get('guard_week') != day:      # Sabtu 07:00 WIB: pasar sudah tutup
        db.kv_set('guard_week', day); notify.send(weekly_text(now))
    if w.weekday() == 5 and w.hour == 7 and db.kv_get('review_auto') != day:      # Sabtu 07:00 WIB: draf review minggu ini
        db.kv_set('review_auto', day)
        from .review import auto_weekly
        try:
            auto_weekly(now)
        except Exception:
            log.exception('draf review otomatis gagal')


def morning_text(now, res):
    bad = [k for k, (ok, _) in res.items() if ok is False]
    head = (f'Laporan pagi {tgl(now)}: SEHAT, semua pemeriksaan lolos.' if not bad else
            f'Laporan pagi {tgl(now)}: ADA MASALAH di ' + ', '.join(f'{k} ({NAMES[k]})' for k in bad) + '.')
    ea = db.kv_get('ea') or {}; spec = ea.get('spec') or {}; c = db.conn()
    gold = c.execute("SELECT c FROM candles WHERE sym='XAU' AND tf='M1' ORDER BY t DESC LIMIT 1").fetchone()
    day = c.execute("SELECT COUNT(*) n, SUM(profit_sen) s FROM orders WHERE state='tutup' AND close_t>?", (now - 86400,)).fetchone()
    lines = [head,
             f'Emas {nf(gold["c"], 2) if gold else "–"} · order otomatis {"ON" if orders.enabled() else "OFF"} · '
             f'posisi bot terbuka {ea.get("positions", 0)} · saldo {nf(ea.get("balance") or 0, 2)} {spec.get("currency", "")}',
             f'24 jam terakhir: {day["n"]} order selesai, hasil {nf(day["s"] or 0, 1, True)} sen.']
    if not orders.enabled():
        ch = db.kv_get('auto_changed') or {}
        since = f' sejak {tgl(ch["t"])} {wib(ch["t"]):%H:%M} WIB (dimatikan lewat {ch.get("by", "?")})' if ch.get('t') else ''
        lines.append(f'PENGINGAT: order otomatis masih OFF{since}. Ketik /on untuk menyalakan.')
    return '\n'.join(lines)


def weekly_text(now):
    c = db.conn()
    rows = [dict(r) for r in c.execute(
        "SELECT o.kind, o.profit_sen, o.close_t, s.r, s.sl_dist FROM orders o LEFT JOIN signals s ON s.id=o.sig_id "
        "WHERE o.state='tutup' ORDER BY o.close_t").fetchall()]
    for r in rows:
        r['sig'] = r['r'] * r['sl_dist'] if r['r'] is not None and r['sl_dist'] else None   # 0,01 lot cent = 1 sen per $1
    week = [r for r in rows if (r['close_t'] or 0) >= now - 7 * 86400]
    red = []

    def line(name, xs):
        real = sum(r['profit_sen'] or 0 for r in xs); sig = sum(r['sig'] or 0 for r in xs if r['sig'] is not None)
        if xs and abs(sig) >= 3 and real * sig < 0:
            red.append(f'C1 {name}: hasil nyata berlawanan arah dengan sinyal')
        return f'{len(xs)} order · nyata {nf(real, 1, True)} · sinyal {nf(sig, 1, True)} sen'

    out = [f'Rapor mingguan order nyata ({tgl(now - 6 * 86400)}–{tgl(now)})']
    if not rows:
        out.append('Belum ada order selesai.')
    else:
        out += [f'Minggu ini: {line("minggu ini", week)}', f'Total: {line("total", rows)}', 'Per strategi (total):']
        for k in sorted({r['kind'] for r in rows}):
            out.append(f'• {label(k)}: {line(label(k), [r for r in rows if r["kind"] == k])}')
        both = [r for r in rows if r['sig'] is not None]
        cost = sum(r['sig'] - (r['profit_sen'] or 0) for r in both) / len(both) if both else 0
        if cost > COST_MAX:
            red.append(f'C2 biaya+selip {nf(cost, 1)} sen per trade, di atas {nf(COST_MAX, 0)}')
        out.append(f'C2 biaya+selip rata-rata: {nf(cost, 1)} sen per trade (batas {nf(COST_MAX, 0)})')
        eq = pk = 0.0
        for r in rows:
            eq += r['profit_sen'] or 0; pk = max(pk, eq)
        from .review import backtest_dd
        dd_max = backtest_dd()[0] or DD_MAX                  # turun terdalam backtest tersimpan (semua strategi aktif)
        if pk - eq > dd_max:
            red.append(f'C3 turun {nf(pk - eq, 0)} sen dari puncak, melewati patokan backtest {nf(dd_max, 0)}')
        out.append(f'C3 turun dari puncak: {nf(pk - eq, 1)} sen (patokan backtest {nf(dd_max, 0)})')
        bal = (db.kv_get('ea') or {}).get('balance')
        if bal and bal < 2 * dd_max:
            red.append(f'R3 saldo {nf(bal, 0)} sen di bawah 2× turun terdalam backtest ({nf(2 * dd_max, 0)} sen)')
    n_all = c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    n_skip = c.execute("SELECT COUNT(*) FROM orders WHERE state IN ('lewat','gagal')").fetchone()[0]
    why = c.execute("SELECT msg, COUNT(*) n FROM orders WHERE state IN ('lewat','gagal') GROUP BY msg ORDER BY n DESC LIMIT 3").fetchall()
    if n_all and n_skip / n_all > SKIP_MAX:
        red.append(f'C4 {n_skip} dari {n_all} order dilewati/gagal')
    out.append(f'C4 dilewati/gagal: {n_skip} dari {n_all} order' + (' · ' + '; '.join(f'{w["n"]}× {w["msg"] or "tanpa keterangan"}' for w in why) if why else ''))
    out.append('TANDA MERAH:\n' + '\n'.join(red) if red else 'Tidak ada tanda merah.')
    out.append('Bahas di sesi review (kirim "review minggu ini" ke Claude); hasilnya tercatat di aplikasi, menu Hasil → Review mingguan.')
    return '\n'.join(out)


def status():
    st = db.kv_get('guard') or {}
    return dict(checked=st.get('checked'), items=[dict(key=k, name=NAMES[k], ok=(st.get(k) or {}).get('ok'),
                                                       detail=(st.get(k) or {}).get('detail', 'belum dicek'),
                                                       since=(st.get(k) or {}).get('since')) for k in NAMES])
