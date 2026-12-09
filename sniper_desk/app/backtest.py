# Backtest memakai mesin dan aturan yang sama dengan sinyal live (engine.rules.detect + track).
import calendar
import random
from collections import defaultdict
from datetime import datetime

from . import config, db
from .engine.core import Market, wib_s
from .worker import load_ctx


def _m(s):
    return calendar.timegm(datetime.strptime(s, '%Y-%m-%d').timetuple()) // 60


def stats(trades):
    usd = [t['r20'] for t in trades]
    if not usd:
        return dict(n=0)
    eq = pk = dd = 0.0; curve = []
    for t in sorted(trades, key=lambda x: x['exit_t']):
        eq += t['r20']; pk = max(pk, eq); dd = max(dd, pk - eq); curve.append([t['exit_t'], round(eq, 2)])
    pos = sum(u for u in usd if u > 0); neg = -sum(u for u in usd if u < 0)
    return dict(n=len(usd), win=round(100 * sum(u > 0 for u in usd) / len(usd), 1), total=round(sum(usd), 1),
                avg=round(sum(usd) / len(usd), 2), pf=round(pos / neg, 2) if neg else None, dd=round(dd, 1), curve=curve)


def run(kinds=None, start='2024-07-01', end=None, max_class='VERY HIGH', baseline=True):
    kinds = set(kinds or ['POLA GANDA', 'SMT', 'P1', 'B1', 'T1'])
    t0 = _m(start); t1 = _m(end) + 1440 if end else 10 ** 10
    rows = db.candles('XAU', 'M1', t0 - 100 * 1440, t1)
    if len(rows) < 30000:
        return dict(error='data candle belum cukup untuk periode ini')
    m = Market(rows, load_ctx())
    silver = [(r['t'], r['h'], r['l']) for r in db.candles('XAG_USD', 'H1', t0 - 100 * 1440, t1)]
    from .engine.rules import detect, track
    sigs = [s for s in detect(m, silver) if s['kind'] in kinds and t0 <= s['t_entry'] < t1
            and config.CLASSES.index(s['cls']) <= config.CLASSES.index(max_class)]
    trades = []
    for s in sigs:
        res = track(m, s)
        if res['status'] == 'aktif':
            continue
        trades.append(dict(kind=s['kind'], side=s['side'], cls=s['cls'], t_entry=s['t_entry'], entry=round(s['entry'], 2),
                           exit_t=res['exit_t'], exit_px=res['exit_px'], status=res['status'], r20=round(res['r'] * 20, 2),
                           when=wib_s(s['t_entry'], '%Y-%m-%d %H:%M')))
    out = dict(all=stats(trades), smt_note=None if silver else 'SMT butuh data perak H1 dari MT5; periode ini belum punya data perak')
    for key, f in (('kind', lambda t: t['kind']), ('cls', lambda t: t['cls']),
                   ('period', lambda t: '2026' if wib_s(t['t_entry'], '%Y') >= '2026' else '2024-25'),
                   ('month', lambda t: wib_s(t['exit_t'], '%Y-%m'))):
        g = defaultdict(list)
        for t in trades:
            g[f(t)].append(t)
        out[key] = {k: {x: v for x, v in stats(v).items() if x != 'curve'} for k, v in sorted(g.items())}
    if baseline and trades:
        rnd = random.Random(42); by_hour = defaultdict(list)
        for i in range(m.N):
            if t0 <= m.T[i] < t1:
                by_hour[(m.NYT[i] % 1440) // 60].append(i)
        base = []
        for s in sigs:
            if s['kind'] == 'T1':
                continue
            pool = by_hour.get((m.NYT[s['e']] % 1440) // 60)
            if not pool:
                continue
            e = rnd.choice(pool)
            tend = m.T[e] + ((s['tend'] - s['t_entry']) if s['tend'] else 720)
            r = m.sim(e, s['side'], m.O[e], s['s'], tend, s['tp'])
            if r['status'] != 'aktif':
                base.append(r['r'] * 20)
        out['baseline'] = dict(n=len(base), avg=round(sum(base) / len(base), 2) if base else None)
    out['trades'] = sorted(trades, key=lambda t: t['t_entry'], reverse=True)[:500]
    out['data_end'] = wib_s(m.T[-1], '%Y-%m-%d %H:%M')
    return out


def run_and_save(kinds=None, start='2024-07-01', end=None, max_class='VERY HIGH'):
    """Jalankan backtest lalu simpan hasilnya supaya bisa dibuka lagi tanpa menghitung ulang."""
    import json
    import time
    out = run(kinds, start, end, max_class)
    if 'error' in out:
        return out
    params = dict(kinds=sorted(kinds or ['POLA GANDA', 'SMT', 'P1', 'B1', 'T1']), start=start, end=end, max_class=max_class)
    a = out['all']
    summary = dict(n=a.get('n'), total=a.get('total'), avg=a.get('avg'), pf=a.get('pf'), dd=a.get('dd'), data_end=out['data_end'])
    c = db.conn()
    cur = c.execute('INSERT INTO backtests (created, params, summary, result) VALUES (?,?,?,?)',
                    (int(time.time()), json.dumps(params), json.dumps(summary), json.dumps(out)))
    c.commit()
    out['id'] = cur.lastrowid
    out['params'] = params
    return out
