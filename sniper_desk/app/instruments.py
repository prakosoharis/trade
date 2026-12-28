# Daftar instrumen Sniper Desk. Menambah instrumen = menambah satu baris di INSTRUMENTS (cat = salah satu CATS).
# status: LIVE (mesin sinyal + order jalan), RISET (sedang diuji backtest), GUGUR (sudah diuji, tidak lolos), IDE (belum mulai).
# stage: jumlah tahap di STAGES yang sudah selesai. Order nyata hanya untuk LIVE (lolos backtest 2 tahun).
from . import db

CATS = ['Komoditas', 'Kripto', 'Indeks', 'Saham', 'ETF']   # urutan kelompok di tampilan
STAGES = ['Data harga 2 tahun', 'Backtest strategi', 'Lolos uji (untung 2024–25 dan 2026, di atas acak)', 'Live di aplikasi']

INSTRUMENTS = [
    dict(id='XAU', cat='Komoditas', name='Emas', code='XAUUSD', status='LIVE', stage=4, symbol='GOLDi',
         note='13 strategi aktif (diuji 2015–2026); order otomatis 0,01 lot di akun cent E-Global.'),
    dict(id='BTC', cat='Kripto', name='Bitcoin', code='BTCUSD', status='RISET', stage=0,
         note='Calon strategi: P1 · PDH breakout, T1 · Turtle breakout 55/20, Pola ganda. B1 dan SMT tidak cocok (khas emas).',
         next='Haris: ekspor data BTC M1 sejak 2024.01.01 dari MT5 (Ctrl+U → Bars → Export Bars), taruh di Documents/trade/data_btc/.'),
    dict(id='XAG', cat='Komoditas', name='Perak', code='XAGUSD', status='GUGUR', stage=2,
         note='Diuji 28 Des 2026: 13 strategi bot di data perak per menit Jan 2015–Nov 2026 (mesin yang sama dengan emas). '
              'Tanpa biaya untung +23.299 sen per 0,01 lot, tetapi dengan spread $0,03 per ons rugi −16.558 sen; '
              'spread $0,01 pun 0 dari 13 strategi lolos syarat. Biaya perak relatif ±10× emas. '
              'Saat bot emas rugi, perak ikut rugi di 78% bulan, jadi tidak menyebar risiko. Tidak dijalankan bot.',
         chart='XAG_USD',      # candle H1 dari EA harga (sejak Agu 2026), hanya untuk tampilan
         # hasil uji per strategi (mesin_uji/out/uji_perak_*.txt): sen per 0,01 lot dengan spread $0,03/ons, tahun untung, tanpa 10 trade
         # terbaik, hasil tanpa biaya, dan spread impas ($/ons). Syarat lolos sama dengan emas: untung >= 8/12 tahun, tanpa 10 terbaik, biaya x2.
         riset=[
             {"kind": "T1", "n": 31, "menang": 32, "sen": 1578, "tanpa_biaya": 1624, "thn": "5/11", "tanpa10": -1082, "impas": 1.048},
             {"kind": "PAGI7", "n": 2537, "menang": 41, "sen": 1095, "tanpa_biaya": 4901, "thn": "4/12", "tanpa10": -3327, "impas": 0.039},
             {"kind": "GAP", "n": 510, "menang": 46, "sen": 945, "tanpa_biaya": 1710, "thn": "6/12", "tanpa10": -998, "impas": 0.067},
             {"kind": "P1", "n": 1004, "menang": 42, "sen": 718, "tanpa_biaya": 2224, "thn": "5/12", "tanpa10": -856, "impas": 0.044},
             {"kind": "EMA4", "n": 400, "menang": 44, "sen": 644, "tanpa_biaya": 1244, "thn": "4/12", "tanpa10": -2687, "impas": 0.062},
             {"kind": "LEVEL", "n": 1398, "menang": 21, "sen": 197, "tanpa_biaya": 2294, "thn": "5/12", "tanpa10": -1872, "impas": 0.033},
             {"kind": "B1", "n": 1601, "menang": 45, "sen": -918, "tanpa_biaya": 1484, "thn": "2/12", "tanpa10": -3305, "impas": 0.019},
             {"kind": "H4", "n": 3016, "menang": 31, "sen": -1724, "tanpa_biaya": 2800, "thn": "2/12", "tanpa10": -4919, "impas": 0.019},
             {"kind": "POLA GANDA", "n": 2112, "menang": 37, "sen": -1953, "tanpa_biaya": 1215, "thn": "1/12", "tanpa10": -4034, "impas": 0.012},
             {"kind": "TAPS", "n": 1419, "menang": 41, "sen": -2231, "tanpa_biaya": -103, "thn": "2/12", "tanpa10": -3906, "impas": -0.001},
             {"kind": "ASIA", "n": 2895, "menang": 33, "sen": -2456, "tanpa_biaya": 1886, "thn": "1/12", "tanpa10": -4920, "impas": 0.013},
             {"kind": "NAKED", "n": 4154, "menang": 35, "sen": -4760, "tanpa_biaya": 1471, "thn": "1/12", "tanpa10": -7851, "impas": 0.007},
             {"kind": "MA", "n": 5525, "menang": 27, "sen": -7740, "tanpa_biaya": 548, "thn": "1/12", "tanpa10": -12898, "impas": 0.002}]),
    dict(id='NAS', cat='Indeks', name='Nasdaq 100', code='NAS100', status='IDE', stage=0,
         note='Biasanya ada di MT5 broker CFD; jalurnya sama dengan Bitcoin.'),
    dict(id='OIL', cat='Komoditas', name='Minyak WTI', code='USOIL', status='IDE', stage=0,
         note='Biasanya ada di MT5 broker CFD; jalurnya sama dengan Bitcoin.'),
    dict(id='ETF', cat='ETF', name='ETF', code='ETF', status='IDE', stage=0,
         note='Umumnya tidak ada di broker CFD: riset bisa dari data publik, order nyata butuh broker saham.'),
    dict(id='IDX', cat='Saham', name='Saham Indonesia', code='IDX', status='IDE', stage=0,
         note='Tidak ada di broker CFD: riset bisa dari data publik, order nyata butuh broker saham Indonesia.'),
]


def summary():
    """Daftar instrumen + angka ringkas untuk yang LIVE (harga, sinyal aktif, posisi bot)."""
    c = db.conn(); st = db.kv_get('state', {}) or {}
    out = []
    for x in sorted(INSTRUMENTS, key=lambda i: CATS.index(i['cat'])):
        d = dict(x, stages=STAGES)
        if x['status'] == 'LIVE':
            d['price'] = st.get('price') if x['id'] == 'XAU' else None
            d['active'] = c.execute("SELECT COUNT(*) FROM signals WHERE status='aktif' AND source!='riwayat' AND inst=?",
                                    (x['id'],)).fetchone()[0]
            d['open'] = c.execute("SELECT COUNT(*) FROM orders WHERE state='buka' AND inst=?", (x['id'],)).fetchone()[0]
        out.append(d)
    return out
