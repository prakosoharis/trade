# Putar ulang data M1 broker (ekspor MT5 GOLDi) untuk mencoba aplikasi tanpa harga live.
import calendar
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import config, db

log = logging.getLogger('replay')
SRV = ZoneInfo('Europe/Berlin')   # jam server broker di file ekspor (sama dengan mesin_uji/scripts/tk_common.py)


_soff = {}


def server_to_utc(m):
    """Menit jam server broker (dihitung seolah UTC) -> menit UTC sebenarnya."""
    h = m // 60
    off = _soff.get(h)
    if off is None:
        dt = datetime.utcfromtimestamp(h * 3600)
        off = int(datetime(dt.year, dt.month, dt.day, dt.hour, tzinfo=SRV).utcoffset().total_seconds() // 60)
        _soff[h] = off
    return m - off


def parse_csv(path):
    """Baris file ekspor MT5 -> (t menit UTC, o, h, l, c, tick volume, biaya)."""
    offc = {}
    with open(path) as f:
        next(f)
        for line in f:
            p = line.rstrip('\n').split('\t')
            y, mo, d = int(p[0][:4]), int(p[0][5:7]), int(p[0][8:10]); hh, mi = int(p[1][:2]), int(p[1][3:5])
            key = (y, mo, d, hh)
            off = offc.get(key)
            if off is None:
                off = int(datetime(y, mo, d, hh, 0, tzinfo=SRV).utcoffset().total_seconds() // 60); offc[key] = off
            t = calendar.timegm((y, mo, d, hh, mi, 0)) // 60 - off
            yield (t, float(p[2]), float(p[3]), float(p[4]), float(p[5]), int(p[6]), int(p[8]) / 100.0)


def import_history(path=None):
    """Tambah riwayat dari file ekspor broker ke database live tanpa menimpa candle yang sudah ada (data MT5 menang)."""
    path = path or config.REPLAY_CSV
    c = db.conn(); n = 0; rows = []
    for r in parse_csv(path):
        rows.append(('XAU', 'M1') + r)
        if len(rows) >= 50000:
            c.executemany('INSERT OR IGNORE INTO candles VALUES (?,?,?,?,?,?,?,?,?)', rows); c.commit(); n += len(rows); rows = []
    if rows:
        c.executemany('INSERT OR IGNORE INTO candles VALUES (?,?,?,?,?,?,?,?,?)', rows); c.commit(); n += len(rows)
    return n


def load_csv(path=None):
    path = path or config.REPLAY_CSV
    if db.last_t('XAU', 'M1') is not None:
        return 0
    if not os.path.exists(path):
        log.warning('file replay tidak ditemukan: %s', path)
        return 0
    rows = []
    for r in parse_csv(path):
        rows.append(r)
        if len(rows) >= 50000:
            db.put_candles('XAU', 'M1', rows); rows = []
    if rows:
        db.put_candles('XAU', 'M1', rows)
    n = db.conn().execute("SELECT COUNT(*) n FROM candles WHERE sym='XAU'").fetchone()['n']
    log.info('replay: %d candle M1 dimuat', n)
    return n


def start_minute():
    d = datetime.strptime(config.REPLAY_START, '%Y-%m-%d')
    return calendar.timegm(d.timetuple()) // 60
