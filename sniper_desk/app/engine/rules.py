# Lima aturan sinyal (sama dengan mesin_uji/scripts/s_entries.py, p5.py, a4_smt.py) + kelas risiko + isi kartu.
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
}
TICKET = {'POLA GANDA': 'SL 1,5× ukuran H1, TP 3× SL, tutup 12 jam', 'SMT': 'SL 1,5× ukuran H1, TP 3× SL, tutup 12 jam',
          'P1': 'SL 0,5× gerak harian, tanpa TP, tutup 24 jam', 'B1': 'SL 0,5× gerak harian, tanpa TP, tutup 08:00 NY (20:00 WIB)',
          'T1': 'SL 2× gerak harian 20 hari, keluar saat tutup harian di bawah low 20 hari'}


def px(v):
    return f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def detect(m, silver=None):
    """Semua sinyal di data m. silver = daftar candle H1 perak (t, h, l) untuk SMT, boleh kosong."""
    S = []
    T, O, C, H1 = m.T, m.O, m.C, m.H1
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
    for s in S:
        s['entry'] = s.get('entry_px', O[s['e']])
        s['t_entry'] = T[s['e']] + (1 if s['kind'] == 'T1' else 0)
        classify(m, s)
    return S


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
        bukti, proof = 1, PROOF[('T1', 'semua')]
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
