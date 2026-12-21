# Pengaturan aplikasi dari variabel lingkungan (.env). Kunci rahasia hanya dibaca dari sini, tidak pernah ditulis ke log.
import os


def env(key, default=None):
    v = os.environ.get(key)
    return v if v not in (None, '') else default


MODE = env('MODE', 'replay')                      # replay = putar ulang data CSV broker; oanda = harga live API OANDA
DATA_DIR = env('DATA_DIR', '/data')
DB_PATH = os.path.join(DATA_DIR, 'sniper.db')

OANDA_TOKEN = env('OANDA_TOKEN')
OANDA_ENV = env('OANDA_ENV', 'practice')
OANDA_URL = 'https://api-fxpractice.oanda.com' if OANDA_ENV == 'practice' else 'https://api-fxtrade.oanda.com'

TG_TOKEN = env('TELEGRAM_BOT_TOKEN')
TG_CHAT = env('TELEGRAM_CHAT_ID')

MODAL = float(env('MODAL', '2000'))
NOTIFY_MAX_CLASS = env('NOTIFY_MAX_CLASS', 'VERY HIGH')
QUIET_HOURS = env('QUIET_HOURS', '')              # contoh "00-05" (WIB)

REPLAY_CSV = env('REPLAY_CSV', '/import/GOLDi_M1_202401020000_202611190908.csv')
REPLAY_START = env('REPLAY_START', '2026-11-02')
REPLAY_SPEED = int(env('REPLAY_SPEED', '60'))     # menit pasar per detik nyata
EVENT_FILES = [p for p in env('EVENT_FILES', '/import/konsensus_ff_US.csv,/import/kalender_US.csv').split(',') if p]

FEED_TOKEN = env('FEED_TOKEN')                     # kunci rahasia EA SniperFeedWeb & SniperOrder di VPS Windows
ORDER_LOT = 0.01                                   # lot tetap tiap order otomatis
DASH_USER = env('DASH_USER', 'haris')
DASH_PASSWORD = env('DASH_PASSWORD')
PORT = int(env('PORT', '8080'))

CLASSES = ['LOW', 'MEDIUM', 'HIGH', 'VERY HIGH']
RISK_PCT = {'LOW': 1.0, 'MEDIUM': 0.75, 'HIGH': 0.5, 'VERY HIGH': 0.25}

# Alamat situs & masa berlaku domain (dipantau Mata Kedua A9). Perpanjang domain -> ubah DOMAIN_EXPIRES di .env (format YYYY-MM-DD).
SITE_URL = env('SITE_URL', 'https://trade.deluwang.my.id')
DOMAIN_EXPIRES = env('DOMAIN_EXPIRES', '2027-12-20')   # deluwang.my.id (registrar Exabytes), whois 21 Des 2026
