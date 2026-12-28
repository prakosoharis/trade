# Harga bitcoin dari data publik Binance USDT-M futures (tanpa kunci API, tanpa akun): candle 1 menit BTCUSDT disimpan sym 'BTC' tf 'M1'
# untuk chart halaman Bitcoin dan angka bitcoin di konteks pasar. Sumbernya sama dengan data backtest bitcoin (data.binance.vision).
import logging
import time

import requests

from .. import db

log = logging.getLogger('binance')
URL = 'https://fapi.binance.com/fapi/v1/klines'
SYM, SIMPAN_HARI, HALAMAN = 'BTC', 160, 4         # isi awal 160 hari bertahap (4 halaman x 1.500 menit per putaran, ±4 detik)


def sync():
    """Ambil candle baru (termasuk candle menit berjalan) lalu perbarui ringkasan bitcoin di kv 'btc'. Return jumlah candle ditulis."""
    now = int(time.time() // 60)
    last = db.last_t(SYM, 'M1')
    start = last if last else now - SIMPAN_HARI * 1440
    n = 0
    for _ in range(HALAMAN):
        r = requests.get(URL, params=dict(symbol='BTCUSDT', interval='1m', startTime=start * 60000, limit=1500), timeout=20)
        r.raise_for_status()
        k = r.json()
        if not k:
            break
        db.put_candles(SYM, 'M1', [(x[0] // 60000, float(x[1]), float(x[2]), float(x[3]), float(x[4]), round(float(x[5])), None) for x in k])
        n += len(k)
        if len(k) < 1500:
            break
        start = k[-1][0] // 60000 + 1
    c = db.conn()
    c.execute("DELETE FROM candles WHERE sym=? AND tf='M1' AND t<?", (SYM, now - (SIMPAN_HARI + 5) * 1440)); c.commit()
    last = c.execute("SELECT t, c FROM candles WHERE sym=? AND tf='M1' ORDER BY t DESC LIMIT 1", (SYM,)).fetchone()
    if last and now - last['t'] <= 10:                # ringkasan hanya dari candle terbaru (selama isi awal: tetap angka Coinbase)
        def lalu(m):
            r = c.execute("SELECT c FROM candles WHERE sym=? AND tf='M1' AND t<=? ORDER BY t DESC LIMIT 1", (SYM, last['t'] - m)).fetchone()
            return round((last['c'] / r['c'] - 1) * 100, 2) if r else None
        db.kv_set('btc', dict(price=last['c'], ch1h=lalu(60), ch24h=lalu(1440), src='Binance futures'))
    return n
