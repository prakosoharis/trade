# Database SQLite: candle, sinyal, data pendukung, pengaturan. Satu koneksi per thread.
import json
import sqlite3
import threading
import time

from . import config

_local = threading.local()

SCHEMA = """
CREATE TABLE IF NOT EXISTS candles (sym TEXT, tf TEXT, t INTEGER, o REAL, h REAL, l REAL, c REAL, v INTEGER, k REAL,
  PRIMARY KEY (sym, tf, t));
CREATE TABLE IF NOT EXISTS signals (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, kind TEXT, side INTEGER, cls TEXT,
  t_signal INTEGER, t_entry INTEGER, entry REAL, sl REAL, tp REAL, sl_dist REAL, t_end INTEGER, lot REAL, pct REAL,
  why TEXT, proof TEXT, late TEXT, exit_rule TEXT, lamp TEXT, status TEXT, exit_t INTEGER, exit_px REAL, r REAL,
  float_r REAL, source TEXT, notified INTEGER DEFAULT 0, taken INTEGER DEFAULT 0, taken_px REAL, created INTEGER);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT, updated INTEGER);
CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY AUTOINCREMENT, minggu TEXT UNIQUE, judul TEXT, created INTEGER, dari INTEGER, sampai INTEGER,
  ringkasan TEXT, temuan TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS improve (id INTEGER PRIMARY KEY AUTOINCREMENT, tanggal TEXT, judul TEXT, kategori TEXT, alasan TEXT, uji TEXT, status TEXT,
  komit TEXT, hasil TEXT, review_id INTEGER, created INTEGER, updated INTEGER);
CREATE TABLE IF NOT EXISTS gld (date TEXT PRIMARY KEY, close REAL, tonnes REAL);
CREATE TABLE IF NOT EXISTS y2 (date TEXT PRIMARY KEY, val REAL);
CREATE TABLE IF NOT EXISTS events (t INTEGER, code TEXT, title TEXT, PRIMARY KEY (t, code));
CREATE TABLE IF NOT EXISTS backtests (id INTEGER PRIMARY KEY AUTOINCREMENT, created INTEGER, params TEXT, summary TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS backtest_trades (bt_id INTEGER, kind TEXT, side INTEGER, cls TEXT, t_entry INTEGER, entry REAL,
  exit_t INTEGER, exit_px REAL, status TEXT, r20 REAL, yr TEXT);
CREATE INDEX IF NOT EXISTS bt_trades_t ON backtest_trades (bt_id, t_entry);
CREATE INDEX IF NOT EXISTS bt_trades_kc ON backtest_trades (bt_id, kind, cls);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, sig_id INTEGER, sig_key TEXT UNIQUE, kind TEXT, side INTEGER,
  cls TEXT, lot REAL, sl REAL, tp REAL, max_px REAL, valid_until INTEGER, close_at INTEGER, state TEXT, close_req INTEGER DEFAULT 0,
  ticket INTEGER, open_px REAL, open_t INTEGER, close_px REAL, close_t INTEGER, profit REAL, profit_sen REAL, reason TEXT, msg TEXT,
  created INTEGER, updated INTEGER);
"""


MIGRATE = ["ALTER TABLE orders ADD COLUMN ctx TEXT",   # foto konteks tiap order (JSON)
           "ALTER TABLE signals ADD COLUMN inst TEXT DEFAULT 'XAU'", "ALTER TABLE orders ADD COLUMN inst TEXT DEFAULT 'XAU'",
           "ALTER TABLE backtest_trades ADD COLUMN sen REAL",   # hasil trade backtest dalam sen per 0,01 lot
           "ALTER TABLE backtest_trades ADD COLUMN sl REAL", "ALTER TABLE backtest_trades ADD COLUMN tp REAL"]   # harga SL & TP tiap trade (29 Des 2026)


def conn():
    c = getattr(_local, 'c', None)
    if c is None:
        c = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript(SCHEMA)
        for sql in MIGRATE:
            try:
                c.execute(sql)
            except sqlite3.OperationalError:          # kolom sudah ada
                pass
        _local.c = c
    return c


def kv_get(key, default=None):
    r = conn().execute('SELECT value FROM kv WHERE key=?', (key,)).fetchone()
    return json.loads(r['value']) if r else default


def kv_set(key, value):
    conn().execute('INSERT OR REPLACE INTO kv VALUES (?,?,?)', (key, json.dumps(value), int(time.time())))
    conn().commit()


def setting(key, default):
    s = kv_get('settings', {}) or {}
    return s.get(key, default)


def candles(sym, tf, t_from=None, t_to=None):
    q, a = 'SELECT t,o,h,l,c,v,k FROM candles WHERE sym=? AND tf=?', [sym, tf]
    if t_from is not None:
        q += ' AND t>=?'; a.append(t_from)
    if t_to is not None:
        q += ' AND t<=?'; a.append(t_to)
    return conn().execute(q + ' ORDER BY t', a).fetchall()


def put_candles(sym, tf, rows):
    conn().executemany('INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?,?)', [(sym, tf) + tuple(r) for r in rows])
    conn().commit()


def last_t(sym, tf):
    r = conn().execute('SELECT MAX(t) m FROM candles WHERE sym=? AND tf=?', (sym, tf)).fetchone()
    return r['m']
