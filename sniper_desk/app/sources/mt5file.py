# Harga dari MT5 broker: EA SniperFeed menulis candle tertutup (waktu sudah UTC) ke folder /feed.
import json
import logging
import os

from .. import db

log = logging.getLogger('mt5')
FEED = os.environ.get('FEED_DIR', '/feed')
# nama file EA -> nama di database (sama dengan nama yang dipakai mode OANDA)
OTHERS = {'XAGUSD_H1': 'XAG_USD', 'EURUSD_H1': 'EUR_USD', 'USDJPY_H1': 'USD_JPY', 'GBPUSD_H1': 'GBP_USD',
          'USDCAD_H1': 'USD_CAD', 'USDSEK_H1': 'USD_SEK', 'USDCHF_H1': 'USD_CHF'}
_mtime = {}


def _read(name):
    p = os.path.join(FEED, name + '.csv')
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return None
    if _mtime.get(name) == mt:
        return None
    _mtime[name] = mt
    rows = []
    with open(p, encoding='latin-1') as f:
        for line in f:
            x = line.strip().split(',')
            if len(x) < 7:
                continue
            try:
                rows.append((int(x[0]) // 60, float(x[1]), float(x[2]), float(x[3]), float(x[4]), int(x[5]), float(x[6])))
            except ValueError:
                continue
    return rows


def status():
    try:
        with open(os.path.join(FEED, 'status.json'), encoding='latin-1') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def sync():
    """Salin file EA yang berubah ke database. Hasil: jumlah candle emas baru."""
    n = 0
    for name in ('XAUUSD_M1_hist', 'XAUUSD_M1'):
        rows = _read(name)
        if rows:
            db.put_candles('XAU', 'M1', rows); n += len(rows)
    for name, sym in OTHERS.items():
        rows = _read(name)
        if rows:
            db.put_candles(sym, 'H1', rows)
    st = status()
    if st is not None:
        db.kv_set('mt5', st)
    return n


def xmkt():
    """Perubahan 1 jam terakhir pasar lain (dari candle H1 EA) + indeks dolar hitungan."""
    out = {}
    for sym in OTHERS.values():
        h = db.conn().execute("SELECT c FROM candles WHERE sym=? AND tf='H1' ORDER BY t DESC LIMIT 2", (sym,)).fetchall()
        if len(h) == 2:
            out[sym] = dict(price=h[0]['c'], ch1h=round((h[0]['c'] / h[1]['c'] - 1) * 100, 3))
    w = {'EUR_USD': -0.576, 'USD_JPY': 0.136, 'GBP_USD': -0.119, 'USD_CAD': 0.091, 'USD_SEK': 0.042, 'USD_CHF': 0.036}
    have = {k: v for k, v in w.items() if k in out}
    if 'EUR_USD' in have:                         # broker tanpa USDSEK (bobot 4%): hitung dari pasangan yang ada, bobot disesuaikan
        tot = sum(abs(v) for v in w.values()) / sum(abs(v) for v in have.values())
        out['DXY'] = dict(ch1h=round(tot * sum(v * out[k]['ch1h'] for k, v in have.items()), 3))
    db.kv_set('xmkt', out)
    return out
