# Kompas sesi: rambu arah untuk trading MANUAL Haris di awal sesi Asia, Eropa, Amerika (dan /kompas kapan saja).
# Dasarnya riwayat akun Haris sendiri (17.073 posisi Sep–Nov 2026, modul Aliran transaksi O5): lampu × dorongan 4 jam.
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import db, guard, notify
from .engine.rules import px
from .strategies import label

# (lampu, searah dorongan 4 jam) -> (tanda, catatan riwayat akun)
BUKTI = {('hijau', True): ('✅ LAKUKAN', 'riwayat Anda +$4.960, untung tiap bulan'),
         ('hijau', False): ('➖ netral', 'riwayat Anda +$224, impas'),
         ('kuning', True): ('➖ netral', 'riwayat Anda +$1.443, sedikit untung'),
         ('kuning', False): ('➖ netral', 'riwayat Anda −$335, sedikit rugi'),
         ('merah', True): ('⚠️ hati-hati', 'riwayat Anda −$705, rugi'),
         ('merah', False): ('⛔ HINDARI', 'riwayat Anda −$4.609, rugi tiap bulan')}
# sesi: (nama, kota, jam buka lokal) — jam WIB ikut pergantian musim panas/dingin kota itu
SESI = [('Asia', 'Asia/Tokyo', 9, 0), ('Eropa', 'Europe/London', 8, 0), ('Amerika', 'America/New_York', 8, 0)]
# jam aliran ramai (modul O4): (nama, kota, jam, menit)
RAMAI = [('SGE Shanghai buka', 'Asia/Shanghai', 9, 0), ('LBMA pagi', 'Europe/London', 10, 30),
         ('COMEX buka', 'America/New_York', 8, 20), ('Saham AS buka', 'America/New_York', 9, 30),
         ('LBMA sore', 'Europe/London', 15, 0), ('Fix valas London', 'Europe/London', 16, 0)]


def local_ts(tz, h, m, ref):
    """Detik UTC untuk jam lokal h:m kota tz pada tanggal lokal kota itu saat ref."""
    d = datetime.fromtimestamp(ref, ZoneInfo(tz))
    return int(d.replace(hour=h, minute=m, second=0, microsecond=0).timestamp())


def push4():
    c = db.conn()
    last = c.execute("SELECT t, c FROM candles WHERE sym='XAU' AND tf='M1' ORDER BY t DESC LIMIT 1").fetchone()
    if not last:
        return None, None
    old = c.execute("SELECT c FROM candles WHERE sym='XAU' AND tf='M1' AND t<=? ORDER BY t DESC LIMIT 1", (last['t'] - 240,)).fetchone()
    return last['c'], (round(last['c'] - old['c'], 2) if old else None)


def text(now, title):
    st = db.kv_get('state') or {}; lamps = st.get('lamps') or {}
    price, p4 = push4()
    lines = [title]
    for side, name in ((1, 'BELI'), (-1, 'JUAL')):
        lamp = lamps.get('beli' if side > 0 else 'jual')
        if lamp is None or p4 is None:
            lines.append(f'{name}: belum bisa dinilai (data lampu/harga belum ada)')
            continue
        searah = p4 * side > 0
        tanda, bukti = BUKTI[(lamp, searah)]
        lines.append(f'{name} = {lamp} {"searah" if searah else "melawan"} {tanda} ({bukti})')
    if p4 is not None:
        used = f' · ruang gerak hari ini terpakai {round(100 * (st["day_high"] - st["day_low"]) / st["atr_day"])}%' \
            if st.get('atr_day') and st.get('day_high') is not None else ''
        lines.append(f'Emas {px(price)} · dorongan 4 jam {"naik" if p4 > 0 else "turun"} {guard.nf(abs(p4), 2)} dolar{used}')
    ramai = sorted((t, n) for n, tz, h, m in RAMAI for t in [local_ts(tz, h, m, now)] if now <= t <= now + 6 * 3600)
    lines.append('Jam ramai 6 jam ke depan: ' + (', '.join(f'{n} {guard.wib(t):%H:%M}' for t, n in ramai) if ramai else 'tidak ada'))
    cal = [e for e in (db.kv_get('calendar') or []) if now <= e['t'] * 60 <= now + 6 * 3600]
    lines.append('Rilis berita AS 6 jam ke depan: ' + (', '.join(f'{e["title"]} {guard.wib(e["t"] * 60):%H:%M}'
                                                                 + (' (PENTING)' if e.get('impact') == 'High' else '') for e in cal[:4])
                                                     if cal else 'tidak ada'))
    rows = db.conn().execute("SELECT kind, side, open_px FROM orders WHERE state='buka' ORDER BY id").fetchall()
    if rows:
        lines.append('Posisi bot terbuka: ' + '; '.join(
            f'{label(o["kind"]).split(" · ")[0]} {"BELI" if o["side"] > 0 else "JUAL"} '
            f'({guard.nf(o["side"] * (price - o["open_px"]), 1, True)} sen)' if price and o['open_px'] else label(o['kind']) for o in rows))
    else:
        lines.append('Posisi bot terbuka: tidak ada')
    lines.append('Rambu ini untuk trading manual Anda (riwayat akun Sep–Nov 2026), bukan sinyal bot.')
    return '\n'.join(lines)


def tick(now=None):
    """Dipanggil tiap menit: kirim kompas sekali di tiap pembukaan sesi pada hari pasar buka."""
    now = now or time.time()
    if not guard.market_open(now):
        return
    sent = db.kv_get('kompas_sent') or {}
    for name, tz, h, m in SESI:
        t = local_ts(tz, h, m, now)
        key = f'{name}|{datetime.fromtimestamp(t, ZoneInfo(tz)).date()}'
        if t <= now < t + 30 * 60 and key not in sent:
            sent[key] = int(now)
            db.kv_set('kompas_sent', {k: v for k, v in sent.items() if v > now - 7 * 86400})
            notify.send(text(now, f'Kompas sesi {name} · {guard.wib(now):%H:%M} WIB'))
