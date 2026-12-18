# Aturan sinyal (sama dengan mesin_uji/scripts/s_entries.py, p5.py, a4_smt.py, asia_range.py, kaufman7.py) + kelas risiko + isi kartu.
import bisect
import math
from datetime import timedelta

from .. import config
from .core import EP, ny_dt, wib_s

# Bukti backtest per varian (tab "Sistem Sinyal XAU v1", menu.py/menu2.py, data broker 2024-2026, per $20 risiko).
PROOF = {
    ('POLA GANDA', 'searah'): '196 trade, +$7,3 per $20 risiko, untung/rugi 2,0',
    ('POLA GANDA', 'melawan'): 'melawan arah besar: −$0,5 per $20 risiko',
    ('SMT', 'searah'): '127 trade, +$5,5 per $20 risiko, untung/rugi 1,7',
    ('SMT', 'lain'): 'Fed keras atau melawan arah besar: ±$0,7 per $20 risiko',
    ('P1', 'naik'): '150 trade, +$7,9 per $20 risiko, untung/rugi 2,2',
    ('P1', 'turun'): '31 trade, menang 61%, +$6,9 per $20 risiko',
    ('P1', 'keras'): 'Fed keras: ±$0 per $20 risiko',
    ('B1', 'aktif'): '410 trade, +$3,2 per $20 risiko, untung/rugi 1,6',
    ('B1', 'lain'): 'arah besar turun atau Fed keras: ±$0 per $20 risiko',
    ('T1', 'semua'): '22 tahun, +1,05× risiko per trade (+$21 per $20), ±3 kali setahun',
    ('ASIA', 'semua'): '12 tahun (2015–2026, mesin bot): +286,8× risiko, untung 11 dari 12 tahun',
    ('H4', 'semua'): '12 tahun (2015–2026, mesin bot): +189,7× risiko, untung 9 dari 12 tahun',
    ('NAKED', 'semua'): '12 tahun (2015–2026, mesin bot): +175,6× risiko, untung 9 dari 12 tahun; sisi jual paling kuat',
    ('TAPS', 'semua'): '12 tahun (2015–2026, mesin bot): +2.049 sen per 0,01 lot, untung 9 dari 12 tahun',
    ('EMA4', 'semua'): '12 tahun (2015–2026, mesin bot): +44,6× risiko, untung 8 dari 12 tahun; SL besar (±$113 di 2026)',
    ('MA', 'semua'): '12 tahun (2015–2026, mesin bot): +3.972 sen per 0,01 lot, untung 8 dari 12 tahun; 2015–2023 ±impas, untung dari era emas liar',
    ('GAP', 'semua'): '12 tahun (2015–2026, mesin bot): +1.522 sen per 0,01 lot, untung 8 dari 12 tahun; lawan arah gap rugi besar',
    ('PAGI7', 'semua'): '12 tahun (2015–2026, mesin bot): +56,1× risiko, untung 9 dari 12 tahun; kuat saat emas liar',
}
TICKET = {'POLA GANDA': 'SL 1,5× ukuran H1, TP 3× SL, tutup 12 jam', 'SMT': 'SL 1,5× ukuran H1, TP 3× SL, tutup 12 jam',
          'P1': 'SL 0,5× gerak harian, tanpa TP, tutup 24 jam', 'B1': 'SL 0,5× gerak harian, tanpa TP, tutup 08:00 NY (20:00 WIB)',
          'T1': 'SL 2× gerak harian 20 hari, keluar saat tutup harian di bawah low 20 hari',
          'ASIA': 'SL di sisi seberang rentang 08:00–11:00 WIB, tanpa TP, tutup 24:00 WIB',
          'PAGI7': 'SL di garis seberang (0,4× gerak harian 20 hari dari harga 07:00 WIB), tanpa TP, tutup 04:55 WIB besok',
          'H4': 'SL di garis seberang (high/low candle 4 jam ±1 pip), tanpa TP, tutup 04:55 WIB besok',
          'NAKED': 'SL di ujung candle 1 jam terendah/tertinggi hari itu, tanpa TP, tutup 04:55 WIB besok',
          'TAPS': 'SL darurat 1,5× gerak harian 20 hari, tanpa TP, tutup 21:30 WIB (posisi Jumat ditutup sebelum pasar libur)',
          'EMA4': 'SL 3× gerak 4 jam (ATR 14), TP 4× gerak 4 jam, tanpa batas waktu (ditahan lewat akhir pekan)',
          'MA': 'SL darurat 2× gerak harian 20 hari, tanpa TP, ditutup saat MA 20 memotong balik MA 60 (ditahan lewat akhir pekan)',
          'GAP': 'SL 3× gerak rata-rata candle 1 jam, tanpa TP, tutup Selasa 01:00 WIB'}


def px(v):
    return f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def detect(m, silver=None):
    """Semua sinyal di data m. silver = daftar candle H1 perak (t, h, l) untuk SMT, boleh kosong."""
    S = []
    T, O, C, H1 = m.T, m.O, m.C, m.H1
    m._h1t = [b['t'] for b in H1]
    # POLA GANDA (dua sisi; kelas dari searah/melawan arah besar)
    for arr, side in ((m.SH, -1), (m.SL, +1)):
        for n in range(1, len(arr)):
            j = arr[n]
            if j + 3 >= len(H1) or not H1[j + 2]['atr']:
                continue
            a = H1[j + 2]['atr']
            for mi in range(n - 1, -1, -1):
                i = arr[mi]
                if j - i > 40:
                    break
                if j - i < 5:
                    continue
                p_i = H1[i]['h'] if side < 0 else H1[i]['l']; p_j = H1[j]['h'] if side < 0 else H1[j]['l']
                if abs(p_i - p_j) > 0.25 * a:
                    continue
                neck = min(H1[q]['l'] for q in range(i, j + 1)) if side < 0 else max(H1[q]['h'] for q in range(i, j + 1))
                ext = max(p_i, p_j) if side < 0 else min(p_i, p_j)
                for k in range(j + 3, min(j + 23, len(H1) - 1)):
                    if (side < 0 and H1[k]['h'] > ext) or (side > 0 and H1[k]['l'] < ext):
                        break
                    if (side < 0 and H1[k]['c'] < neck) or (side > 0 and H1[k]['c'] > neck):
                        u = H1[k]['uk']; e = H1[k + 1]['a']
                        dt = ny_dt(T[e])
                        if u and not (dt.weekday() == 4 and dt.hour >= 15):
                            kata = 'puncak' if side < 0 else 'lembah'
                            S.append(dict(kind='POLA GANDA', side=side, e=e, t_signal=H1[k]['t'] + 60, s=1.5 * u, tp=3.0, tend=T[e] + 720,
                                          why=f'{kata} kembar {px(p_i)} ({wib_s(H1[i]["t"])}) dan {px(p_j)} ({wib_s(H1[j]["t"])}); '
                                              f'candle H1 {wib_s(H1[k]["t"], "%H:%M")} tutup {px(H1[k]["c"])} menembus leher {px(neck)}'))
                        break
                break
    # P1: hari dibuka di bawah high kemarin, candle M15 pertama yang tutup di atasnya
    busy_t = -1
    for k in range(15, len(m.days)):
        x = m.days[k]
        if x['d'] in m.ctx.ev_days:
            continue
        pdh = m.days[k - 1]['h']
        if x['o'] >= pdh:
            continue
        e = None; i = x['a']; jj = None
        while i <= x['z']:
            b = T[i] // 15; j = i
            while j + 1 <= x['z'] and T[j + 1] // 15 == b:
                j += 1
            if C[j] > pdh:
                if j + 1 <= x['z']:
                    e = j + 1; jj = j
                break
            i = j + 1
        if e is None or T[e] <= busy_t:
            continue
        dt = ny_dt(T[e])
        if dt.weekday() == 4 and dt.hour >= 16:
            continue
        a = m.atr_day(k)
        if not a:
            continue
        S.append(dict(kind='P1', side=1, e=e, t_signal=(T[jj] // 15) * 15 + 15, s=0.5 * a, tp=None, tend=T[e] + 1440,
                      why=f'hari dibuka {px(x["o"])} di bawah high kemarin {px(pdh)}; candle M15 '
                          f'{wib_s((T[jj] // 15) * 15, "%H:%M")} tutup {px(C[jj])} di atasnya'))
        res = m.sim(e, 1, O[e], 0.5 * a, T[e] + 1440)
        busy_t = res['exit_t'] or (T[e] + 1440)
    # B1: beli 18:05 NY tiap hari dagang
    for k in range(15, len(m.days)):
        x = m.days[k]
        target = (x['dn'] - 1) * 1440 + 18 * 60 + 5
        e = m.first_idx_ny(x['a'], target)
        if e > x['z'] or m.NYT[e] - target > 30:
            continue
        a = m.atr_day(k)
        if not a:
            continue
        tend = T[e] + (x['dn'] * 1440 + 8 * 60 - m.NYT[e])
        S.append(dict(kind='B1', side=1, e=e, t_signal=T[e], s=0.5 * a, tp=None, tend=tend,
                      why=f'beli di awal hari dagang (06:05 WIB); gerak harian rata-rata {px(a)}'))
    # T1: tutup harian di atas tutup tertinggi 55 hari (swing)
    k = 56
    while k < len(m.days):
        x = m.days[k]
        if x['z'] < m.N - 1 and x['c'] > max(m.days[q]['c'] for q in range(k - 55, k)):
            a20 = m.atr_day(k + 1, 20)
            S.append(dict(kind='T1', side=1, e=x['z'], t_signal=T[x['z']] + 1, s=2 * a20, tp=None, tend=None, day_k=k, entry_px=x['c'],
                          why=f'tutup harian {px(x["c"])} di atas tutup tertinggi 55 hari'))
            r = sim_t1(m, k)
            if r['status'] == 'aktif':
                break
            k = r['day_exit'] + 1
        else:
            k += 1
    # SMT: emas cetak puncak/lembah baru, perak tidak (perak = candle H1 di +-1 jam)
    if silver:
        sm = {t: (h, l) for t, h, l in silver}
        def sx(t, f):
            v = [sm[t + d][0 if f == 'h' else 1] for d in (-60, 0, 60) if t + d in sm]
            return (max(v) if f == 'h' else min(v)) if v else None
        for arr, side, f in ((m.SH, -1, 'h'), (m.SL, 1, 'l')):
            for q in range(1, len(arr)):
                k, p = arr[q], arr[q - 1]
                if k - p > 60 or k + 3 >= len(H1):
                    continue
                g_new = H1[k]['h'] > H1[p]['h'] if side < 0 else H1[k]['l'] < H1[p]['l']
                sk, sp = sx(H1[k]['t'], f), sx(H1[p]['t'], f)
                if not g_new or sk is None or sp is None:
                    continue
                s_new = sk > sp if side < 0 else sk < sp
                if s_new:
                    continue
                e = H1[k + 3]['a']; u = H1[k + 2]['uk']
                if not u or T[e] // 60 - H1[k]['t'] // 60 > 6:
                    continue
                dt = ny_dt(T[e])
                if dt.weekday() == 4 and dt.hour >= 15:
                    continue
                kata = 'puncak' if side < 0 else 'lembah'
                S.append(dict(kind='SMT', side=side, e=e, t_signal=H1[k + 2]['t'] + 60, s=1.5 * u, tp=3.0, tend=T[e] + 720,
                              why=f'emas cetak {kata} baru {px(H1[k][f])} ({wib_s(H1[k]["t"])}), perak tidak '
                                  f'({sk:.3f} vs {sp:.3f})'))
    # ASIA (video @tradebydata.id): high/low 08:00-11:00 WIB; harga menembus high = beli, low = jual (tembusan pertama saja),
    # SL di sisi seberang, tanpa TP, tutup 24:00 WIB. PAGI7 (ide Perry Kaufman): garis 0,4x ATR 20 hari di atas & bawah harga 07:00 WIB,
    # tembusan pertama diikuti, garis seberang = SL, tutup 04:55 WIB besok. Masuk di candle M1 sesudah menit tembus (order pasar bot).
    for k in range(21, len(m.days)):
        x = m.days[k]
        if x['z'] - x['a'] < 600 and k < len(m.days) - 1:
            continue                                                       # hari pendek (libur) dilewati; hari berjalan (live) tetap diperiksa
        d0 = ((T[x['a']] + 420) // 1440) * 1440 - 420                     # tengah malam WIB (menit UTC) hari dagang ini
        lo_i, hi_i = x['a'], x['z'] + 1
        def at(t): return bisect.bisect_left(T, t, lo_i, hi_i)
        i, j = at(d0 + 480), at(d0 + 660)
        if j - i >= 150 and j < hi_i:                                       # rentang lengkap (data sudah lewat 11:00 WIB)
            sig = _tembus(m, j, at(d0 + 1440), max(m.H[i:j]), min(m.L[i:j]))
            if sig:
                side, e, lvl, opp = sig
                S.append(dict(kind='ASIA', side=side, e=e, t_signal=T[e - 1] + 1, s=abs(O[e] - opp), tp=None, tend=d0 + 1440,
                              why=f'rentang 08:00–11:00 WIB {px(min(m.L[i:j]))}–{px(max(m.H[i:j]))}; harga menembus '
                                  f'{"high" if side > 0 else "low"} {px(lvl)} pukul {wib_s(T[e - 1], "%H:%M")} WIB'))
        a = m.atr_day(k, 20); q = at(d0 + 420); p = q - 1
        if a and q < hi_i and p >= lo_i and d0 + 420 - T[p] <= 10:          # harga 07:00 WIB sudah ada
            P0 = C[p]; dist = 0.4 * a
            sig = _tembus(m, p + 1, at(d0 + 1440 + 295), P0 + dist, P0 - dist)
            if sig:
                side, e, lvl, opp = sig
                S.append(dict(kind='PAGI7', side=side, e=e, t_signal=T[e - 1] + 1, s=abs(O[e] - opp), tp=None, tend=d0 + 1440 + 295,
                              why=f'harga 07:00 WIB {px(P0)}, garis ±{px(dist)} (0,4× gerak harian 20 hari {px(a)}); harga menembus '
                                  f'{px(lvl)} pukul {wib_s(T[e - 1], "%H:%M")} WIB'))
        # H4 (video @tradebydata.id, forum MQL5 2015): candle 4 jam WIB 06-10, 10-14, 14-18, 18-22, 22-02. Tiap candle selesai (mulai 10:00):
        # garis = high + 1 pip & low - 1 pip, berlaku sampai candle berikutnya selesai lalu pindah ke candle baru; tembusan pertama diikuti,
        # garis seberang = SL, tanpa TP, tutup 04:55 WIB besok. Satu trade per hari.
        end_i = at(d0 + 1440 + 295)
        for st in (360, 600, 840, 1080, 1320):
            ci, cj = at(d0 + st), at(d0 + st + 240)
            if cj - ci < 150 or cj >= hi_i:
                continue                                                      # candle belum selesai / data bolong
            up, dn = max(m.H[ci:cj]) + 0.1, min(m.L[ci:cj]) - 0.1
            stop = end_i if st == 1320 else min(end_i, at(d0 + st + 480))
            hit = next((x for x in range(cj, min(stop, m.N - 1)) if m.H[x] >= up or m.L[x] <= dn), None)
            if hit is None:
                continue
            sig = _tembus(m, hit, stop, up, dn)
            if sig:
                side, e, lvl, opp = sig
                S.append(dict(kind='H4', side=side, e=e, t_signal=T[e - 1] + 1, s=abs(O[e] - opp), tp=None, tend=d0 + 1440 + 295,
                              why=f'candle 4 jam {wib_s(T[ci], "%H:%M")}–{wib_s(T[cj - 1] + 1, "%H:%M")} WIB {px(dn + 0.1)}–{px(up - 0.1)}; harga menembus '
                                  f'{px(lvl)} pukul {wib_s(T[e - 1], "%H:%M")} WIB'))
            break
        # NAKED (video @tradebydata.id, Furhan Khan 2005): candle 1 jam WIB terendah hari itu (mulai 06:00); candle pertama yang sama sekali tidak
        # menyentuhnya = naked bar -> beli saat harga menembus high naked bar, SL di low candle terendah. Candle lebih rendah muncul -> ulang.
        # Jual kebalikannya (candle tertinggi). Tutup 04:55 WIB besok, paling banyak satu trade per sisi per hari.
        for side in (1, -1):
            ext = naked = None
            for hh in range(6, 29):
                ci, cj = at(d0 + hh * 60), at(d0 + hh * 60 + 60)
                if cj <= ci:
                    continue
                if naked:
                    lvl, sl = naked
                    hit = next((x for x in range(ci, min(cj, end_i, m.N - 1)) if (m.H[x] >= lvl if side > 0 else m.L[x] <= lvl)), None)
                    if hit is not None:
                        e = hit + 1
                        if e < end_i and m.T[e] - m.T[hit] <= 360 and (O[e] - sl) * side > 0:
                            S.append(dict(kind='NAKED', side=side, e=e, t_signal=T[hit] + 1, s=abs(O[e] - sl), tp=None, tend=d0 + 1440 + 295,
                                          why=f'naked bar {wib_s(naked_t, "%H:%M")} WIB tidak menyentuh candle {"terendah" if side > 0 else "tertinggi"} '
                                              f'{wib_s(ext_t, "%H:%M")} WIB; harga menembus {px(lvl)} pukul {wib_s(T[hit], "%H:%M")} WIB'))
                        break
                if cj >= hi_i or cj - ci < 30:
                    break                                                     # candle belum selesai (live) atau data bolong
                hi, lo = max(m.H[ci:cj]), min(m.L[ci:cj])
                if ext is None or (side > 0 and lo < ext[1]) or (side < 0 and hi > ext[0]):
                    ext, ext_t, naked = (hi, lo), T[ci], None
                elif naked is None and ((side > 0 and lo > ext[0]) or (side < 0 and hi < ext[1])):
                    naked, naked_t = ((hi, ext[1]) if side > 0 else (lo, ext[0])), T[ci]
        # GAP (artikel MQL5 Abdullah Uyghur Tuna; video @tradebydata.id): Senin 06:05 WIB ikut arah gap akhir pekan (buka Senin - tutup Jumat),
        # SL 3x ATR 14 candle 1 jam, tutup Selasa 01:00 WIB.
        if (EP + timedelta((d0 + 420) // 1440)).weekday() == 0 and x['a'] > 0 and T[x['a']] - T[x['a'] - 1] > 600:
            gap = O[x['a']] - C[x['a'] - 1]; e = at(d0 + 365)
            if gap and e < hi_i and T[e] - (d0 + 365) <= 10:
                h1 = bisect.bisect_right(m._h1t, T[e]) - 2                        # candle 1 jam terakhir yang sudah selesai
                a1 = m.H1[h1]['atr'] if h1 >= 0 else None
                if a1:
                    S.append(dict(kind='GAP', side=1 if gap > 0 else -1, e=e, t_signal=T[e], s=3 * a1, tp=None, tend=d0 + 1440 + 60,
                                  why=f'gap akhir pekan {"naik" if gap > 0 else "turun"} {px(abs(gap))} (tutup Jumat {px(C[x["a"] - 1])}, buka Senin {px(O[x["a"]])})'))
        # TAPS (aturan Frank Taps, dikutip G. Raschetti MQL5 2008; video @tradebydata.id): harga 02:00 WIB di atas harga 21:30 WIB = beli,
        # tutup 21:30 WIB hari dagang berikutnya. Aturan asli tanpa SL; bot memakai SL darurat 1,5x ATR 20 hari (dipilih di 2015-2023, dicek 2024-2026).
        q0, q1 = at(d0 + 1290), at(d0 + 1560)
        a20 = m.atr_day(k, 20)
        if a20 and q1 < hi_i and q0 - 1 >= lo_i and d0 + 1290 - T[q0 - 1] <= 10 and d0 + 1560 - T[q1 - 1] <= 10 and C[q1 - 1] > C[q0 - 1]:
            nd = 3 if (EP + timedelta((d0 + 420) // 1440)).weekday() == 4 else 1     # Jumat -> Senin (bot menutup sebelum akhir pekan)
            S.append(dict(kind='TAPS', side=1, e=q1, t_signal=T[q1 - 1] + 1, s=1.5 * a20, tp=None, tend=d0 + 1440 * nd + 1290,
                          why=f'harga 02:00 WIB {px(C[q1 - 1])} di atas harga 21:30 WIB {px(C[q0 - 1])}: arah naik malam ini cenderung berlanjut'))
    # EMA4 (artikel Nasarudin Redoy, MQL5 Okt 2026; video @tradebydata.id): tiap candle 4 jam selesai, tutup di atas EMA 100 = buy stop di high
    # 15 candle terakhir, di bawah = sell stop di low 15 candle; order berlaku satu candle. SL 3x ATR 14, TP 4x ATR, tanpa batas waktu, satu posisi saja.
    B4 = m.bars(240); n4 = len(B4); ema = []
    for q in range(n4):
        ema.append(B4[q]['c'] if not q else ema[-1] + (B4[q]['c'] - ema[-1]) * 2 / 101)
    busy = -1
    for q in range(120, n4 - 1):
        nb = B4[q + 1]
        if nb['a'] <= busy or not B4[q]['atr']:
            continue
        side = 1 if B4[q]['c'] > ema[q] else -1
        lvl = max(B4[j]['h'] for j in range(q - 14, q + 1)) if side > 0 else min(B4[j]['l'] for j in range(q - 14, q + 1))
        hit = next((x for x in range(nb['a'], min(nb['z'] + 1, m.N - 1)) if (m.H[x] >= lvl if side > 0 else m.L[x] <= lvl)), None)
        if hit is None:
            continue
        e = hit + 1; s_ = 3 * B4[q]['atr']
        S.append(dict(kind='EMA4', side=side, e=e, t_signal=T[hit] + 1, s=s_, tp=4 / 3, tend=None,
                      why=f'candle 4 jam {wib_s(B4[q]["t"], "%d %b %H:%M")} WIB tutup {px(B4[q]["c"])} {"di atas" if side > 0 else "di bawah"} EMA 100 {px(ema[q])}; '
                          f'harga menembus {"high" if side > 0 else "low"} 15 candle {px(lvl)} pukul {wib_s(T[hit], "%H:%M")} WIB'))
        r = sim_hold(m, e, side, O[e], s_, 4 / 3)
        if r['status'] == 'aktif':
            break
        busy = r['exit_i']
    # MA (riset Antonio Obando Urquieta, Bank Sentral Bolivia 2010; video @tradebydata.id memakai 15 menit): MA 20 di atas MA 60 (simple, candle 15 menit)
    # = beli, di bawah = jual; tiap persilangan posisi lama ditutup dan arah baru dibuka. SL darurat 2x ATR harian 20 hari (dipilih di 2015-2023).
    want = ma_want(m); M15 = m.M15; dk = {x['dn']: q for q, x in enumerate(m.days)}
    for q in range(61, len(M15) - 1):
        if want[q] is None or want[q - 1] is None or want[q] == want[q - 1]:
            continue
        e = M15[q + 1]['a']; kd = dk.get(m.DAYN[e]); a20 = m.atr_day(kd, 20) if kd else None
        if not a20:
            continue
        S.append(dict(kind='MA', side=want[q], e=e, t_signal=T[e], s=2 * a20, tp=None, tend=None, kq=q,
                      why=f'candle 15 menit {wib_s(M15[q]["t"], "%H:%M")} WIB: MA 20 pindah ke {"atas" if want[q] > 0 else "bawah"} MA 60'))
    for s in S:
        s['entry'] = s.get('entry_px', O[s['e']])
        s['t_entry'] = T[s['e']] + (1 if s['kind'] == 'T1' else 0)
        classify(m, s)
    return S


def _tembus(m, a, b, up, dn):
    """Menit pertama di [a, b) yang menembus up (beli) atau dn (jual). Kembalikan (sisi, indeks masuk, garis, garis seberang)."""
    for x in range(a, min(b, m.N - 1)):
        hu, hd = m.H[x] >= up, m.L[x] <= dn
        if hu and hd:
            return None                                                    # dua sisi di menit yang sama: tidak jelas, lewati
        if hu or hd:
            side = 1 if hu else -1; opp = dn if hu else up; e = x + 1
            if e >= b or (m.O[e] - opp) * side <= 0 or m.T[e] - m.T[x] > 360:
                return None                                                # harga sudah lewat garis seberang / celah akhir pekan
            return side, e, up if hu else dn, opp
    return None


def ma_want(m):
    """Arah MA 20 vs MA 60 (simple) di tiap candle 15 menit: 1 = di atas, -1 = di bawah, None = data belum cukup. Disimpan di m."""
    if getattr(m, '_ma_want', None) is None:
        cl = [b['c'] for b in m.M15]; w = [None] * len(cl)
        if len(cl) > 60:
            s20 = sum(cl[40:60]); s60 = sum(cl[:60])
            for q in range(60, len(cl)):
                s20 += cl[q] - cl[q - 20]; s60 += cl[q] - cl[q - 60]
                w[q] = 1 if s20 / 20 > s60 / 60 else -1
        m._ma_want = w
    return m._ma_want


def sim_ma(m, s):
    """Posisi MA: keluar di SL darurat, atau di harga buka candle sesudah MA 20 memotong balik (status 'keluar'). Tanpa batas waktu."""
    want = ma_want(m); M15 = m.M15; side, E, e = s['side'], s['entry'], s['e']
    c = m.K[e] / s['s']; slp = E - side * s['s']
    for q in range(s['kq'] + 1, len(M15)):
        b = M15[q]
        for i in range(max(b['a'], e), b['z'] + 1):
            if (side > 0 and m.L[i] <= slp) or (side < 0 and m.H[i] >= slp):
                pxx = slp if (m.O[i] - slp) * side >= 0 or i == e else m.O[i]
                return dict(status='SL', r=(pxx - E) * side / s['s'] - c, exit_t=m.T[i], exit_px=pxx)
        if q + 1 < len(M15) and want[q] is not None and want[q] != side:
            x = M15[q + 1]['a']
            return dict(status='keluar', r=(m.O[x] - E) * side / s['s'] - c, exit_t=m.T[x], exit_px=m.O[x])
    return dict(status='aktif', r=(m.C[-1] - E) * side / s['s'] - c, exit_t=None, exit_px=None)


def sim_hold(m, e, side, E, s, tp_mult):
    """Tiket tanpa batas waktu dan tidak ditutup sebelum akhir pekan (EMA4): keluar hanya di SL atau TP. Celah melompati SL = keluar di harga buka."""
    c = m.K[e] / s; slp = E - side * s; tpp = E + side * tp_mult * s
    for i in range(e, m.N):
        if (side > 0 and m.L[i] <= slp) or (side < 0 and m.H[i] >= slp):
            pxx = slp if (m.O[i] - slp) * side >= 0 or i == e else m.O[i]
            return dict(status='SL', r=(pxx - E) * side / s - c, exit_t=m.T[i], exit_px=pxx, exit_i=i)
        if i > e and ((side > 0 and m.H[i] >= tpp) or (side < 0 and m.L[i] <= tpp)):
            return dict(status='TP', r=tp_mult - c, exit_t=m.T[i], exit_px=tpp, exit_i=i)
    return dict(status='aktif', r=(m.C[-1] - E) * side / s - c, exit_t=None, exit_px=None, exit_i=m.N)


def sim_t1(m, k):
    x = m.days[k]; ent = x['c']; risk = 2 * m.atr_day(k + 1, 20); sl = ent - risk; q = k + 1
    while q < len(m.days):
        y = m.days[q]
        if y['l'] <= sl:
            pxx = min(y['o'], sl)
            return dict(status='SL', r=(pxx - ent) / risk, exit_t=m.T[y['z']], exit_px=pxx, day_exit=q)
        if y['z'] < m.N - 1 and y['c'] < min(m.days[j]['c'] for j in range(q - 20, q)):
            return dict(status='keluar', r=(y['c'] - ent) / risk, exit_t=m.T[y['z']], exit_px=y['c'], day_exit=q)
        q += 1
    return dict(status='aktif', r=(m.days[-1]['c'] - ent) / risk, exit_t=None, exit_px=None, day_exit=len(m.days))


def track(m, s, now=None):
    """Status sinyal pada data m (sinyal dari detect)."""
    if s['kind'] == 'T1':
        return sim_t1(m, s['day_k'])
    if s['kind'] == 'EMA4':
        return sim_hold(m, s['e'], s['side'], s['entry'], s['s'], s['tp'])
    if s['kind'] == 'MA':
        return sim_ma(m, s)
    return m.sim(s['e'], s['side'], s['entry'], s['s'], s['tend'], s['tp'], now=now)


def classify(m, s):
    d = EP + timedelta(m.DAYN[s['e']]) - timedelta(1)
    ctx = m.ctx; side = s['side']
    tu, fk = ctx.trend_up(d), ctx.fed_keras(d)
    etf, etf_ch = ctx.etf(d)
    searah = tu is not None and ((tu and side > 0) or (not tu and side < 0))
    kind = s['kind']
    if kind == 'POLA GANDA':
        bukti = 0 if searah else 2; proof = PROOF[(kind, 'searah' if searah else 'melawan')]
    elif kind == 'SMT':
        ok = searah and fk is False
        bukti = 0 if ok else 2; proof = PROOF[(kind, 'searah' if ok else 'lain')]
    elif kind == 'P1':
        if tu is None:
            bukti, proof = 2, PROOF[('P1', 'keras')]
        elif tu:
            bukti = 2 if fk else 0; proof = PROOF[('P1', 'keras' if fk else 'naik')]
        else:
            bukti, proof = 1, PROOF[('P1', 'turun')]
    elif kind == 'B1':
        ok = tu is True and fk is False
        bukti = 0 if ok else 2; proof = PROOF[('B1', 'aktif' if ok else 'lain')]
    else:
        bukti, proof = 1, PROOF[(kind, 'semua')]
    etf_searah = (etf == 'masuk' and side > 0) or (etf == 'keluar' and side < 0)
    etf_lawan = (etf == 'masuk' and side < 0) or (etf == 'keluar' and side > 0)
    if searah and etf_searah:
        lamp, lp = 'hijau', 0
    elif tu is not None and not searah and etf_lawan:
        lamp, lp = 'merah', 2
    else:
        lamp, lp = 'kuning', 1
    ci = min(3, bukti + lp)
    if kind != 'T1' and ctx.near_event(m.T[s['e']]):
        ci = 3
    s['cls'] = config.CLASSES[ci]
    s['lamp'] = lamp
    s['proof'] = proof
    s['context'] = dict(arah_besar=None if tu is None else ('naik' if tu else 'turun'), fed_keras=fk, etf=etf,
                        etf_ch=None if etf_ch is None else round(etf_ch, 2))
    side_w = 'BELI' if side > 0 else 'JUAL'
    s['title'] = f'{kind} {side_w}'
    s['sl'] = s['entry'] - side * s['s']
    s['tp_px'] = s['entry'] + side * s['tp'] * s['s'] if s.get('tp') else None
    s['exit_rule'] = TICKET[kind]
    if kind in ('POLA GANDA', 'SMT'):
        s['late'] = f'jangan masuk bila harga sudah {"di atas" if side > 0 else "di bawah"} {px(s["entry"] + side * s["s"] / 3)}'
    elif kind == 'T1':
        s['late'] = 'masuk paling lambat saat candle harian berikutnya dibuka'
    elif kind in ('ASIA', 'PAGI7', 'H4', 'NAKED', 'TAPS', 'EMA4', 'MA', 'GAP'):
        s['late'] = f'jangan masuk bila harga sudah lewat garis seberang {px(s["sl"])}; paling lambat {wib_s(s["t_entry"] + 30, "%H:%M")} WIB'
    else:
        s['late'] = f'masuk paling lambat {wib_s(s["t_entry"] + 30, "%H:%M")} WIB'
    s['why_full'] = (f'{s["why"]}. Arah besar {s["context"]["arah_besar"] or "?"}, Fed {"keras" if fk else "tidak keras" if fk is False else "?"}, '
                     f'arus ETF {etf or "?"}, lampu {lamp}.')


def lot_for(cls, sl_dist, modal):
    pct = config.RISK_PCT[cls]
    risk_usd = modal * pct / 100
    lot = math.floor(risk_usd / (sl_dist * 100) * 100) / 100
    warn = None
    if lot < 0.01:
        warn = f'lot minimum 0,01 = risiko ${sl_dist:.0f}, di atas jatah ${risk_usd:.0f}'
        lot = 0.01
    return lot, pct, warn
