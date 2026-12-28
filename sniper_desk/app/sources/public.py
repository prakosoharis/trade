# Data pendukung gratis: arus ETF GLD (SPDR), bunga 2 tahun (Treasury AS), COT (CFTC), jadwal rilis (ForexFactory),
# bitcoin (Coinbase). Semua tanpa kunci akses.
import calendar
import csv
import io
import logging
import re
import zipfile
from datetime import date, datetime, timedelta

import requests

from .. import config, db

log = logging.getLogger('public')
UA = {'User-Agent': 'SniperXAUDesk/1.0'}


def gld():
    """Arsip harian GLD: harga tutup + ton emas. Disimpan ke tabel gld."""
    url = 'https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en'
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    ss = [re.sub(r'<[^>]+>', '', x) for x in re.findall(r'<si>(.*?)</si>', z.read('xl/sharedStrings.xml').decode('utf8'), re.S)]
    x = z.read('xl/worksheets/sheet2.xml').decode('utf8')

    def val(cell):
        t = re.search(r't="(\w+)"', cell); v = re.search(r'<v>(.*?)</v>', cell)
        if not v:
            return None
        return ss[int(v.group(1))] if t and t.group(1) == 's' else v.group(1)
    rows = []
    for row in re.findall(r'<row[^>]*>(.*?)</row>', x, re.S):
        cells = dict((m.group(1), val(m.group(0))) for m in re.finditer(r'<c r="([A-Z]+)\d+"[^>]*?(?:/>|>.*?</c>)', row, re.S))
        a, b, j = cells.get('A'), cells.get('B'), cells.get('J')
        if a is None or b is None:
            continue
        try:
            d = date(1899, 12, 30) + timedelta(days=int(float(a))) if re.match(r'^\d+(\.\d+)?$', a) else datetime.strptime(a.strip(), '%d-%b-%Y').date()
            c = float(b)
        except ValueError:
            continue
        try:
            tn = float(j) if j not in (None, '') else None
        except ValueError:
            tn = None
        rows.append((d.isoformat(), c, tn))
    db.conn().executemany('INSERT OR REPLACE INTO gld VALUES (?,?,?)', rows)
    db.conn().commit()
    return len(rows)


def treasury_2y(years=None):
    years = years or range(date.today().year - 2, date.today().year + 1)
    n = 0
    for y in years:
        url = (f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all'
               f'?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv')
        r = requests.get(url, headers=UA, timeout=60)
        if r.status_code != 200:
            continue
        rd = csv.reader(io.StringIO(r.text)); h = next(rd)
        if '2 Yr' not in h:
            continue
        k = h.index('2 Yr'); rows = []
        for row in rd:
            if len(row) > k and row[k]:
                rows.append((datetime.strptime(row[0], '%m/%d/%Y').date().isoformat(), float(row[k])))
        db.conn().executemany('INSERT OR REPLACE INTO y2 VALUES (?,?)', rows); n += len(rows)
    db.conn().commit()
    return n


def cot():
    url = ('https://publicreporting.cftc.gov/resource/72hh-3qpy.json?cftc_contract_market_code=088691'
           '&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=8')
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for x in r.json():
        try:
            lo, sh, oi = float(x['m_money_positions_long_all']), float(x['m_money_positions_short_all']), float(x['open_interest_all'])
        except (KeyError, ValueError):
            continue
        out.append(dict(date=x['report_date_as_yyyy_mm_dd'][:10], long=lo, short=sh, net_pct=round((lo - sh) / oi * 100, 1)))
    db.kv_set('cot', out)
    return out


def _put_events(rows):
    db.conn().executemany('INSERT OR REPLACE INTO events VALUES (?,?,?)', rows)
    db.conn().commit()


# Kalender MT5 (kalender_US.csv, s/d 19 Nov 2026) mencatat rilis AS 60 menit lebih lambat dari jam resmi New York (klaim 09:30, ADP 09:15,
# ISM/JOLTS/CB 11:00, lelang 14:00 ...), kecuali judul di bawah ini yang jamnya sudah benar (dicek terhadap jam resmi & lonjakan harga 1 menit).
MT5_JAM_BENAR = {'Nonfarm Payrolls', 'CPI', 'GDP q/q', 'Existing Home Sales', 'Fed Interest Rate Decision'}


def events_from_files():
    rows = []; salah = set()
    for path in config.EVENT_FILES:
        try:
            if path.endswith('konsensus_ff_US.csv'):
                for r in csv.DictReader(open(path)):
                    if r['kode'] in ('NFP', 'CPI'):
                        t = calendar.timegm(datetime.strptime(r['utc'], '%Y-%m-%d %H:%M').timetuple()) // 60
                        rows.append((t, r['kode'], r['kode']))
            elif path.endswith('kalender_US.csv'):
                for line in open(path):
                    p = line.rstrip('\n').split('\t')
                    if len(p) < 6 or not p[0][:4].isdigit():
                        continue
                    t = calendar.timegm(datetime.strptime(p[0][:16], '%Y.%m.%d %H:%M').timetuple()) // 60
                    if p[2] == 'fed-interest-rate-decision' and p[0] >= '2023':
                        rows.append((t, 'FOMC', 'Keputusan Fed'))
                    if p[5] == '3' and p[0][11:16] != '00:00':       # semua rilis AS bintang 3 (jam UTC), untuk Tembus level besar
                        if p[3] in MT5_JAM_BENAR:
                            rows.append((t, 'HI', p[3]))
                        else:
                            salah.add(t); rows.append((t - 60, 'HI', p[3]))
        except OSError:
            continue
    benar = {t for t, code, _ in rows if code == 'HI'}
    hapus = [(t,) for t in salah - benar]                      # baris lama di jam yang salah (sebelum perbaikan 28 Des 2026)
    if hapus:
        db.conn().executemany("DELETE FROM events WHERE code='HI' AND t=?", hapus)
    rows.sort(key=lambda r: r[2] in MT5_JAM_BENAR)            # menit yang sama: judul utama (NFP, CPI, ...) yang tersimpan
    _put_events(rows)
    return len(rows)


def ff_week():
    r = requests.get('https://nfs.faireconomy.media/ff_calendar_thisweek.json', headers=UA, timeout=30)
    r.raise_for_status()
    cal, rows = [], []
    for x in r.json():
        if x.get('country') != 'USD' or x.get('impact') not in ('High', 'Medium'):
            continue
        dt = datetime.fromisoformat(x['date'])
        t = calendar.timegm(dt.utctimetuple()) // 60
        cal.append(dict(t=t, title=x['title'], impact=x['impact'], forecast=x.get('forecast'), previous=x.get('previous'), actual=x.get('actual')))
        title = x['title']
        code = 'NFP' if 'Non-Farm Employment Change' in title else 'CPI' if title.startswith('CPI m/m') else \
            'FOMC' if 'Federal Funds Rate' in title else None
        if code and x.get('impact') == 'High':
            rows.append((t, code, title))
        if x.get('impact') == 'High' and (dt.hour, dt.minute) != (0, 0):   # jam 00:00 New York = sepanjang hari / tentatif
            rows.append((t, 'HI', title))
    _put_events(rows)
    db.kv_set('calendar', cal)
    db.kv_set('calendar_at', int(datetime.now().timestamp()))   # dipantau Mata Kedua A10
    return cal


def btc():
    r = requests.get('https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600', headers=UA, timeout=20)
    r.raise_for_status()
    c = r.json()  # [waktu, low, high, open, close, volume], terbaru di depan
    out = dict(price=c[0][4], ch1h=round((c[0][4] / c[1][4] - 1) * 100, 2), ch24h=round((c[0][4] / c[24][4] - 1) * 100, 2))
    db.kv_set('btc', out)
    return out


def refresh_all():
    for name, fn in (('gld', gld), ('treasury', treasury_2y), ('cot', cot), ('events', events_from_files), ('ff', ff_week), ('btc', btc)):
        try:
            fn()
        except Exception as e:   # data pendukung boleh gagal sebagian; sinyal tetap jalan dengan kelas lebih hati-hati
            log.warning('gagal ambil %s: %s', name, e)
