# Mesin dasar, dipindahkan dari mesin_uji/scripts/p3_common.py supaya sinyal live = sinyal backtest:
# candle M15/H1 + ukuran (max ATR14, median rentang jam NY sama 20 hari), hari dagang 18:00-17:00 NY, fraktal 2-2,
# arah besar (GLD 65 hari), saklar Fed (bunga 2 tahun 60 hari), arus ETF 20 hari, simulasi tiket.
import bisect
import statistics as st
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')
EP = date(1970, 1, 1)
_oc = {}


def nyoff(t):
    """Selisih menit New York terhadap UTC untuk menit UTC t."""
    h = t // 60
    o = _oc.get(h)
    if o is None:
        o = int(datetime.fromtimestamp(h * 3600, NY).utcoffset().total_seconds() // 60)
        _oc[h] = o
    return o


def ny_dt(t):
    return datetime(1970, 1, 1) + timedelta(minutes=t + nyoff(t))


def wib(t):
    return datetime(1970, 1, 1) + timedelta(minutes=t + 420)


def wib_s(t, fmt='%d %b %H:%M'):
    return wib(t).strftime(fmt) if t is not None else ''


class Ctx:
    """Data pendukung yang dipakai aturan: GLD (harga + ton), bunga 2 tahun, hari rilis besar."""

    def __init__(self, gld=(), y2=(), events=()):
        self.gd = [date.fromisoformat(r[0]) for r in gld]
        self.gc = [r[1] for r in gld]
        self.gt = [r[2] for r in gld]
        self.yd = [date.fromisoformat(r[0]) for r in y2]
        self.yv = [r[1] for r in y2]
        self.ev_days = {}
        self.ev_times = []
        self.hi_times = []                    # semua rilis AS bintang 3 (kode HI): dipakai strategi Tembus level besar
        for t, code in events:
            if code == 'HI':
                self.hi_times.append(t)
                continue
            self.ev_days[ny_dt(t).date()] = code
            self.ev_times.append(t)
        self.ev_times.sort(); self.hi_times.sort()

    def trend_up(self, d):
        j = bisect.bisect_right(self.gd, d) - 1
        return None if j < 65 else self.gc[j] > self.gc[j - 65]

    def fed_keras(self, d):
        j = bisect.bisect_right(self.yd, d) - 1
        return None if j < 60 else (self.yv[j] - self.yv[j - 60]) >= 0.25

    def etf(self, d):
        j = bisect.bisect_right(self.gd, d) - 1
        if j < 20 or not self.gt[j] or not self.gt[j - 20]:
            return None, None
        ch = (self.gt[j] / self.gt[j - 20] - 1) * 100
        return ('masuk' if ch >= 1 else 'keluar' if ch <= -1 else 'tenang'), ch

    def near_event(self, t, minutes=15):
        i = bisect.bisect_left(self.ev_times, t - minutes)
        return i < len(self.ev_times) and self.ev_times[i] <= t + minutes

    def hi_block(self, t):
        """Ada rilis AS bintang 3 dari 60 menit sebelum sampai 15 menit sesudah menit t."""
        i = bisect.bisect_left(self.hi_times, t - 60)
        return i < len(self.hi_times) and self.hi_times[i] <= t + 15

    def hi_next(self, t):
        """Menit rilis AS bintang 3 berikutnya sesudah t (None bila belum ada di jadwal)."""
        i = bisect.bisect_right(self.hi_times, t)
        return self.hi_times[i] if i < len(self.hi_times) else None


class Market:
    """Candle M1 emas (urut waktu) beserta candle turunan dan ukuran gerak."""

    def __init__(self, rows, ctx, light=False):
        """light = hanya candle harian (untuk Tren panjang di data 2 tahun): tanpa candle M15/H1 supaya cepat dan hemat memori."""
        self.ctx = ctx
        self.T = [r[0] for r in rows]; self.O = [r[1] for r in rows]; self.H = [r[2] for r in rows]
        self.L = [r[3] for r in rows]; self.C = [r[4] for r in rows]; self.V = [r[5] or 0 for r in rows]
        self.K = [r[6] or 0.0 for r in rows]
        self.N = N = len(rows)
        self.NYT = [self.T[i] + nyoff(self.T[i]) for i in range(N)]
        self.DAYN = [(x + 360) // 1440 for x in self.NYT]
        s0 = 0
        while s0 < N - 200 and self.T[s0 + 200] - self.T[s0] >= 400:   # lewati candle harian di awal file broker
            s0 += 1
        self.s0 = s0
        self.days = days = []
        i = s0
        while i < N:
            j = i; dn = self.DAYN[i]; hi = self.H[i]; lo = self.L[i]
            while j + 1 < N and self.DAYN[j + 1] == dn:
                j += 1; hi = max(hi, self.H[j]); lo = min(lo, self.L[j])
            if j - i >= 60 or j == N - 1:            # hari berjalan dihitung sejak candle pertama (B1 06:05 WIB tidak telat)
                days.append(dict(dn=dn, d=EP + timedelta(dn), a=i, z=j, o=self.O[i], h=hi, l=lo, c=self.C[j]))
            i = j + 1
        for k, x in enumerate(days):
            pc = days[k - 1]['c'] if k else x['o']
            x['tr'] = max(x['h'] - x['l'], abs(x['h'] - pc), abs(x['l'] - pc))
        if light:
            self.M15 = self.H1 = self.SH = self.SL = []
            return
        self.M15 = self.bars(15)
        self.H1 = self.bars(60)
        self.SH, self.SL = self.swings(self.H1)

    def atr_day(self, k, n=14):
        return sum(self.days[m]['tr'] for m in range(k - n, k)) / n if k >= n else None

    def bars(self, tf):
        T, H, L, C, O, N = self.T, self.H, self.L, self.C, self.O, self.N
        out = []; i = self.s0
        while i < N:
            k = T[i] // tf; j = i; h = H[i]; l = L[i]; v = self.V[i]
            while j + 1 < N and T[j + 1] // tf == k:
                j += 1; h = max(h, H[j]); l = min(l, L[j]); v += self.V[j]
            out.append(dict(a=i, z=j, t=k * tf, o=O[i], h=h, l=l, c=C[j], v=v, slot=(self.NYT[i] % 1440) // tf, day=self.DAYN[i]))
            i = j + 1
        for n, b in enumerate(out):
            pc = out[n - 1]['c'] if n else b['o']
            b['tr'] = max(b['h'] - b['l'], abs(b['h'] - pc), abs(b['l'] - pc))
        hist = defaultdict(deque); cur = defaultdict(list); lastday = None
        for n, b in enumerate(out):
            if b['day'] != lastday:
                for sl, rs in cur.items():
                    hist[sl].extend(rs)
                    while len(hist[sl]) > 20:
                        hist[sl].popleft()
                cur = defaultdict(list); lastday = b['day']
            atr = sum(out[m]['tr'] for m in range(n - 13, n + 1)) / 14 if n >= 13 else None
            med = st.median(hist[b['slot']]) if len(hist[b['slot']]) >= 10 else None
            b['atr'] = atr
            b['uk'] = max(atr, med) if atr and med else None
            cur[b['slot']].append(b['h'] - b['l'])
        return out

    @staticmethod
    def swings(B):
        sh, sl = [], []
        for i in range(2, len(B) - 2):
            if B[i]['h'] > B[i - 1]['h'] and B[i]['h'] > B[i - 2]['h'] and B[i]['h'] >= B[i + 1]['h'] and B[i]['h'] >= B[i + 2]['h']:
                sh.append(i)
            if B[i]['l'] < B[i - 1]['l'] and B[i]['l'] < B[i - 2]['l'] and B[i]['l'] <= B[i + 1]['l'] and B[i]['l'] <= B[i + 2]['l']:
                sl.append(i)
        return sh, sl

    def prev_day(self, e):
        return EP + timedelta(self.DAYN[e]) - timedelta(1)

    def first_idx_ny(self, start, target):
        i = start
        while i < self.N and self.NYT[i] < target:
            i += 1
        return i

    def sim(self, e, side, E, s, tend, tp_mult=None, cost=True, now=None):
        """Tiket dari candle M1 e: SL s dolar, TP tp_mult x s (None = tanpa TP), tutup di tend (menit UTC).
        Hasil: dict status ('aktif' bila data belum sampai tend), r (kelipatan risiko), exit_t, exit_px."""
        T, H, L, O, C, N = self.T, self.H, self.L, self.O, self.C, self.N
        c = self.K[e] / s if cost else 0.0
        slp = E - side * s
        tpp = E + side * tp_mult * s if tp_mult else None
        i = e; last = e
        while i < N and T[i] < tend:
            if i > e and T[i] - T[i - 1] > 360:   # akhir pekan: tutup di harga terakhir sebelum celah
                break
            if (side > 0 and L[i] <= slp) or (side < 0 and H[i] >= slp):
                px = slp if (O[i] - slp) * side >= 0 or i == e else O[i]
                return dict(status='SL', r=(px - E) * side / s - c, exit_t=T[i], exit_px=px)
            if tpp is not None and ((side > 0 and H[i] >= tpp) or (side < 0 and L[i] <= tpp)):
                return dict(status='TP', r=tp_mult - c, exit_t=T[i], exit_px=tpp)
            last = i; i += 1
        if i >= N and T[-1] < tend and not (now is not None and now - T[-1] > 360):
            return dict(status='aktif', r=(C[-1] - E) * side / s - c, exit_t=None, exit_px=None)
        return dict(status='waktu', r=(C[last] - E) * side / s - c, exit_t=T[last], exit_px=C[last])
