# Pekerja latar: ambil harga, jalankan aturan tiap menit (putar ulang: tiap 15 menit), pantau status kartu, kirim Telegram.
import logging
import threading
import time

from .strategies import GUGUR, MULAI
from . import config, db, guard, kompas, notify, orders, review
from .engine.core import Ctx, Market
from .engine.rules import detect, lot_for, track
from .sources import mt5file, oanda, public, replay

log = logging.getLogger('worker')
PAIRS = ['XAG_USD', 'EUR_USD', 'USD_JPY', 'GBP_USD', 'USD_CAD', 'USD_SEK', 'USD_CHF', 'SPX500_USD', 'USB02Y_USD', 'USB10Y_USD', 'WTICO_USD']
DXY_W = {'EUR_USD': -0.576, 'USD_JPY': 0.136, 'GBP_USD': -0.119, 'USD_CAD': 0.091, 'USD_SEK': 0.042, 'USD_CHF': 0.036}
SCALP = {('hijau', True): 0, ('hijau', False): 1, ('kuning', True): 1, ('kuning', False): 2, ('merah', True): 2, ('merah', False): 3}


def load_ctx():
    c = db.conn()
    gld = [(r['date'], r['close'], r['tonnes']) for r in c.execute('SELECT * FROM gld ORDER BY date')]
    y2 = [(r['date'], r['val']) for r in c.execute('SELECT * FROM y2 ORDER BY date')]
    ev = [(r['t'], r['code']) for r in c.execute('SELECT t, code FROM events')]
    return Ctx(gld, y2, ev)


class Worker(threading.Thread):
    daemon = True

    def __init__(self):
        super().__init__(name='worker')
        self.ctx = None; self.ctx_at = 0; self.public_at = 0; self.last_detect = None; self.xmkt_at = 0; self.btc_at = 0; self.guard_at = 0

    # ---------- harga ----------
    def now(self):
        if config.MODE == 'replay':
            clock = db.kv_get('clock') or replay.start_minute()
            end = db.last_t('XAU', 'M1') or clock
            clock = min(clock + config.REPLAY_SPEED, end)
            db.kv_set('clock', clock)
            return clock
        return int(time.time() // 60)

    def fetch_oanda(self):
        last = db.last_t('XAU', 'M1')
        start = last if last else int(time.time() // 60) - 90 * 1440
        for _ in range(40):                                   # isi ulang sampai sekarang, 5000 candle per permintaan
            rows = oanda.candles('XAU_USD', 'M1', start)
            if not rows:
                break
            db.put_candles('XAU', 'M1', rows); start = rows[-1][0]
            if len(rows) < 4000:
                break
        if time.time() - self.xmkt_at > 300:
            self.xmkt_at = time.time(); xm = {}
            for p in PAIRS:
                lt = db.last_t(p, 'H1')
                rows = oanda.candles(p, 'H1', lt if lt else int(time.time() // 60) - 300 * 60, 5000)
                if rows:
                    db.put_candles(p, 'H1', rows)
                h = db.candles(p, 'H1', int(time.time() // 60) - 72 * 60)
                if len(h) >= 2:
                    xm[p] = dict(price=h[-1]['c'], ch1h=round((h[-1]['c'] / h[-2]['c'] - 1) * 100, 3))
            if all(p in xm for p in DXY_W):
                ch = sum(w * xm[p]['ch1h'] for p, w in DXY_W.items())
                xm['DXY'] = dict(ch1h=round(ch, 3))
            db.kv_set('xmkt', xm)

    # ---------- aturan ----------
    def run_detect(self, now):
        if self.ctx is None or time.time() - self.ctx_at > 3600:
            self.ctx = load_ctx(); self.ctx_at = time.time()
        rows = db.candles('XAU', 'M1', now - 80 * 1440, now)
        if len(rows) < 20000:
            return
        m = Market(rows, self.ctx)
        silver = [(r['t'], r['h'], r['l']) for r in db.candles('XAG_USD', 'H1', now - 80 * 1440, now)]
        sigs = [s for s in detect(m, silver) if s['kind'] not in GUGUR]   # strategi gugur tidak dicari lagi
        started = db.kv_get('started_at')
        if started is None:
            started = now; db.kv_set('started_at', now)
        modal = float(db.setting('modal', config.MODAL))
        prefix = '[REPLAY] ' if config.MODE == 'replay' else ''
        c = db.conn()
        for s in sigs:
            if s['t_entry'] > now:
                continue
            key = f'{s["kind"]}|{s["side"]}|{s["t_entry"]}'
            row = c.execute('SELECT * FROM signals WHERE key=?', (key,)).fetchone()
            if row and row['status'] != 'aktif':
                continue
            res = track(m, s, now)
            if row is None:
                lot, pct, warn = lot_for(s['cls'], s['s'], modal)
                fresh = s['t_entry'] >= max(started, MULAI.get(s['kind'], 0))   # strategi baru: sinyal sebelum mulai live = riwayat
                src = (config.MODE if fresh else 'riwayat')
                s.update(lot=lot, pct=pct)
                why = s['why_full'] + (f' Catatan lot: {warn}.' if warn else '')
                c.execute('INSERT INTO signals (key,kind,side,cls,t_signal,t_entry,entry,sl,tp,sl_dist,t_end,lot,pct,why,proof,late,exit_rule,lamp,'
                          'status,exit_t,exit_px,r,float_r,source,notified,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                          (key, s['kind'], s['side'], s['cls'], s['t_signal'], s['t_entry'], s['entry'], s['sl'], s['tp_px'], s['s'], s['tend'],
                           lot, pct, why, s['proof'], s['late'], s['exit_rule'], s['lamp'], res['status'], res['exit_t'], res['exit_px'],
                           res['r'] if res['status'] != 'aktif' else None, res['r'] if res['status'] == 'aktif' else None,
                           src, 0 if fresh else 1, int(time.time())))
                c.commit()
                if fresh:
                    orders.create(s, c.execute('SELECT id FROM signals WHERE key=?', (key,)).fetchone()['id'], now, m, res['status'])
                if fresh and notify.allowed(s['cls']) and not notify.quiet_now(now):
                    notify.send(notify.card_text(dict(s, tp=s['tp_px'], why=why), prefix))
                    c.execute('UPDATE signals SET notified=1 WHERE key=?', (key,)); c.commit()
            else:
                if res['status'] == 'aktif':
                    c.execute('UPDATE signals SET float_r=? WHERE key=?', (res['r'], key))
                else:
                    c.execute('UPDATE signals SET status=?, exit_t=?, exit_px=?, r=?, float_r=NULL WHERE key=?',
                              (res['status'], res['exit_t'], res['exit_px'], res['r'], key))
                    orders.signal_done(key, res['status'])
                    if row['source'] != 'riwayat' and notify.allowed(row['cls']):
                        notify.send(notify.status_text(dict(row) | res, prefix))
                c.commit()
        self.save_state(m, now)

    def save_state(self, m, now):
        """Ringkasan untuk Beranda: harga, lampu, dorongan 4 jam, ruang gerak, kelas scalp, atap/lantai aktif."""
        from .engine.rules import classify
        last = m.N - 1
        k = len(m.days) - 1
        i4 = last
        while i4 > 0 and m.T[i4] > m.T[last] - 240:
            i4 -= 1
        push4 = m.C[last] - m.C[i4]
        lamps = {}
        for side in (1, -1):
            s = dict(kind='B1', side=side, e=last, s=1.0, tp=None, t_entry=m.T[last], entry=m.C[last], why='')
            classify(m, s)
            lamps['beli' if side > 0 else 'jual'] = s['lamp']
            ctx_info = s['context']
        ev_today = m.ctx.ev_days.get(m.days[-1]['d']) if m.days else None
        scalp = {}
        for side, name in ((1, 'beli'), (-1, 'jual')):
            ci = SCALP[(lamps[name], (push4 > 0) == (side > 0))] + (1 if ev_today else 0)
            scalp[name] = config.CLASSES[min(3, ci)]
        H1 = m.H1; levels = []
        for idx in m.SH[-12:]:
            if len(H1) - idx <= 120 and all(H1[q]['h'] <= H1[idx]['h'] for q in range(idx + 1, len(H1))):
                levels.append(dict(kind='atap', price=H1[idx]['h'], t=H1[idx]['t']))
        for idx in m.SL[-12:]:
            if len(H1) - idx <= 120 and all(H1[q]['l'] >= H1[idx]['l'] for q in range(idx + 1, len(H1))):
                levels.append(dict(kind='lantai', price=H1[idx]['l'], t=H1[idx]['t']))
        day = m.days[-1] if m.days else None
        db.kv_set('state', dict(
            now=now, t=m.T[last], price=m.C[last], day_open=day['o'] if day else None, day_high=day['h'] if day else None,
            day_low=day['l'] if day else None, atr_day=m.atr_day(k) if k >= 14 else None, push4=round(push4, 2),
            lamps=lamps, scalp=scalp, context=ctx_info, event_today=ev_today, levels=levels, mode=config.MODE))

    # ---------- putaran ----------
    def run(self):
        db.conn()
        if config.MODE == 'replay':
            replay.load_csv()
        while True:
            try:
                if time.time() - self.public_at > 6 * 3600:
                    self.public_at = time.time(); public.refresh_all(); self.ctx = None
                if config.MODE in ('oanda', 'mt5'):
                    if config.MODE == 'oanda':
                        self.fetch_oanda()
                    else:
                        mt5file.sync()
                        if time.time() - self.xmkt_at > 300:
                            self.xmkt_at = time.time(); mt5file.xmkt()
                    if time.time() - self.btc_at > 600:
                        self.btc_at = time.time()
                        try:
                            public.btc()
                        except Exception:
                            pass
                now = self.now()
                step = 15 if config.MODE == 'replay' else 1   # live: tiap menit, order masuk 1–2 menit sesudah jam sinyal
                if self.last_detect is None or now // step != self.last_detect // step:
                    self.last_detect = now
                    self.run_detect(now)
                if config.MODE == 'mt5' and time.time() - self.guard_at >= 60:
                    self.guard_at = time.time(); guard.tick(); kompas.tick(); review.balance_tick()
            except Exception:
                log.exception('putaran gagal')
            time.sleep(0.2 if config.MODE == 'replay' else 10)
