# Harga dari API OANDA (akun demo/live). Token dibaca dari .env, tidak pernah dicatat ke log.
import calendar
import logging
from datetime import datetime

import requests

from .. import config

log = logging.getLogger('oanda')


def _t(s):
    return calendar.timegm(datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S').timetuple()) // 60


def _iso(t):
    return datetime.utcfromtimestamp(t * 60).strftime('%Y-%m-%dT%H:%M:%SZ')


def candles(instrument, gran='M1', t_from=None, count=5000):
    """Candle harga tengah (mid) yang sudah tutup. Hasil: [(t_menit, o, h, l, c, volume, biaya)]."""
    if not config.OANDA_TOKEN:
        return []
    params = {'granularity': gran, 'price': 'MB' if instrument == 'XAU_USD' else 'M', 'count': count}
    if t_from is not None:
        params['from'] = _iso(t_from)
        params['includeFirst'] = 'false'
    r = requests.get(f'{config.OANDA_URL}/v3/instruments/{instrument}/candles', params=params,
                     headers={'Authorization': f'Bearer {config.OANDA_TOKEN}'}, timeout=20)
    if r.status_code != 200:
        log.warning('OANDA %s %s: HTTP %s', instrument, gran, r.status_code)
        return []
    out = []
    for c in r.json().get('candles', []):
        if not c.get('complete'):
            continue
        m = c['mid'] if 'mid' in c else c['bid']
        cost = 0.0
        if 'bid' in c and 'ask' in c:
            cost = float(c['ask']['c']) - float(c['bid']['c'])
            m = {k: (float(c['bid'][k]) + float(c['ask'][k])) / 2 for k in 'ohlc'}
        out.append((_t(c['time']), float(m['o']), float(m['h']), float(m['l']), float(m['c']), int(c.get('volume', 0)), cost))
    return out
