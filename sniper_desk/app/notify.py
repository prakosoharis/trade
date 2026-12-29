# Notifikasi Telegram. Tanpa token, pesan hanya dicatat ke log.
import logging

import requests

from . import config, db
from .engine.core import wib, wib_s
from .engine.rules import px
from .strategies import label

log = logging.getLogger('notify')


def quiet_now(t):
    q = db.setting('quiet_hours', config.QUIET_HOURS)
    if not q or '-' not in q:
        return False
    a, b = [int(x) for x in q.split('-')]
    h = wib(t).hour
    return a <= h < b if a < b else (h >= a or h < b)


def allowed(cls):
    mx = db.setting('notify_max_class', config.NOTIFY_MAX_CLASS)
    return config.CLASSES.index(cls) <= config.CLASSES.index(mx)


def send(text):
    if not (config.TG_TOKEN and config.TG_CHAT):
        log.info('[telegram belum diatur] %s', text.replace('\n', ' | '))
        return False
    # Coba dua kali: sambungan ke Telegram kadang putus sesaat.
    for _ in range(2):
        try:
            r = requests.post(f'https://api.telegram.org/bot{config.TG_TOKEN}/sendMessage',
                              json={'chat_id': config.TG_CHAT, 'text': text}, timeout=15)
            return r.status_code == 200
        except requests.RequestException as e:
            log.warning('telegram gagal: %s', type(e).__name__)
    return False


def _dolar_pips(d):
    d = abs(d)
    return f'${d:.2f}'.replace('.', ',') + f' ({round(d * 10):,} pips)'.replace(',', '.')


def ukuran(entry, sl, tp):
    """Jarak SL/TP dalam dolar dan pips emas (1 pip = $0,10) + RR."""
    d_sl = abs(entry - sl)
    if not tp or not d_sl:
        return f'Jarak SL {_dolar_pips(d_sl)} · tanpa TP'
    rr = f'{abs(tp - entry) / d_sl:.1f}'.replace('.', ',')
    return f'Jarak SL {_dolar_pips(d_sl)} · TP {_dolar_pips(tp - entry)} · RR 1:{rr}'


def card_text(s, prefix=''):
    tp = f'TP {px(s["tp"])}' if s['tp'] else 'tanpa TP'
    pct = f'{s["pct"]:g}'.replace('.', ',')
    lines = [f'{prefix}{label(s["kind"])} {"BELI" if s["side"] > 0 else "JUAL"} · risiko {pct}% modal',
             f'Entry {px(s["entry"])} ({wib_s(s["t_entry"])} WIB)',
             f'SL {px(s["sl"])} · {tp}',
             ukuran(s['entry'], s['sl'], s['tp']),
             f'Lot {s["lot"]:.2f} (saran untuk modal Anda; bot selalu 0,01)'.replace('.', ','),
             f'Keluar: {s["exit_rule"]}',
             f'Batas telat: {s["late"]}',
             f'Kenapa: {s["why"]}',
             f'Bukti: {s["proof"]}']
    return '\n'.join(lines)


def status_text(s, prefix=''):
    r20 = (s['r'] or 0) * 20
    return (f'{prefix}Update: {label(s["kind"])} {"BELI" if s["side"] > 0 else "JUAL"} {wib_s(s["t_entry"])} selesai ({s["status"]})\n'
            f'Keluar {px(s["exit_px"])} · hasil {f"{r20:+.1f}".replace(".", ",")} per $20 risiko')
