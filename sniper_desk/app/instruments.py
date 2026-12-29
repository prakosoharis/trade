# Daftar instrumen Sniper Desk. Menambah instrumen = menambah satu baris di INSTRUMENTS (cat = salah satu CATS).
# status: LIVE (mesin sinyal + order jalan), RISET (sedang diuji backtest), GUGUR (sudah diuji, tidak lolos), DATA (harga broker
# dikumpulkan, belum diuji), IDE (belum mulai).
# stage: jumlah tahap di STAGES yang sudah selesai. Order nyata hanya untuk LIVE (lolos backtest 2 tahun).
from . import db

CATS = ['Komoditas', 'Valas', 'Kripto', 'Indeks', 'Saham', 'ETF']   # urutan kelompok di tampilan

# valas: candle M1 broker dari EA SniperFeedWeb v1.13 (riwayat sejak Jul 2025), dipakai menguji sinyal channel Telegram;
# belum ada strategi bot yang diuji di valas. dig = jumlah desimal harga.
FX = {'EURUSD': ('EUR/USD', 5), 'EURJPY': ('EUR/JPY', 3), 'USDJPY': ('USD/JPY', 3), 'AUDJPY': ('AUD/JPY', 3),
      'GBPUSD': ('GBP/USD', 5), 'GBPJPY': ('GBP/JPY', 3), 'EURGBP': ('EUR/GBP', 5)}
STAGES = ['Data harga 2 tahun', 'Backtest strategi', 'Lolos uji (untung 2024–2025 dan 2026, di atas acak)', 'Live di aplikasi']

INSTRUMENTS = [
    dict(id='XAU', cat='Komoditas', name='Emas', code='XAUUSD', status='LIVE', stage=4, symbol='GOLDi',
         note='13 strategi aktif (diuji 2015–2026); order otomatis 0,01 lot di akun cent E-Global.'),
    dict(id='BTC', cat='Kripto', name='Bitcoin', code='BTCUSDT', status='RISET', stage=3,
         note='Diuji 28 Des 2026 di Binance futures USDT-M (data resmi per menit Jan 2020–Des 2026, fee order pasar 0,05% sekali jalan + funding). '
              'Dari 12 strategi bot, hanya Tren EMA 4 jam yang lolos (tipis): +$82 per 0,001 BTC dalam 7 tahun, untung 5 dari 7 tahun. '
              'Strategi yang sering trade rugi karena fee. Hasil bulanan hampir tidak ikut bot emas (kemiripan +0,07), jadi bagus untuk menyebar risiko.',
         next='Sambungan order ke Binance belum dibangun: menunggu strategi bitcoin kedua lolos atau keputusan Haris. Binance tidak berizin OJK.',
         chart='BTC', chart_tf='M1',   # candle 1 menit Binance futures (sources/binance.py), hanya untuk tampilan
         chart_note='Harga BTCUSDT futures Binance per menit (data publik, diperbarui tiap menit). Tanpa sinyal bot: sambungan order Binance belum dibangun.',
         periode='7 tahun', satuan='usd', biaya='fee 0,05% + funding', ukuran='per 0,001 BTC', min_thn=5,
         riset=[
             {"kind": "EMA4", "n": 286, "menang": 48, "sen": 82, "thn": "5/7", "tanpa10": 10, "x2": 66, "lolos": True},
             {"kind": "T1", "n": 26, "menang": 50, "sen": 53, "thn": "4/7", "tanpa10": -43, "x2": 52, "lolos": False},
             {"kind": "LEVEL", "n": 951, "menang": 24, "sen": 22, "thn": "6/7", "tanpa10": -32, "x2": -29, "lolos": False},
             {"kind": "P1", "n": 743, "menang": 41, "sen": -23, "thn": "3/7", "tanpa10": -74, "x2": -63, "lolos": False},
             {"kind": "TAPS", "n": 1287, "menang": 47, "sen": -51, "thn": "3/7", "tanpa10": -105, "x2": -118, "lolos": False},
             {"kind": "B1", "n": 1376, "menang": 44, "sen": -63, "thn": "2/7", "tanpa10": -103, "x2": -137, "lolos": False},
             {"kind": "POLA GANDA", "n": 1754, "menang": 37, "sen": -86, "thn": "0/7", "tanpa10": -125, "x2": -180, "lolos": False},
             {"kind": "ASIA", "n": 2462, "menang": 37, "sen": -97, "thn": "0/7", "tanpa10": -143, "x2": -224, "lolos": False},
             {"kind": "H4", "n": 2489, "menang": 35, "sen": -102, "thn": "2/7", "tanpa10": -163, "x2": -231, "lolos": False},
             {"kind": "PAGI7", "n": 1933, "menang": 43, "sen": -122, "thn": "0/7", "tanpa10": -183, "x2": -222, "lolos": False},
             {"kind": "MA", "n": 4903, "menang": 30, "sen": -193, "thn": "1/7", "tanpa10": -276, "x2": -444, "lolos": False},
             {"kind": "NAKED", "n": 3401, "menang": 38, "sen": -195, "thn": "1/7", "tanpa10": -253, "x2": -374, "lolos": False}]),
    dict(id='XAG', cat='Komoditas', name='Perak', code='XAGUSD', status='GUGUR', stage=2,
         note='Diuji 28 Des 2026: 13 strategi bot di data perak per menit Jan 2015–Nov 2026 (mesin yang sama dengan emas). '
              'Tanpa biaya untung +23.299 sen per 0,01 lot, tetapi dengan spread $0,03 per ons rugi −16.558 sen; '
              'spread $0,01 pun 0 dari 13 strategi lolos syarat. Biaya perak relatif ±10× emas. '
              'Saat bot emas rugi, perak ikut rugi di 78% bulan, jadi tidak menyebar risiko. Tidak dijalankan bot.',
         chart='XAG_USD', chart_tf='H1',      # candle H1 dari EA harga (sejak Agu 2026), hanya untuk tampilan
         chart_note='Harga per jam dari broker sejak Agustus 2026. Tanpa sinyal bot karena perak tidak lolos uji.',
         periode='12 tahun', satuan='sen', biaya='spread $0,03', ukuran='per 0,01 lot', min_thn=8,
         # hasil uji per strategi (mesin_uji/out/uji_perak_*.txt): sen per 0,01 lot dengan spread $0,03/ons, tahun untung, tanpa 10 trade
         # terbaik, hasil tanpa biaya, dan spread impas ($/ons). Syarat lolos sama dengan emas: untung >= 8/12 tahun, tanpa 10 terbaik, biaya x2.
         # Bitcoin: $ per 0,001 BTC, x2 = hasil bila fee dua kali lipat, lolos = memenuhi semua syarat.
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
] + [
    dict(id=k, cat='Valas', name=nama, code=k, status='DATA', stage=0, dig=dig, chart=k, chart_tf='M1',
         note='Harga per menit dari broker (E-Global) dikumpulkan sejak Juli 2025 untuk menguji sinyal channel Telegram. '
              'Belum ada strategi bot yang diuji di pasangan mata uang ini, jadi tidak ada sinyal dan order.',
         chart_note='Harga per menit dari MT5 broker lewat EA harga. Tanpa sinyal bot.')
    for k, (nama, dig) in FX.items()
] + [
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
        if x.get('chart'):
            r = c.execute('SELECT c FROM candles WHERE sym=? AND tf=? ORDER BY t DESC LIMIT 1', (x['chart'], x.get('chart_tf', 'H1'))).fetchone()
            d['price'] = r['c'] if r else None
        if x['status'] == 'LIVE':
            d['price'] = st.get('price') if x['id'] == 'XAU' else None
            d['active'] = c.execute("SELECT COUNT(*) FROM signals WHERE status='aktif' AND source!='riwayat' AND inst=?",
                                    (x['id'],)).fetchone()[0]
            d['open'] = c.execute("SELECT COUNT(*) FROM orders WHERE state='buka' AND inst=?", (x['id'],)).fetchone()[0]
        out.append(d)
    return out
