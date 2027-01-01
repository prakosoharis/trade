# Nama dan penjelasan strategi dalam bahasa sehari-hari (menu Strategi dan label di semua layar).
STRATEGIES = [
    dict(kind='POLA GANDA', name='Pola ganda', tag='Double top / double bottom',
         istilah='Di dunia trading disebut double top (dua puncak, sinyal jual) dan double bottom (dua lembah, sinyal beli): reversal pattern klasik. '
                 '"Leher" = neckline; masuk saat candle close menembus neckline (neckline break). Versi kita terukur: selisih dua puncak maksimal 0,25 ATR H1, '
                 'jarak 5\u201340 candle H1, SL 1,5\u00d7 ATR (ukuran gerak), TP 3R (risk:reward 1:3).',
         gaya='Intraday', chart='H1', arah='Beli atau jual',
         bayangkan='Bola memantul dua kali di plafon yang sama tingginya, lalu jatuh menembus lantai.',
         masuk='Ada dua puncak di chart 1 jam yang tingginya hampir sama (beda kurang dari seperempat gerak per jam) dan berjarak 5 sampai 40 jam. '
               'Lembah di antara keduanya disebut leher. Begitu candle 1 jam menutup di bawah leher: jual. Kebalikannya untuk beli (dua lembah, tembus ke atas).',
         sl='1,5 kali gerak normal per jam.', keluar='TP 3 kali jarak SL (risiko $1 dibayar $3), atau ditutup paling lama 12 jam.',
         kapan='Bagus bila searah arah besar 3 bulan: +$7,3 per trade per $20 risiko (196 trade). Melawan arah besar justru rugi kecil.',
         catatan='Lebih sering kena SL daripada TP, tapi sekali kena TP untungnya tiga kali lipat rugi. Jangan ditutup lebih awal karena takut.'),
    dict(kind='P1', name='P1', tag='PDH breakout',
         istilah='Previous Day High (PDH) breakout: beli saat harga close di atas high hari sebelumnya; keluarga range breakout / Donchian 1 hari. '
                 'BUKAN rally-base-rally (RBR): RBR adalah pola supply-demand (naik, base/konsolidasi, naik lagi) untuk menandai demand zone, '
                 'sedangkan P1 tidak mencari base, hanya menunggu close M15 di atas PDH. Syarat hari dibuka di bawah PDH supaya yang ditangkap benar-benar breakout, bukan gap.',
         gaya='Intraday', chart='M15 (dibaca dari H1)', arah='Beli',
         bayangkan='Pagar setinggi harga tertinggi kemarin. Kalau hari ini harga berhasil melompatinya, pembeli biasanya masih mendorong sampai besok.',
         masuk='Hari ini dibuka di bawah harga tertinggi kemarin, lalu ada candle 15 menit yang menutup di atasnya: beli di awal candle berikutnya. '
               'Satu posisi P1 sekaligus; dilewati di hari NFP, CPI, FOMC.',
         sl='Setengah gerak harian rata-rata (14 hari).', keluar='Tanpa TP, ditutup 24 jam sesudah masuk.',
         kapan='+$7,9 per trade saat arah besar naik dan Fed tidak keras, +$6,9 saat arah besar turun. Saat Fed keras dan arah besar naik: sekitar $0.',
         catatan='Rata-rata untung 1,3 kali rata-rata rugi. Posisi bisa sempat untung besar lalu ditutup rugi karena tanpa TP; ikuti jam keluarnya.'),
    dict(kind='B1', name='B1', tag='Time-based long Asia–Eropa',
         istilah='Time-based entry / session bias: masuk karena jam, bukan karena pola chart. Mirip strategi "Asian session long" atau intraday seasonality: '
                 'memanfaatkan kecenderungan emas naik di sesi Asia\u2013Eropa saat tren besar naik. Dua filter rezim (regime filter): tren 13 minggu dan sikap Fed (hawkish = mati).',
         gaya='Intraday', chart='Waktu (tanpa pola)', arah='Beli',
         bayangkan='Naik bus pagi yang rutenya searah angin: kalau angin mendorong dari belakang, perjalanan lebih mudah.',
         masuk='Beli setiap hari pukul 06:05 WIB, saat pasar emas buka lagi sesudah jeda harian, hanya bila arah besar 3 bulan naik (sejak 22 Des 2026).',
         sl='Setengah gerak harian rata-rata.', keluar='Tanpa TP, ditutup pukul 20:00 WIB (08:00 New York), sebelum sesi Amerika ramai.',
         kapan='Hanya bagus saat arah besar 3 bulan naik dan Fed tidak keras: +$3,2 per trade (410 trade). Di luar itu sekitar $0, jadi risikonya diperkecil ke 0,25% modal.',
         catatan='Sejak 22 Des 2026 hari dengan arah besar turun dilewati otomatis: uji 12 tahun (mesin bot) +2.039 sen per 0,01 lot vs +1.448 '
                 'tanpa saringan, turun terdalam 349 vs 635 sen. Saat Fed keras risikonya tetap diperkecil.'),
    dict(kind='T1', name='T1', tag='Turtle breakout 55/20',
         istilah='Turtle Trading System 2 / Donchian channel breakout: beli saat close di atas Donchian 55 hari, keluar saat close di bawah Donchian 20 hari, '
                 'SL 2N (N = ATR 20 hari). Trend following klasik: jarang menang, tapi sekali menang besar.',
         gaya='Swing', chart='D1', arah='Beli',
         bayangkan='Ombak besar: jarang datang, tapi sekali datang bisa dibawa berminggu-minggu.',
         masuk='Candle harian menutup di atas harga penutupan tertinggi 55 hari terakhir: beli.',
         sl='2 kali gerak harian rata-rata 20 hari.', keluar='Saat candle harian menutup di bawah harga penutupan terendah 20 hari terakhir.',
         kapan='Data 22 tahun: rata-rata +1,05 kali risiko per trade (+$21 per $20), sekitar 3 kali setahun.',
         catatan='Sangat jarang. Posisi bisa berjalan berminggu-minggu; perhatikan biaya inap di broker.'),
    dict(kind='SMT', name='SMT', tag='SMT divergence emas\u2013perak',
         istilah='SMT divergence (istilah ICT, "Smart Money Technique"): divergensi antar aset yang biasanya bergerak bersama. Emas mencetak higher high (atau lower low), '
                 'perak tidak mengonfirmasi = tanda dorongan melemah, dipakai sebagai reversal signal. Versi kita: fraktal H1, perak dicek \u00b11 candle, searah tren besar.',
         gaya='Intraday', chart='H1 emas + perak', arah='Beli atau jual',
         bayangkan='Saudara kembar yang biasanya jalan bareng. Kalau emas mencetak puncak baru tapi perak tidak ikut, dorongannya patut dicurigai.',
         masuk='Emas mencetak puncak (atau lembah) 1 jam yang baru, sedangkan perak di jam yang sama tidak: jual (atau beli) di candle ketiga sesudahnya.',
         sl='1,5 kali gerak normal per jam.', keluar='TP 3 kali jarak SL, atau ditutup paling lama 12 jam.',
         kapan='Bagus bila searah arah besar dan Fed tidak keras: +$5,5 per trade (127 trade).',
         catatan='Butuh harga perak dari MT5; backtest SMT baru mencakup periode sejak EA mengirim data perak.'),
    dict(kind='ASIA', name='Tembus rentang Asia', tag='Asia range breakout 08–11 WIB',
         istilah='Opening range breakout sesi Asia: high/low tiga jam pertama sesi Asia (saat bursa emas Shanghai buka dan lelang harga patokan) '
                 'dipakai sebagai kotak; tembusan pertama diikuti, sisi seberang kotak = SL. Sumber: video @tradebydata.id (Des 2026).',
         gaya='Intraday', chart='M1 (kotak 08:00–11:00 WIB)', arah='Beli atau jual',
         bayangkan='Tiga jam pertama pasar Shanghai menentukan pagar. Begitu harga melompati salah satu pagar, biasanya larinya berlanjut sampai malam.',
         masuk='Tandai high dan low 08:00–11:00 WIB. Harga menembus high: beli; menembus low: jual. Hanya tembusan pertama.',
         sl='Di sisi seberang kotak (jual: di atas high; beli: di bawah low).', keluar='Tanpa TP, ditutup pukul 24:00 WIB.',
         kapan='12 tahun (2015–2026): untung 11 dari 12 tahun, +286,8 kali risiko; selalu-beli jam 11 malah rugi.',
         catatan='Menang kurang dari separuh trade (±38%); kalah beruntun panjang itu normal. Risiko = lebar kotak (±$20 di 2026).'),
    dict(kind='PAGI7', name='Tembus pagi 07:00', tag='Volatility breakout 0,4× ATR20 (Kaufman)',
         istilah='Volatility breakout ala Perry Kaufman (Stocks & Commodities, Feb 2018): buy stop dan sell stop berjarak 0,4× ATR 20 hari dari harga 07:00 WIB; '
                 'yang kena duluan diikuti, order seberang = SL. Sumber: video @tradebydata.id (Des 2026).',
         gaya='Intraday', chart='M1 + ATR harian 20', arah='Beli atau jual',
         bayangkan='Pagi hari dipasang dua pintu, satu di atas dan satu di bawah harga. Pintu yang didobrak duluan menunjukkan arah hari itu.',
         masuk='Catat harga 07:00 WIB. Garis atas = harga + 0,4× gerak harian 20 hari, garis bawah = harga − jarak yang sama. Tembus atas: beli; tembus bawah: jual.',
         sl='Di garis seberang (jarak SL = 2× 0,4 gerak harian).', keluar='Tanpa TP, ditutup pukul 04:55 WIB besok.',
         kapan='12 tahun: untung 9 dari 12 tahun, +56,1 kali risiko. Hasil terkumpul saat emas liar (2020, 2024–2026); saat emas tenang mendekati impas.',
         catatan='Risiko per trade besar (±$45 di 2026 per 0,01 lot). Searah dengan rentang Asia di sekitar 2 dari 3 hari.'),
    dict(kind='H4', name='Tembus candle 4 jam', tag='H4 breakout (forum MQL5 2015)',
         istilah='Inside/outside bar breakout H4: buy stop 1 pip di atas high candle 4 jam yang baru selesai dan sell stop 1 pip di bawah low-nya; '
                 'belum kena sampai candle berikutnya selesai -> order dipindah. Sumber: postingan Muhammad Abdul Basir (forum MQL5 2015), video @tradebydata.id (Des 2026).',
         gaya='Intraday', chart='H4 WIB (06, 10, 14, 18, 22)', arah='Beli atau jual',
         bayangkan='Setiap 4 jam pagar dipasang ulang mengikuti candle terakhir. Pagar pertama yang didobrak menentukan arah sampai subuh.',
         masuk='Mulai candle 06:00–10:00 WIB: garis atas = high + 1 pip, garis bawah = low − 1 pip. Belum ditembus sampai candle berikutnya selesai: garis pindah ke candle baru. Tembus atas = beli, bawah = jual.',
         sl='Di garis seberang candle itu.', keluar='Tanpa TP, ditutup pukul 04:55 WIB besok. Satu trade per hari.',
         kapan='12 tahun (mesin bot): untung 9 dari 12 tahun, +189,7 kali risiko; beli dan jual sama-sama untung; selalu-beli jam 10 malah rugi.',
         catatan='Searah dengan Tembus rentang Asia di sekitar 85% hari. Kalah beruntun bisa sampai 21 kali.'),
    dict(kind='NAKED', name='Naked bar 1 jam', tag='Naked bar breakout H1 (Furhan Khan 2005)',
         istilah='Naked bar: candle yang sama sekali tidak menyentuh candle ekstrem (terendah/tertinggi) hari itu. Tembus high naked bar = beli, '
                 'SL di low candle terendah; kebalikannya untuk jual. Sumber: Furhan Khan, Market Technician (STA London) 2005; video @tradebydata.id (Des 2026).',
         gaya='Intraday', chart='H1 WIB (mulai 06:00)', arah='Beli atau jual',
         bayangkan='Harga yang sudah "melayang" lepas dari lantai terendahnya: begitu atap candle yang melayang itu ditembus, dorongannya biasanya berlanjut.',
         masuk='Beli: tandai candle 1 jam terendah hari itu; candle pertama yang tidak menyentuhnya sama sekali = naked bar; beli saat harga menembus high-nya. '
               'Muncul candle yang lebih rendah = mulai lagi. Jual kebalikannya.',
         sl='Beli: di low candle terendah. Jual: di high candle tertinggi.', keluar='Tanpa TP, ditutup pukul 04:55 WIB besok. Paling banyak satu beli dan satu jual per hari.',
         kapan='12 tahun (mesin bot): untung 9 dari 12 tahun, +175,6 kali risiko; jual untung 10 dari 12 tahun, beli 7 dari 12.',
         catatan='Searah dengan strategi tembus lain (rentang Asia, pagi 07:00, candle 4 jam) di sekitar 3 dari 4 hari.'),
    dict(kind='TAPS', name='Lanjut naik 02:00', tag='Aturan Frank Taps (MQL5 2008)',
         istilah='Overnight momentum ala Frank Taps (kursus saham AS, dikutip Giampiero Raschetti, artikel MQL5 2008): pasar yang naik sampai pukul 14:00 New York '
                 'cenderung lanjut sampai besoknya. Versi emas: harga 02:00 WIB dibanding 21:30 WIB. Sumber: video @tradebydata.id (Des 2026).',
         gaya='Overnight', chart='Harga di dua jam (tanpa pola)', arah='Beli',
         bayangkan='Kalau sejak bursa New York buka harga terus naik sampai dini hari, biasanya penjualnya sudah habis dan kenaikannya terbawa sampai besok.',
         masuk='Catat harga 21:30 WIB. Pukul 02:00 WIB harga di atasnya: beli. Di bawahnya: tidak trade.',
         sl='Aturan asli tanpa SL. Bot memakai SL darurat 1,5× gerak harian 20 hari (dipilih di data 2015–2023, dicek 2024–2026).',
         keluar='Tanpa TP, ditutup 21:30 WIB besoknya. Posisi Jumat ditutup sebelum pasar libur akhir pekan.',
         kapan='12 tahun (mesin bot): untung 9 dari 12 tahun, +2.049 sen per 0,01 lot. Per trade ±1,6× lebih baik dari selalu beli jam 02:00.',
         catatan='Posisi terbuka di jam yang sama dengan Beli pagi; keduanya sama-sama beli.'),
    dict(kind='EMA4', name='Tren EMA 4 jam', tag='EMA 100 + breakout 15 candle (MQL5 2026)',
         istilah='Trend-following breakout: arah dari EMA 100 candle 4 jam, masuk saat harga menembus high/low 15 candle terakhir; SL 3× ATR, TP 4× ATR. '
                 'Sumber: artikel Nasarudin Redoy (MQL5, Okt 2026) khusus XAUUSD; video @tradebydata.id (Des 2026) memakai 30 menit, versi itu gugur di uji kita.',
         gaya='Swing (hari)', chart='H4 + EMA 100 + ATR 14', arah='Beli atau jual',
         bayangkan='Ikut arus besar: kalau harga di atas rata-rata 100 candle, tunggu harga memecahkan puncak 2,5 hari terakhir lalu ikut naik.',
         masuk='Tiap candle 4 jam selesai: tutup di atas EMA 100 = beli saat harga menembus high 15 candle terakhir; di bawah = jual saat menembus low 15 candle. Order berlaku 1 candle. '
               'Sejak 22 Des 2026 hanya searah arah besar 3 bulan (beli saat arah besar naik, jual saat turun).',
         sl='3× gerak rata-rata candle 4 jam (ATR 14).', keluar='TP 4× ATR. Tanpa batas waktu: posisi ditahan lewat akhir pekan sampai kena SL atau TP. Satu posisi saja.',
         kapan='12 tahun (mesin bot), hanya searah arah besar: +1.862 sen per 0,01 lot (tanpa saringan +1.348), untung 8 dari 12 tahun. '
               'Melawan arah besar rugi di 2015–2020 maupun 2021–2026.',
         catatan='Risiko per trade besar: SL ±$113 di 2026 (pernah $623) per 0,01 lot. Posisi bisa kena celah harga Senin pagi.'),
    dict(kind='MA', name='Persilangan MA 15 menit', tag='MA 20/60 selalu di pasar (Bank Sentral Bolivia 2010)',
         istilah='Moving average crossover always-in-market: MA 20 di atas MA 60 (simple) = beli, di bawah = jual, balik arah tiap persilangan. '
                 'Sumber: riset Antonio Obando Urquieta, Bank Sentral Bolivia 2010 (aslinya chart harian); video @tradebydata.id (Des 2026) memakai 15 menit.',
         gaya='Intraday–swing', chart='M15 + MA 20 & MA 60', arah='Beli atau jual',
         bayangkan='Ikut arus pendek terus-menerus: begitu rata-rata 5 jam terakhir menyalip rata-rata 15 jam, ikut naik; begitu berbalik, balik ikut turun.',
         masuk='Tiap candle 15 menit selesai: MA 20 pindah ke atas MA 60 = tutup jual, buka beli; pindah ke bawah = tutup beli, buka jual.',
         sl='Aturan asli tanpa SL. Bot memakai SL darurat 2× gerak harian 20 hari (dipilih di 2015–2023; hasil hampir sama dengan tanpa SL).',
         keluar='Saat MA 20 memotong balik MA 60. Ditahan lewat akhir pekan.',
         kapan='12 tahun (mesin bot): +3.972 sen per 0,01 lot, untung 8 dari 12 tahun. 2015–2023 sekitar impas; untung datang saat emas bergerak jauh (2024–2026).',
         catatan='Sekitar 2 trade sehari, menang hanya ±34%. Kalau emas tenang, hasilnya berputar di sekitar impas sambil membayar biaya.'),
    dict(kind='GAP', name='Gap Senin', tag='Weekend gap follow (MQL5)',
         istilah='Weekend gap continuation: arah celah harga antara tutup Jumat dan buka Senin diikuti 5 menit sesudah pasar buka. '
                 'Sumber: artikel MQL5 Abdullah Uyghur Tuna; video @tradebydata.id (Des 2026).',
         gaya='Intraday (Senin–Selasa)', chart='M1 + ATR candle 1 jam', arah='Beli atau jual',
         bayangkan='Kabar akhir pekan sudah membuat harga melompat. Kalau lompatannya naik, pembeli biasanya masih berdatangan sampai malam.',
         masuk='Senin 06:05 WIB: buka Senin di atas tutup Jumat = beli; di bawah = jual.',
         sl='3× gerak rata-rata candle 1 jam (ATR 14).', keluar='Tanpa TP, ditutup Selasa 01:00 WIB.',
         kapan='12 tahun (mesin bot): +1.522 sen per 0,01 lot, untung 8 dari 12 tahun; sejak 2021 untung tiap tahun. Melawan arah gap rugi besar.',
         catatan='Hanya seminggu sekali. Senin pagi posisinya berjalan bersama Beli pagi dan strategi tembus pagi.'),
    dict(kind='LEVEL', name='Tembus level besar', tag='Key level breakout searah tren 13 minggu',
         istilah='Key level breakout with trend filter: candle 15 menit close menembus level besar (swing high/low H4 30 hari, previous day high/low, '
                 'atau swing H1 berumur ≥ 48 jam) searah tren 13 minggu, tanpa TP (let profits run) dengan time stop 24 jam. Hasil lab Claude 22 Des 2026: '
                 'perbaikan dari tiket atap/lantai manual yang terbukti tanpa keunggulan; yang punya keunggulan justru momen tembusnya.',
         gaya='Intraday (paling lama 24 jam)', chart='M15 + level H1/H4/harian', arah='Beli atau jual',
         bayangkan='Atap yang sudah lama menahan harga akhirnya jebol searah arus besar: pembeli yang tertahan di bawahnya ikut mendorong.',
         masuk='Candle 15 menit tutup menembus level besar searah arah besar 13 minggu (naik = hanya tembus ke atas, turun = hanya tembus ke bawah): '
               'masuk di menit berikutnya. Dilewati bila hari ini sudah bergerak ≥ 1× gerak harian rata-rata, jam 04:00–06:00 WIB, '
               'atau ada rilis besar AS dari 60 menit sebelum sampai 15 menit sesudahnya.',
         sl='0,75× jarak dari harga masuk ke balik level (level atau ekor candle, ditambah seperempat gerak 1 jam).',
         keluar='Tanpa TP. Ditutup 24 jam sesudah masuk, 15 menit sebelum rilis besar AS, atau sebelum pasar libur akhir pekan. Satu posisi saja.',
         kapan='12 tahun (mesin bot): +1.915 sen per 0,01 lot, untung 9 dari 12 tahun, turun terdalam hanya 222 sen. Beli +1.574, jual +341 sen; '
               'tanpa 10 trade terbaik tetap +809 sen. Jarang rugi bersamaan dengan strategi lain.',
         catatan='Menang hanya ±25% trade: kalah beruntun 20 kali itu normal. Telat masuk menggerus untung (telat 60 menit hilang ±60%).'),
    dict(kind='TM', name='Tembus high kemarin cepat', tag='PDH breakout M1, SL/TP persen tetap (tiruan sinyal TM VIP)',
         istilah='Previous Day High (PDH) breakout di candle 1 menit dengan SL/TP persen tetap (fixed % stop & target, RR 1:3). '
                 'Hasil bedah 1.480 sinyal channel Telegram "TRADER MINORITAS - VIP" (30 Des 2026): sinyal emasnya tembusan high/low hari itu '
                 'dengan SL ±0,2% dan TP ±0,6% dari harga. Tiruan sisi beli lolos uji 12 tahun; sisi jual dan bitcoin gugur.',
         gaya='Intraday (biasanya selesai ±2 jam)', chart='M1 + high kemarin', arah='Beli',
         bayangkan='Sama seperti P1 melompati pagar harga tertinggi kemarin, tapi masuk di menit pertama lompatan dan langsung pasang target tetap.',
         masuk='Candle 1 menit pertama hari ini yang tutup di atas harga tertinggi kemarin: beli di menit berikutnya. Sekali sehari. '
               'Tembusan pukul 04:00–06:59 WIB dilewati.',
         sl='0,2% di bawah harga masuk (±$7 di harga 3.600).', keluar='TP 0,6% (3× SL, ±$22). Tanpa batas jam; ditutup sebelum pasar libur akhir pekan.',
         kapan='12 tahun (mesin bot): +629 sen per 0,01 lot, untung 9 dari 12 tahun, turun terdalam 146 sen; tanpa 10 trade terbaik tetap +344 sen.',
         catatan='Menang hanya ±30% trade: kena SL 2–3 kali lalu sekali TP itu normal. Peka terhadap telat masuk: telat 15 menit memangkas untung hampir separuh. '
                 'Hari yang sama dengan P1 di ±2 dari 3 hari, masuknya ±12 menit lebih cepat.'),
]
BY_KIND = {s['kind']: s for s in STRATEGIES}          # termasuk yang gugur: label riwayat sinyal & order lama tetap terbaca
# Batas telat order (menit sesudah jam masuk sinyal). 22 Des 2026: 30 -> 60 menit; uji 2015-2026 per strategi: masuk telat 60 menit
# tetap untung rata-rata di semua strategi, jadi lebih baik daripada sinyal dibuang (mesin_uji/out/uji_telat_per.txt).
LATE = {'POLA GANDA': 120, 'SMT': 120, 'T1': 180, 'P1': 60, 'B1': 60, 'ASIA': 60, 'PAGI7': 60, 'H4': 60, 'NAKED': 60, 'TAPS': 60,
        'EMA4': 60, 'MA': 60, 'GAP': 60, 'LEVEL': 60, 'TM': 30}   # TM: uji telat 30 mnt masih untung, lebih dari itu belum diuji
GUGUR = {'SMT'}                                        # 16 Des 2026: uji 2015-2026 -57,3R, untung 1 dari 12 tahun -> sinyal & order dihentikan
AKTIF = [s for s in STRATEGIES if s['kind'] not in GUGUR]
MULAI = {'ASIA': 29957340, 'PAGI7': 29957340, 'H4': 29960220, 'NAKED': 29963100, 'TAPS': 29963100, 'EMA4': 29965770, 'MA': 29963100, 'GAP': 29963100,
         'B1': 29965770, 'LEVEL': 29965770, 'T1': 29965770, 'TM': 29980090}   # live sejak (menit UTC): ASIA/PAGI7 17 Des, H4 19 Des, NAKED/TAPS/MA/GAP 21 Des 2026 00:00 WIB; LEVEL 22 Des 20:30 WIB; TM 1 Jan 2027 19:10 WIB;
# T1 dari data 2 tahun (dulu jendela 80 hari = 57 hari dagang, T1 tidak pernah bisa muncul) 22 Des 20:30 WIB;
# B1 & EMA4 dengan saringan arah besar 22 Des 20:30 WIB (sinyal lama yang baru muncul karena aturan berubah = riwayat, bukan order); sinyal sebelumnya = riwayat
AKTIF_KINDS = [s['kind'] for s in AKTIF]
# Uji 12 tahun per strategi (mesin bot terbaru di laptop, emas per menit Mar 2015-18 Des 2026, jam rilis diperbaiki; 29 Des 2026,
# mesin_uji/scripts/bot12_kartu.py). Sen per 0,01 lot apa adanya: total, 2015-2023 (awal), 2024-2026 (akhir), tahun untung, turun terdalam.
UJI12 = {
    'B1': dict(n=1830, total=2039, awal=-51, akhir=2091, thn=7, thn_n=12, dd=349),
    'POLA GANDA': dict(n=1963, total=1866, awal=-96, akhir=1962, thn=7, thn_n=12, dd=390),
    'P1': dict(n=1015, total=1968, awal=151, akhir=1818, thn=9, thn_n=12, dd=381),
    'T1': dict(n=30, total=2210, awal=425, akhir=1785, thn=9, thn_n=12, dd=195),
    'ASIA': dict(n=3021, total=2638, awal=502, akhir=2135, thn=11, thn_n=12, dd=594),
    'PAGI7': dict(n=2562, total=2950, awal=7, akhir=2943, thn=7, thn_n=12, dd=442),
    'H4': dict(n=3035, total=2814, awal=200, akhir=2614, thn=8, thn_n=12, dd=549),
    'NAKED': dict(n=4249, total=2275, awal=178, akhir=2098, thn=7, thn_n=12, dd=570),
    'TAPS': dict(n=1469, total=2049, awal=506, akhir=1543, thn=9, thn_n=12, dd=414),
    'EMA4': dict(n=431, total=1862, awal=109, akhir=1753, thn=8, thn_n=12, dd=1003),
    'MA': dict(n=5420, total=3972, awal=35, akhir=3937, thn=8, thn_n=12, dd=662),
    'GAP': dict(n=545, total=1522, awal=7, akhir=1515, thn=8, thn_n=12, dd=396),
    'LEVEL': dict(n=1463, total=1815, awal=570, akhir=1245, thn=9, thn_n=12, dd=222),
    'TM': dict(n=1422, total=629, awal=240, akhir=389, thn=9, thn_n=12, dd=146),   # 1 Jan 2027, mesin_uji/scripts/bot12_tm.py
}


def label(kind):
    s = BY_KIND.get(kind)
    return f"{s['name']} · {s['tag']}" if s else kind

# Cara kerja tiap strategi dalam bahasa sehari-hari untuk halaman detail (29 Des 2026, permintaan Haris: trader lain bingung dengan
# "Aturan lengkap"). Harus sama persis dengan app/engine/rules.py. Jam yang ikut jam New York ditulis untuk dua musim:
# Mar-Nov (New York musim panas) dan Nov-Mar. "Arah besar" = harga ETF emas GLD hari ini dibanding 65 hari bursa (±3 bulan) lalu.
UMUM = {
    'POLA GANDA': dict(
        ide='Harga dua kali naik ke puncak yang hampir sama lalu gagal tembus (puncak kembar): pembeli kehabisan tenaga, harga cenderung turun. '
            'Kebalikannya, dua kali gagal tembus ke bawah di lembah yang sama (lembah kembar): harga cenderung naik.',
        masuk='Dilihat di candle 1 jam. Dua puncak berjarak 5–40 jam dengan tinggi hampir sama. Titik terendah di antara keduanya disebut leher. '
              'JUAL saat candle 1 jam tutup di bawah leher. Lembah kembar kebalikannya: BELI saat candle 1 jam tutup di atas leher. '
              'Masuk di awal candle 1 jam berikutnya. Jumat sesudah 15:00 New York tidak masuk.',
        sl='1,5× ukuran candle 1 jam biasa di jam itu. Contoh: candle 1 jam biasanya bergerak $12 → SL $18 dari harga masuk.',
        tp='3× jarak SL. Contoh SL $18 → TP $54. Sekali kena TP menutup tiga kali kena SL.',
        tutup='Kena SL, kena TP, atau 12 jam sesudah masuk, mana yang lebih dulu. Posisi yang masih terbuka saat pasar libur akhir pekan '
              'ditutup di harga terakhir sebelum libur.'),
    'P1': dict(
        ide='Hari ini dibuka di bawah harga tertinggi kemarin. Begitu harga berhasil naik melewati harga tertinggi kemarin, pembeli sedang kuat: ikut beli.',
        masuk='Hari dagang mulai 05:00 WIB (Mar–Nov) atau 06:00 WIB (Nov–Mar). Syaratnya harga pembukaan hari ini di bawah high kemarin. '
              'BELI begitu candle 15 menit tutup di atas high kemarin, masuk di menit berikutnya. Hanya beli, satu posisi sekaligus. '
              'Tidak masuk di hari berita besar (NFP, keputusan Fed, dan sejenisnya) dan Jumat sesudah 16:00 New York.',
        sl='Setengah gerak harian rata-rata 14 hari. Contoh: emas biasanya bergerak $70 sehari → SL $35 di bawah harga beli.',
        tp='Tanpa TP.',
        tutup='Kena SL, atau 24 jam sesudah masuk. Kalau pasar libur akhir pekan lebih dulu, ditutup di harga terakhir sebelum libur.'),
    'B1': dict(
        ide='Saat harga emas sedang naik dibanding 3 bulan lalu, emas cenderung naik juga dari pagi sampai sore. Bot beli pagi, jual sore. '
            'Tidak membaca pola chart: yang menentukan hanya jam dan arah besar.',
        masuk='BELI tiap pagi begitu pasar emas buka lagi sesudah jeda harian: 05:05 WIB (Mar–Nov) atau 06:05 WIB (Nov–Mar). '
              'Hanya saat arah besar naik; kalau arah besar turun, hari itu tidak masuk. Tidak pernah jual.',
        sl='Setengah gerak harian rata-rata 14 hari. Contoh: emas biasanya bergerak $68 sehari → SL $34 di bawah harga beli.',
        tp='Tanpa TP. Bot tidak menebak target: untung dibiarkan berjalan sampai jam tutup.',
        tutup='Kena SL, atau jam tutup 19:00 WIB (Mar–Nov) / 20:00 WIB (Nov–Mar), sebelum sesi Amerika ramai. '
              'Pagi hari sering sempat minus: jangan ditutup lebih awal karena takut.'),
    'T1': dict(
        ide='Ikut tren besar. Kalau harga tutup harian mencetak rekor tertinggi 55 hari (±2,5 bulan), tren naik baru dimulai. '
            'Posisi dipegang berminggu-minggu sampai trennya patah.',
        masuk='BELI saat candle harian tutup di atas harga tutup tertinggi 55 hari sebelumnya, di harga tutup itu. '
              'Hanya beli, satu posisi sekaligus. Jarang: sekitar 2–3 kali setahun.',
        sl='2× gerak harian rata-rata 20 hari. Contoh: gerak harian $70 → SL $140 di bawah harga beli.',
        tp='Tanpa TP. Untung dibiarkan berjalan selama tren naik.',
        tutup='Saat candle harian tutup di bawah harga tutup terendah 20 hari terakhir (tren dianggap patah), atau kena SL. '
              'Posisi ikut menginap lewat akhir pekan, jadi ada biaya inap broker.'),
    'ASIA': dict(
        ide='Pukul 08:00–11:00 WIB pasar emas biasanya tenang dan membentuk "kotak". Saat kotak itu jebol, harga cenderung lanjut ke arah jebolnya.',
        masuk='Catat harga tertinggi dan terendah 08:00–11:00 WIB. Sesudah 11:00: harga menembus atas kotak → BELI, menembus bawah kotak → JUAL. '
              'Hanya tembusan pertama hari itu.',
        sl='Di sisi seberang kotak. Contoh: kotak 4.300–4.312, beli saat tembus 4.312 → SL 4.300 (jarak $12).',
        tp='Tanpa TP.',
        tutup='Kena SL, atau pukul 24:00 WIB.'),
    'PAGI7': dict(
        ide='Dari harga pukul 07:00 WIB, kalau harga sudah bergerak cukup jauh ke satu arah, gerak itu biasanya berlanjut sampai malam.',
        masuk='Ambil harga 07:00 WIB. Pasang garis di atas dan di bawahnya sejauh 0,4× gerak harian rata-rata 20 hari. '
              'Contoh: harga 07:00 = 4.300, gerak harian $70 → garis 4.328 dan 4.272. Tembus garis atas → BELI, tembus garis bawah → JUAL. '
              'Hanya tembusan pertama.',
        sl='Di garis seberang. Pada contoh tadi: beli di 4.328 → SL 4.272 (jarak $56).',
        tp='Tanpa TP.',
        tutup='Kena SL, atau pukul 04:55 WIB besok pagi.'),
    'H4': dict(
        ide='Candle 4 jam yang baru selesai jadi patokan. Kalau harga keluar dari rentang candle itu, ikut arah keluarnya.',
        masuk='Candle 4 jam WIB: 06–10, 10–14, 14–18, 18–22, 22–02. Tiap candle selesai, pasang garis di high + $0,10 dan low − $0,10. '
              'Garis berlaku sampai candle berikutnya selesai, lalu pindah ke candle baru. Tembus garis atas → BELI, garis bawah → JUAL. '
              'Satu trade per hari.',
        sl='Di garis seberang. Contoh: candle 4 jam 4.290–4.310, beli di 4.310,10 → SL 4.289,90 (jarak $20).',
        tp='Tanpa TP.',
        tutup='Kena SL, atau pukul 04:55 WIB besok pagi.'),
    'NAKED': dict(
        ide='Cari candle 1 jam terendah hari itu. Kalau candle sesudahnya melayang (sama sekali tidak menyentuh candle terendah), pembeli mulai menang. '
            'Begitu harga menembus puncak candle melayang itu, ikut beli. Jual kebalikannya, dari candle tertinggi.',
        masuk='Candle 1 jam WIB mulai 06:00. Candle melayang = candle yang low-nya di atas high candle terendah. BELI saat harga menembus high candle melayang. '
              'Kalau muncul candle yang lebih rendah sebelum tembus, cari ulang. JUAL: cermin dari candle tertinggi. '
              'Paling banyak satu beli dan satu jual per hari.',
        sl='Beli: di low candle terendah. Jual: di high candle tertinggi.',
        tp='Tanpa TP.',
        tutup='Kena SL, atau pukul 04:55 WIB besok pagi.'),
    'TAPS': dict(
        ide='Kalau harga pukul 02:00 WIB lebih tinggi dari pukul 21:30 WIB malam sebelumnya, pembeli menang di sesi New York malam itu, '
            'dan kenaikannya cenderung berlanjut sampai malam berikutnya.',
        masuk='Pukul 02:00 WIB bandingkan harga dengan harga 21:30 WIB. Lebih tinggi → BELI. Lebih rendah → tidak trade. Hanya beli.',
        sl='SL darurat 1,5× gerak harian rata-rata 20 hari (aturan aslinya tanpa SL). Contoh: gerak harian $70 → SL $105.',
        tp='Tanpa TP.',
        tutup='Pukul 21:30 WIB hari itu (sekitar 19,5 jam), atau kena SL. Posisi Sabtu dini hari ditutup sebelum pasar libur akhir pekan.'),
    'EMA4': dict(
        ide='Ikut tren menengah. Candle 4 jam tutup di atas garis rata-rata 100 candle (EMA 100) dan harga menembus puncak 15 candle terakhir: '
            'tren naik sedang kuat, ikut beli. Jual kebalikannya.',
        masuk='Dilihat di candle 4 jam yang selesai pukul 03:00, 07:00, 11:00, 15:00, 19:00, 23:00 WIB. Tutup di atas EMA 100 → pasang buy stop di high '
              '15 candle 4 jam terakhir. Tutup di bawah → sell stop di low 15 candle. Order hanya berlaku 4 jam berikutnya. '
              'Hanya searah arah besar 3 bulan, satu posisi sekaligus.',
        sl='3× gerak rata-rata candle 4 jam. Contoh: candle 4 jam biasanya bergerak $35 → SL $105.',
        tp='4× gerak rata-rata candle 4 jam. Pada contoh tadi: TP $140.',
        tutup='Hanya di SL atau TP. Tanpa batas waktu: posisi bisa berhari-hari dan ikut menginap lewat akhir pekan.'),
    'MA': dict(
        ide='Dua garis rata-rata di candle 15 menit: garis cepat (20 candle = 5 jam) dan garis lambat (60 candle = 15 jam). '
            'Garis cepat di atas = harga sedang naik → beli. Di bawah → jual. Bot selalu ikut sisi itu.',
        masuk='Garis cepat memotong garis lambat dari bawah ke atas → BELI. Dari atas ke bawah → JUAL. Masuk di awal candle 15 menit berikutnya.',
        sl='SL darurat 2× gerak harian rata-rata 20 hari, jarang kena. Contoh: gerak harian $70 → SL $140.',
        tp='Tanpa TP.',
        tutup='Saat garis memotong balik: posisi lama ditutup dan posisi arah baru dibuka. Ikut menginap lewat akhir pekan. '
              'Sering rugi kecil saat pasar mendatar; untungnya datang dari gerak panjang.'),
    'GAP': dict(
        ide='Kalau harga Senin pagi dibuka jauh dari harga tutup Jumat (gap), kabar akhir pekan sedang mendorong ke arah itu. Ikut arahnya sampai Selasa dini hari.',
        masuk='Senin 06:05 WIB. Harga buka Senin di atas tutup Jumat → BELI. Di bawah → JUAL.',
        sl='3× gerak rata-rata candle 1 jam. Contoh: candle 1 jam biasanya bergerak $12 → SL $36.',
        tp='Tanpa TP.',
        tutup='Selasa 01:00 WIB, atau kena SL.'),
    'LEVEL': dict(
        ide='Emas punya harga-harga penting: puncak dan lembah besar, serta high/low kemarin. Saat harga menembus level itu searah tren 3 bulan, '
            'tembusannya biasanya berlanjut.',
        masuk='Level besar = puncak/lembah candle 4 jam (paling lama 30 hari), high/low kemarin, atau puncak/lembah candle 1 jam yang sudah bertahan '
              'minimal 2 hari. Candle 15 menit tutup di atas level → BELI (hanya saat arah besar naik). Tutup di bawah level → JUAL '
              '(hanya saat arah besar turun). Syarat: hari itu harga belum bergerak sejauh gerak harian rata-rata, bukan pukul 04:00–06:00 WIB, '
              'dan tidak ada rilis besar AS dari 60 menit sebelum sampai 15 menit sesudahnya. Tiap level dipakai sekali, satu posisi sekaligus.',
        sl='Dekat level yang ditembus: tiga perempat jarak dari harga tutup candle ke level (diberi ruang seperempat gerak candle 1 jam). '
           'Contoh: candle tutup $8 di atas level → SL sekitar $8 di bawah harga beli.',
        tp='Tanpa TP. Yang menang hanya sekitar 1 dari 4 trade, tapi yang menang biasanya jauh lebih besar dari ruginya.',
        tutup='24 jam sesudah masuk, 15 menit sebelum rilis besar AS berikutnya, atau kena SL.'),
    'TM': dict(
        ide='Sama seperti P1: begitu harga naik melewati harga tertinggi kemarin, pembeli sedang kuat. Bedanya, masuk di menit pertama tembusan '
            'dan langsung memasang target tetap 3× risiko. Aturan ini hasil bedah sinyal emas channel Telegram Trader Minoritas VIP.',
        masuk='Hari dagang mulai 05:00 WIB (Mar–Nov) atau 06:00 WIB (Nov–Mar). BELI begitu candle 1 menit tutup di atas high kemarin untuk pertama kali '
              'hari itu (menit sebelumnya masih di bawah), masuk di menit berikutnya. Sekali sehari, hanya beli. Tembusan pukul 04:00–06:59 WIB dilewati '
              '(pencarian lanjut ke tembusan berikutnya). Posisi kemarin yang belum selesai tidak menghalangi.',
        sl='0,2% di bawah harga beli. Contoh: beli di 3.600 → SL $7,20 di bawahnya (3.592,80).',
        tp='0,6% di atas harga beli (3× SL). Pada contoh tadi: TP $21,60 di atasnya (3.621,60).',
        tutup='Kena SL atau TP. Tanpa batas jam; posisi yang masih terbuka ditutup sebelum pasar libur akhir pekan. Separuh posisi selesai dalam ±2 jam.'),
}
