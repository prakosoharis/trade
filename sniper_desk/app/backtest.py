# Backtest memakai mesin dan aturan yang sama dengan sinyal live (engine.rules.detect + track).
import calendar
import random
from collections import defaultdict
from datetime import datetime

from . import config, db
from .engine.core import Market, wib_s
from .strategies import AKTIF_KINDS
from .worker import load_ctx


def _m(s):
    return calendar.timegm(datetime.strptime(s, '%Y-%m-%d').timetuple()) // 60


def stats(trades, key='r20'):
    usd = [t[key] for t in trades]
    if not usd:
        return dict(n=0)
    eq = pk = dd = 0.0; curve = []
    for t in sorted(trades, key=lambda x: x['exit_t']):
        eq += t[key]; pk = max(pk, eq); dd = max(dd, pk - eq); curve.append([t['exit_t'], round(eq, 2)])
    pos = sum(u for u in usd if u > 0); neg = -sum(u for u in usd if u < 0)
    return dict(n=len(usd), win=round(100 * sum(u > 0 for u in usd) / len(usd), 1), total=round(sum(usd), 1),
                avg=round(sum(usd) / len(usd), 2), pf=round(pos / neg, 2) if neg else None, dd=round(dd, 1), curve=curve)


def run(kinds=None, start='2024-07-01', end=None, max_class='VERY HIGH', baseline=True):
    kinds = set(kinds or AKTIF_KINDS)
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
                           sen=round(res['r'] * s['s'], 2),          # sen per 0,01 lot akun cent ($1 gerak = 1 sen), biaya sudah dihitung
                           sl=round(s['sl'], 2), tp=round(s['tp_px'], 2) if s.get('tp_px') else None,
                           when=wib_s(s['t_entry'], '%Y-%m-%d %H:%M')))
    out = dict(all=stats(trades), smt_note=None if silver else 'SMT butuh data perak H1 dari MT5; periode ini belum punya data perak')
    out['kind_cls'] = kind_cls(trades)
    out['sen'] = sen_block(trades)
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
    out['trades'] = sorted(trades, key=lambda t: t['t_entry'], reverse=True)
    out['data_end'] = wib_s(m.T[-1], '%Y-%m-%d %H:%M')
    return out


def kind_cls(trades):
    """Tabel strategi x kelas: jumlah trade, total, dan rata-rata per $20 risiko di tiap kotak."""
    g = defaultdict(list)
    for t in trades:
        g[(t['kind'], t['cls'])].append(t['r20'])
    out = defaultdict(dict)
    for (k, c), v in g.items():
        out[k][c] = dict(n=len(v), total=round(sum(v), 1), avg=round(sum(v) / len(v), 2))
    return dict(out)


def sen_block(trades):
    """Ringkasan dalam sen per 0,01 lot (satuan akun Haris): semua, per strategi, per risiko, per bulan, strategi × risiko/bulan."""
    if not trades or 'sen' not in trades[0]:
        return None
    month = lambda t: wib_s(t['exit_t'], '%Y-%m')
    g = lambda f: {k: [t for t in trades if f(t) == k] for k in sorted({f(t) for t in trades})}
    no_curve = lambda xs: {x: v for x, v in stats(xs, 'sen').items() if x != 'curve'}
    out = dict(all=dict(stats(trades, 'sen'), curve=thin(stats(trades, 'sen').get('curve') or [])))
    out['kind'] = {k: no_curve(v) for k, v in g(lambda t: t['kind']).items()}
    out['cls'] = {k: no_curve(v) for k, v in g(lambda t: t['cls']).items()}
    out['month'] = {k: round(sum(t['sen'] for t in v), 1) for k, v in g(month).items()}
    out['kind_cls'] = {k: {c: round(sum(t['sen'] for t in v if t['cls'] == c), 1) for c in {t['cls'] for t in v}}
                       for k, v in g(lambda t: t['kind']).items()}
    out['kind_month'] = {k: {m: round(sum(t['sen'] for t in v if month(t) == m), 1) for m in sorted({month(t) for t in v})}
                         for k, v in g(lambda t: t['kind']).items()}
    return out


def thin(curve, n=300):
    """Kurva akun cukup sekitar 300 titik untuk digambar; titik terakhir selalu ikut."""
    if len(curve) <= n:
        return curve
    step = -(-len(curve) // n)
    return curve[::step] + ([curve[-1]] if (len(curve) - 1) % step else [])


def save_trades(c, bt_id, trades):
    c.executemany('INSERT INTO backtest_trades (bt_id, kind, side, cls, t_entry, entry, exit_t, exit_px, status, r20, yr, sen, sl, tp) '
                  'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                  [(bt_id, t['kind'], t['side'], t['cls'], t['t_entry'], t.get('entry'), t['exit_t'], t.get('exit_px'), t['status'],
                    t['r20'], wib_s(t['t_entry'], '%Y'), t.get('sen'), t.get('sl'), t.get('tp')) for t in trades])


def run_and_save(kinds=None, start='2024-07-01', end=None, max_class='VERY HIGH'):
    """Jalankan backtest lalu simpan: ringkasan dan tabel di backtests, tiap trade satu baris di backtest_trades."""
    import json
    import time
    out = run(kinds, start, end, max_class)
    if 'error' in out:
        return out
    params = dict(kinds=sorted(kinds or AKTIF_KINDS), start=start, end=end, max_class=max_class)
    a = out['all']
    summary = dict(n=a.get('n'), total=a.get('total'), avg=a.get('avg'), pf=a.get('pf'), dd=a.get('dd'), data_end=out['data_end'])
    trades = out.pop('trades')
    a['curve'] = thin(a.get('curve') or [])
    c = db.conn()
    cur = c.execute('INSERT INTO backtests (created, params, summary, result) VALUES (?,?,?,?)',
                    (int(time.time()), json.dumps(params), json.dumps(summary), json.dumps(out)))
    save_trades(c, cur.lastrowid, trades)
    c.commit()
    out['id'] = cur.lastrowid
    out['params'] = params
    return out


def migrate():
    """Hasil lama menyimpan trade di dalam JSON (maks 500): pindahkan ke backtest_trades dan rampingkan JSON-nya."""
    import json
    c = db.conn()
    for r in c.execute('SELECT id, result FROM backtests').fetchall():
        out = json.loads(r['result'])
        if 'trades' not in out:
            continue
        trades = out.pop('trades')
        if not c.execute('SELECT 1 FROM backtest_trades WHERE bt_id=? LIMIT 1', (r['id'],)).fetchone():
            save_trades(c, r['id'], trades)
        out['trades_partial'] = len(trades) >= 500
        if out.get('all', {}).get('curve'):
            out['all']['curve'] = thin(out['all']['curve'])
        c.execute('UPDATE backtests SET result=? WHERE id=?', (json.dumps(out), r['id']))
    c.commit()
