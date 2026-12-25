# Review mingguan & buku pengembangan: angka minggu itu dihitung otomatis, temuan & rekomendasi ditulis saat sesi review (Haris + Claude),
# tiap rekomendasi dilacak statusnya sampai terbukti / dibatalkan. Disimpan di database (tabel reviews & improve), tampil di halaman Review.
import json
import time
from collections import defaultdict

from . import db
from .strategies import BY_KIND, label

# Aturan keputusan (disepakati di depan; dipakai tiap review). (kode, isi, tindakan)
RULES = [
    ('R1', 'Turun terdalam uang nyata satu strategi melewati 1,5× rekor turun terdalam backtest strategi itu',
     'Strategi dijeda, diuji ulang dengan data terbaru'),
    ('R2', 'Biaya + selip rata-rata (hasil sinyal − hasil nyata) di atas 3 sen per trade',
     'Cari penyebab: telat masuk, selip, biaya broker; perbaiki eksekusi dulu'),
    ('R3', 'Saldo di bawah 2× turun terdalam backtest gabungan',
     'Lot tidak dinaikkan; tambah deposit atau kurangi strategi dengan risiko terbesar'),
    ('R4', 'Sistem putus lebih dari 60 menit di jam pasar',
     'Dicatat sebagai insiden, penyebab diperbaiki, pencegahan ditambahkan'),
    ('R5', 'Lebih dari 10% sinyal live telat (>15 menit) atau tidak jadi order',
     'Periksa jalur sinyal → order'),
    ('R6', 'Perubahan boleh berapa pun per minggu, asal improvement: lolos uji mesin bot 2015–2026 (untung naik atau risiko turun) '
           'dan diputar ulang menit per menit sebelum dipasang',
     'Tiap perubahan dicatat di buku pengembangan (tanggal pasang, hasil uji) supaya pengaruhnya tetap bisa dinilai'),   # diubah Haris 22 Des 2026
]
STATUS = ['usulan', 'disetujui', 'diuji', 'dipasang', 'terbukti', 'dibatalkan', 'ditolak']


def rb(x):
    return f'{x:,.0f}'.replace(',', '.')                    # angka bulat dengan titik ribuan


def balance_tick(now=None):
    """Catat saldo & ekuitas sekali sehari (dipanggil tiap menit); dipakai review untuk memisahkan deposit dari hasil trade."""
    now = now or time.time(); day = time.strftime('%Y-%m-%d', time.gmtime(now + 7 * 3600))
    xs = db.kv_get('saldo_harian') or []
    if xs and xs[-1]['d'] == day:
        return
    e = db.kv_get('ea') or {}
    if e.get('balance') is None or now - (e.get('seen') or 0) > 600:
        return
    xs.append(dict(d=day, t=int(now), saldo=e.get('balance'), ekuitas=e.get('equity')))
    db.kv_set('saldo_harian', xs[-400:])


def backtest_dd():
    """Turun terdalam backtest tersimpan terakhir (sen per 0,01 lot): gabungan dan per strategi."""
    r = db.conn().execute('SELECT result FROM backtests ORDER BY id DESC LIMIT 1').fetchone()
    sen = (json.loads(r['result']).get('sen') or {}) if r else {}
    return (sen.get('all') or {}).get('dd'), {k: v.get('dd') for k, v in (sen.get('kind') or {}).items()}


def compute(t_from, t_to):
    """Angka review untuk rentang waktu (detik UTC): order selesai, nyata vs sinyal, selip, jeda, sinyal telat/tanpa order, risiko, cek aturan."""
    c = db.conn()
    rows = [dict(r) for r in c.execute(
        "SELECT o.kind, o.side, o.state, o.open_px, o.open_t, o.close_t, o.profit_sen, o.reason, s.entry, s.r, s.sl_dist, s.t_entry "
        "FROM orders o LEFT JOIN signals s ON s.id=o.sig_id WHERE o.created>=? AND o.created<? ORDER BY o.id", (t_from, t_to))]
    closed = [r for r in rows if r['state'] == 'tutup']
    for r in rows:
        r['sig'] = r['r'] * r['sl_dist'] if r['r'] is not None and r['sl_dist'] else None
        r['slip'] = (r['open_px'] - r['entry']) * r['side'] if r['open_px'] and r['entry'] else None
        r['jeda'] = (r['open_t'] / 60 - r['t_entry']) if r['open_t'] and r['t_entry'] else None
    real = sum(r['profit_sen'] or 0 for r in closed); sig = sum(r['sig'] or 0 for r in closed if r['sig'] is not None)
    both = [r for r in closed if r['sig'] is not None]
    cost = (sum(r['sig'] - (r['profit_sen'] or 0) for r in both) / len(both)) if both else None
    slips = [r['slip'] for r in rows if r['slip'] is not None]; jedas = [r['jeda'] for r in rows if r['jeda'] is not None]
    sigs = [dict(s) for s in c.execute("SELECT kind, key, t_entry, created FROM signals WHERE source NOT IN ('riwayat') "
                                       "AND t_entry>=? AND t_entry<?", (t_from // 60, t_to // 60))]
    keys = {r[0] for r in c.execute("SELECT sig_key FROM orders WHERE created>=?", (t_from - 86400,))}
    late = [s for s in sigs if s['created'] / 60 - s['t_entry'] > 15]; no_order = [s for s in sigs if s['key'] not in keys]
    per = defaultdict(lambda: dict(n=0, real=0.0, sig=0.0, menang=0))
    for r in closed:
        p = per[r['kind']]; p['n'] += 1; p['real'] += r['profit_sen'] or 0; p['sig'] += r['sig'] or 0; p['menang'] += (r['profit_sen'] or 0) > 0
    # turun dari puncak per strategi (semua order nyata sejak awal)
    allc = [dict(r) for r in c.execute("SELECT kind, profit_sen FROM orders WHERE state='tutup' ORDER BY close_t")]
    dd_k = {}; eq = defaultdict(float); pk = defaultdict(float)
    for r in allc:
        k = r['kind']; eq[k] += r['profit_sen'] or 0; pk[k] = max(pk[k], eq[k]); dd_k[k] = max(dd_k.get(k, 0), pk[k] - eq[k])
    dd_all, dd_bt = backtest_dd()
    e = db.kv_get('ea') or {}; saldo = e.get('balance')
    n_live = {r[0]: r[1] for r in c.execute("SELECT kind, COUNT(*) FROM orders WHERE state='tutup' GROUP BY kind")}
    cek = {
        'R1': [f'{label(k)} turun {rb(dd_k[k])} sen (backtest {rb(dd_bt.get(k) or 0)})' for k in dd_k if dd_bt.get(k) and dd_k[k] > 1.5 * dd_bt[k]],
        'R2': [f'biaya + selip {cost:.1f} sen per trade'] if cost is not None and cost > 3 else [],
        'R3': [f'saldo {rb(saldo)} sen < batas aman {rb(2 * dd_all)} sen (2× turun terdalam backtest {rb(dd_all)})'] if saldo and dd_all and saldo < 2 * dd_all else [],
        'R5': [f'{len(late)} telat, {len(no_order)} tanpa order dari {len(sigs)} sinyal'] if sigs and (len(late) > 0.1 * len(sigs) or len(no_order) > 0.1 * len(sigs)) else [],
    }
    return dict(dari=t_from, sampai=t_to, order=len(rows), selesai=len(closed), terbuka=sum(r['state'] == 'buka' for r in rows),
                nyata=round(real, 1), sinyal=round(sig, 1), biaya_selip=None if cost is None else round(cost, 2),
                menang=sum((r['profit_sen'] or 0) > 0 for r in closed),
                selip_rata=round(sum(slips) / len(slips), 2) if slips else None, jeda_rata=round(sum(jedas) / len(jedas), 1) if jedas else None,
                sinyal_live=len(sigs), telat=len(late), tanpa_order=len(no_order),
                per_strategi={k: dict(v, nama=BY_KIND.get(k, {}).get('name', k), real=round(v['real'], 1), sig=round(v['sig'], 1),
                                      dd_nyata=round(dd_k.get(k, 0), 1), dd_backtest=dd_bt.get(k), order_total=n_live.get(k, 0))
                              for k, v in sorted(per.items())},
                saldo=saldo, ekuitas=e.get('equity'), dd_backtest=dd_all, saldo_harian=(db.kv_get('saldo_harian') or [])[-14:], cek=cek)


def save_review(minggu, judul, t_from, t_to, temuan, ringkasan=''):
    """Simpan review satu minggu (angka dihitung ulang saat disimpan supaya beku sebagai arsip)."""
    data = compute(t_from, t_to); c = db.conn()
    c.execute('INSERT OR REPLACE INTO reviews (minggu, judul, created, dari, sampai, ringkasan, temuan, data) VALUES (?,?,?,?,?,?,?,?)',
              (minggu, judul, int(time.time()), t_from, t_to, ringkasan, json.dumps(temuan), json.dumps(data)))
    c.commit()
    return c.execute('SELECT id FROM reviews WHERE minggu=?', (minggu,)).fetchone()['id']


def add_improve(tanggal, judul, kategori, alasan, uji='', status='usulan', commit='', hasil='', review_id=None):
    c = db.conn(); now = int(time.time())
    c.execute('INSERT INTO improve (tanggal, judul, kategori, alasan, uji, status, komit, hasil, review_id, created, updated) '
              'VALUES (?,?,?,?,?,?,?,?,?,?,?)', (tanggal, judul, kategori, alasan, uji, status, commit, hasil, review_id, now, now))
    c.commit()


def set_status(iid, status, commit=None, hasil=None):
    c = db.conn()
    c.execute('UPDATE improve SET status=?, komit=COALESCE(?, komit), hasil=COALESCE(?, hasil), updated=? WHERE id=?',
              (status, commit, hasil, int(time.time()), iid))
    c.commit()


def auto_weekly(now=None):
    """Sabtu 07:00 WIB: draf review minggu ini (Senin-Minggu WIB; dipanggil Senin-Jumat = minggu lalu) dari angka otomatis + kabar Telegram.
    Tidak menimpa review yang sudah ada;
    temuan & rekomendasi lengkap tetap ditulis di sesi review bersama Claude (save_review dengan minggu yang sama menggantikan draf ini)."""
    import calendar
    from datetime import date, timedelta
    now = now or time.time()
    today = date(*time.gmtime(now + 7 * 3600)[:3])                 # tanggal WIB
    mon = today - timedelta(days=today.weekday() + (0 if today.weekday() >= 5 else 7))   # Sabtu/Minggu: minggu berjalan
    y, w, _ = mon.isocalendar(); minggu = f'{y}-W{w:02d}'
    c = db.conn()
    if c.execute('SELECT 1 FROM reviews WHERE minggu=?', (minggu,)).fetchone():
        return None
    dari = calendar.timegm(mon.timetuple()) - 7 * 3600; sampai = dari + 7 * 86400
    d = compute(dari, sampai)
    BL = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
    sun = mon + timedelta(days=6); n = (mon - date(2026, 12, 14)).days // 7 + 1
    judul = f'Minggu {n} · {mon.day}–{sun.day} {BL[sun.month - 1]} {sun.year}'
    f1 = lambda v: f'{v:+,.1f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    temuan = []
    for k, xs in d['cek'].items():
        for x in xs:
            temuan.append(dict(tingkat='merah' if k in ('R1', 'R3') else 'kuning', judul=f'Aturan {k} menyala', isi=x))
    if d['selesai']:
        ok = d['biaya_selip'] is None or d['biaya_selip'] <= 3
        temuan.append(dict(tingkat='hijau' if ok else 'kuning', judul=f'{d["selesai"]} order selesai',
                           isi=f'Nyata {f1(d["nyata"])} sen vs sinyal {f1(d["sinyal"])} sen; menang {d["menang"]} order'
                               + (f'; biaya + selip rata-rata {f1(d["biaya_selip"])} sen per trade.' if d['biaya_selip'] is not None else '.')))
    sh = [x for x in d['saldo_harian'] if dari <= x['t'] < sampai + 86400]
    if len(sh) >= 2:
        temuan.append(dict(tingkat='hijau', judul='Saldo', isi=f'{rb(sh[0]["saldo"])} → {rb(sh[-1]["saldo"])} sen ({f1(sh[-1]["saldo"] - sh[0]["saldo"])} sen, termasuk deposit/trade manual).'))
    ring = (f'Draf otomatis Sabtu 07:00 WIB. {d["sinyal_live"]} sinyal live, {d["order"]} order, {d["telat"]} telat, {d["tanpa_order"]} tanpa order. '
            'Temuan & rekomendasi lengkap ditulis di sesi review (kirim "review minggu ini" ke Claude).')
    save_review(minggu, judul, dari, sampai, temuan, ring)
    from . import notify
    merah = [t for t in temuan if t['tingkat'] != 'hijau']
    notify.send(f'Review {judul} (draf otomatis)\n' + '\n'.join(f'• {t["judul"]}: {t["isi"]}' for t in temuan[:8])
                + ('\nTidak ada aturan yang menyala.' if not merah else '') + '\nBuka menu Hasil → Review mingguan; bahas dengan Claude: "review minggu ini".')
    return minggu


def page():
    c = db.conn(); now = int(time.time())
    revs = []
    for r in c.execute('SELECT * FROM reviews ORDER BY dari DESC LIMIT 26'):
        d = dict(r); d['temuan'] = json.loads(d['temuan'] or '[]'); d['data'] = json.loads(d['data'] or '{}')
        d['usulan'] = [dict(x) for x in c.execute('SELECT * FROM improve WHERE review_id=? ORDER BY id', (d['id'],))]
        revs.append(d)
    imp = [dict(x) for x in c.execute('SELECT * FROM improve ORDER BY tanggal DESC, id DESC')]
    return dict(rules=[dict(kode=k, isi=a, tindakan=b) for k, a, b in RULES], status=STATUS, reviews=revs, buku=imp,
                live=compute(now - 7 * 86400, now))
