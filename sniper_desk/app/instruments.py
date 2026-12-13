# Daftar instrumen Sniper Desk. Menambah instrumen = menambah satu baris di INSTRUMENTS.
# status: LIVE (mesin sinyal + order jalan), RISET (sedang diuji backtest), IDE (belum mulai).
# stage: jumlah tahap di STAGES yang sudah selesai. Order nyata hanya untuk LIVE (lolos backtest 2 tahun).
from . import db

STAGES = ['Data harga 2 tahun', 'Backtest strategi', 'Lolos uji (untung 2024–25 dan 2026, di atas acak)', 'Live di aplikasi']

INSTRUMENTS = [
    dict(id='XAU', name='Emas', code='XAUUSD', status='LIVE', stage=4, symbol='GOLDi',
         note='5 strategi lolos backtest 2 tahun; order otomatis 0,01 lot di akun cent E-Global.'),
    dict(id='BTC', name='Bitcoin', code='BTCUSD', status='RISET', stage=0,
         note='Calon strategi: P1 · PDH breakout, T1 · Turtle breakout 55/20, Pola ganda. B1 dan SMT tidak cocok (khas emas).',
         next='Haris: ekspor data BTC M1 sejak 2024.01.01 dari MT5 (Ctrl+U → Bars → Export Bars), taruh di Documents/trade/data_btc/.'),
    dict(id='XAG', name='Perak', code='XAGUSD', status='IDE', stage=0,
         note='Ada di MT5 E-Global; jalurnya sama dengan Bitcoin (ekspor data → backtest).'),
    dict(id='NAS', name='Nasdaq 100', code='NAS100', status='IDE', stage=0,
         note='Biasanya ada di MT5 broker CFD; jalurnya sama dengan Bitcoin.'),
    dict(id='OIL', name='Minyak WTI', code='USOIL', status='IDE', stage=0,
         note='Biasanya ada di MT5 broker CFD; jalurnya sama dengan Bitcoin.'),
    dict(id='ETF', name='ETF', code='ETF', status='IDE', stage=0,
         note='Umumnya tidak ada di broker CFD: riset bisa dari data publik, order nyata butuh broker saham.'),
    dict(id='IDX', name='Saham Indonesia', code='IDX', status='IDE', stage=0,
         note='Tidak ada di broker CFD: riset bisa dari data publik, order nyata butuh broker saham Indonesia.'),
]


def summary():
    """Daftar instrumen + angka ringkas untuk yang LIVE (harga, sinyal aktif, posisi bot)."""
    c = db.conn(); st = db.kv_get('state', {}) or {}
    out = []
    for x in INSTRUMENTS:
        d = dict(x, stages=STAGES)
        if x['status'] == 'LIVE':
            d['price'] = st.get('price') if x['id'] == 'XAU' else None
            d['active'] = c.execute("SELECT COUNT(*) FROM signals WHERE status='aktif' AND source!='riwayat' AND inst=?",
                                    (x['id'],)).fetchone()[0]
            d['open'] = c.execute("SELECT COUNT(*) FROM orders WHERE state='buka' AND inst=?", (x['id'],)).fetchone()[0]
        out.append(d)
    return out
