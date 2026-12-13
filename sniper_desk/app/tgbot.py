# Kendali dari Telegram: server menjemput pesan bot (getUpdates), hanya menuruti chat milik Haris (TELEGRAM_CHAT_ID).
# Melihat: /status /posisi /rapor /bantuan. Mengubah: /off (langsung), /on dan /tutupsemua (dua langkah, 2 menit).
import logging
import threading
import time

import requests

from . import config, db, guard, kompas, notify, orders
from .engine.rules import px
from .strategies import label

log = logging.getLogger('tgbot')
CONFIRM_SEC = 120
COMMANDS = [('kompas', 'Rambu arah trading manual saat ini (lampu × dorongan 4 jam)'),
            ('status', 'Kesehatan sistem, harga emas, order otomatis, posisi, saldo'),
            ('posisi', 'Posisi bot yang sedang terbuka'),
            ('rapor', 'Rapor mingguan sekarang'),
            ('off', 'Matikan order otomatis (langsung)'),
            ('on', 'Nyalakan order otomatis (dengan konfirmasi)'),
            ('tutupsemua', 'Tutup semua posisi bot (dengan konfirmasi)'),
            ('bantuan', 'Daftar perintah')]


def api(method, **params):
    r = requests.post(f'https://api.telegram.org/bot{config.TG_TOKEN}/{method}', json=params, timeout=40)
    r.raise_for_status()
    return r.json().get('result')


def set_auto(on, by):
    s = db.kv_get('settings', {}) or {}
    s['auto_trade'] = bool(on)
    db.kv_set('settings', s)
    db.kv_set('auto_changed', dict(on=bool(on), t=int(time.time()), by=by))


def log_cmd(cmd):
    xs = (db.kv_get('tg_log') or [])[-49:]
    xs.append(dict(t=int(time.time()), cmd=cmd))
    db.kv_set('tg_log', xs)


def gold_price():
    r = db.conn().execute("SELECT c FROM candles WHERE sym='XAU' AND tf='M1' ORDER BY t DESC LIMIT 1").fetchone()
    return r['c'] if r else None


# ---------- jawaban ----------
def status_text():
    st = guard.status(); ea = db.kv_get('ea') or {}; spec = ea.get('spec') or {}
    bad = [i for i in st['items'] if i['ok'] is False]
    lines = ['Status Sniper XAU Desk',
             'Kesehatan: ' + ('SEHAT, tidak ada pemeriksaan yang rusak' if not bad else
                              'RUSAK di ' + ', '.join(f'{i["key"]} ({i["name"]})' for i in bad))]
    lines += [f'{i["key"]} {"✓" if i["ok"] else "✗" if i["ok"] is False else "–"} {i["detail"]}' for i in st['items']]
    g = gold_price()
    lines.append(f'Emas {px(g) if g else "–"} · order otomatis {"ON" if orders.enabled() else "OFF"}')
    lines.append(f'Posisi bot terbuka {ea.get("positions", 0)} · saldo {guard.nf(ea.get("balance") or 0, 2)} '
                 f'{spec.get("currency", "")} · ekuitas {guard.nf(ea.get("equity") or 0, 2)}')
    return '\n'.join(lines)


def posisi_text():
    rows = db.conn().execute("SELECT * FROM orders WHERE state='buka' ORDER BY id").fetchall()
    if not rows:
        return 'Tidak ada posisi bot yang terbuka.'
    g = gold_price(); out = [f'{len(rows)} posisi bot terbuka (emas {px(g) if g else "–"}):']
    for o in rows:
        run = o['side'] * (g - o['open_px']) if g and o['open_px'] else None   # 0,01 lot cent: $1 gerak = 1 sen
        tutup = f'tutup otomatis {guard.tgl(o["close_at"])} {guard.wib(o["close_at"]):%H:%M} WIB' if o['close_at'] else 'tutup lewat aturan keluar'
        out.append(f'• {label(o["kind"])} {"BELI" if o["side"] > 0 else "JUAL"} di {px(o["open_px"] or 0)} · SL {px(o["sl"])} · '
                   f'{"TP " + px(o["tp"]) if o["tp"] else "tanpa TP"} · berjalan {guard.nf(run, 1, True) if run is not None else "–"} sen · {tutup}')
    return '\n'.join(out)


def help_text():
    return 'Perintah Sniper XAU Desk:\n' + '\n'.join(f'/{c} — {d}' for c, d in COMMANDS)


def handle(text, now=None):
    """Satu pesan dari chat Haris -> jawaban (teks)."""
    now = now or time.time()
    cmd = (text or '').strip().split()[0].lower().split('@')[0] if (text or '').strip() else ''
    pend = db.kv_get('tg_pending') or {}
    fresh = pend.get('t', 0) >= now - CONFIRM_SEC
    if cmd == '/kompas':
        return kompas.text(now, f'Kompas sekarang · {guard.wib(now):%H:%M} WIB')
    if cmd == '/status':
        return status_text()
    if cmd == '/posisi':
        return posisi_text()
    if cmd == '/rapor':
        return guard.weekly_text(now)
    if cmd == '/off':
        log_cmd('off')
        was = orders.enabled(); set_auto(False, 'Telegram')
        return ('Order otomatis DIMATIKAN.' if was else 'Order otomatis memang sudah OFF.') + \
            ' Sinyal baru tidak dibuka. Posisi yang sudah terbuka tetap dijaga SL/TP dan ditutup sesuai aturan. Ketik /on untuk menyalakan lagi.'
    if cmd == '/on':
        if orders.enabled():
            return 'Order otomatis sudah ON.'
        db.kv_set('tg_pending', dict(cmd='on', t=int(now)))
        return 'Nyalakan order otomatis? Setiap sinyal baru akan dibuka 0,01 lot di akun MT5. Balas /on_ya dalam 2 menit untuk menyalakan.'
    if cmd == '/on_ya':
        db.kv_set('tg_pending', {})
        if pend.get('cmd') != 'on' or not fresh:
            return 'Tidak ada permintaan menyalakan yang masih berlaku. Ketik /on dulu.'
        log_cmd('on'); set_auto(True, 'Telegram')
        return 'Order otomatis MENYALA. Sinyal berikutnya akan dibuka 0,01 lot.'
    if cmd == '/tutupsemua':
        n = db.conn().execute("SELECT COUNT(*) FROM orders WHERE state='buka'").fetchone()[0]
        if not n:
            return 'Tidak ada posisi bot yang terbuka.'
        db.kv_set('tg_pending', dict(cmd='tutupsemua', t=int(now)))
        return f'Tutup {n} posisi bot sekarang juga?\n{posisi_text()}\nBalas /tutupsemua_ya dalam 2 menit untuk menutup.'
    if cmd == '/tutupsemua_ya':
        db.kv_set('tg_pending', {})
        if pend.get('cmd') != 'tutupsemua' or not fresh:
            return 'Tidak ada permintaan menutup yang masih berlaku. Ketik /tutupsemua dulu.'
        c = db.conn()
        n = c.execute("UPDATE orders SET close_req=2, updated=? WHERE state='buka'", (int(now),)).rowcount
        c.commit(); log_cmd(f'tutupsemua {n}')
        return (f'{n} posisi bot diminta ditutup. EA menutupnya dalam beberapa detik; tiap posisi dikabari saat sudah tertutup. '
                'Order otomatis tetap ' + ('ON' if orders.enabled() else 'OFF') + '.')
    return help_text()


# ---------- penjemput ----------
class Bot(threading.Thread):
    daemon = True

    def __init__(self):
        super().__init__(name='tgbot')

    def run(self):
        for _ in range(5):                       # sambungan ke Telegram kadang putus sesaat saat server baru menyala
            try:
                api('setMyCommands', commands=[dict(command=c, description=d) for c, d in COMMANDS])
                break
            except Exception as e:
                log.warning('menu perintah gagal dipasang: %s', type(e).__name__); time.sleep(20)
        off = db.kv_get('tg_offset')
        while off is None:                       # pertama kali: lewati pesan lama supaya perintah basi tidak dijalankan
            try:
                last = api('getUpdates', offset=-1, timeout=0)
                off = (last[-1]['update_id'] + 1) if last else 0
                db.kv_set('tg_offset', off)
            except Exception:
                time.sleep(30)
        while True:
            try:
                ups = api('getUpdates', offset=off, timeout=25, allowed_updates=['message'])
                for u in ups or []:
                    off = u['update_id'] + 1; db.kv_set('tg_offset', off)
                    msg = u.get('message') or {}
                    if str((msg.get('chat') or {}).get('id')) != str(config.TG_CHAT):
                        continue                    # K8: selain chat Haris diabaikan diam-diam
                    try:
                        reply = handle(msg.get('text', ''))
                    except Exception:
                        log.exception('perintah gagal'); reply = 'Perintah gagal dijalankan di server, coba lagi sebentar.'
                    notify.send(reply)
            except Exception as e:
                log.warning('jemput pesan gagal: %s', type(e).__name__); time.sleep(10)


def start():
    if config.TG_TOKEN and config.TG_CHAT:
        Bot().start()
