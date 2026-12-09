# Sniper XAU Desk (tahap 1, lokal)

Aplikasi sinyal emas sesuai PRD: mesin sinyal yang sama dengan backtest, kartu sinyal ke Telegram, dashboard 7 menu, jurnal, dan backtest.
Berjalan di Docker, jadi cara menjalankannya di laptop sama dengan di server Linux nanti.

## Menjalankan

```
cd /Users/haris/Documents/trade/sniper_desk
docker compose up -d --build
```

Buka http://localhost:8080. Untuk berhenti: `docker compose down`. Database tersimpan di folder `data/`.

## Dua mode

| Mode | Isi `.env` | Harga dari | Cocok untuk |
|---|---|---|---|
| `replay` (bawaan) | `MODE=replay` | File ekspor M1 broker di folder induk, diputar ulang mulai `REPLAY_START` | Mencoba aplikasi tanpa akun apa pun |
| `oanda` | `MODE=oanda` + `OANDA_TOKEN` | API OANDA akun demo, live | Pemakaian sungguhan |

Mode replay memajukan jam pasar `REPLAY_SPEED` menit tiap putaran (bawaan 60). Untuk mengulang dari awal: hentikan container, hapus `data/sniper.db`, lalu jalankan lagi.
Saat pindah ke mode `oanda`, hapus juga `data/sniper.db` supaya candle replay tidak tercampur dengan candle live.

## Mengisi kunci (Anda sendiri, di file `.env`)

- `OANDA_TOKEN`: token API dari halaman akun demo OANDA.
- `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID`: bot dari @BotFather dan chat id Anda. Tanpa ini, pesan hanya muncul di log (`docker compose logs -f`).
- `DASH_PASSWORD`: wajib diisi sebelum dipasang di server.

File `.env` tidak ikut ke Docker image dan sudah diabaikan oleh git.

## Isi tahap 1

- Mesin sinyal: pola ganda, P1, B1, T1, dan SMT (SMT butuh perak H1, hanya terisi di mode `oanda`). Kelas LOW–VERY HIGH dari bukti backtest + lampu keyakinan, lot dari modal.
- Data pendukung: arus ETF GLD (SPDR), bunga 2 tahun (Treasury AS), COT (CFTC), jadwal rilis (ForexFactory + file kalender), bitcoin (Coinbase); di mode `oanda` juga perak, dolar (dihitung dari 6 pasangan), obligasi, S&P, minyak.
- Kartu dan status: kartu baru, perubahan status (SL, TP, waktu habis), tombol "Saya masuk".
- Backtest: menu Backtest memakai mesin yang sama. Uji 10 Jul 2024 – 18 Nov 2026 menghasilkan pola ganda 392, P1 200, B1 600, T1 6 trade (+$511 per $20), sama dengan mesin_uji.

Belum ada: tiket scalping (menunggu uji), order otomatis (tahap 4), cadangan harian otomatis.

## Struktur

```
app/engine/core.py    candle, ukuran gerak, fraktal, arah besar, saklar Fed, arus ETF, simulasi tiket
app/engine/rules.py   5 aturan sinyal, kelas risiko, isi kartu, lot
app/sources/          OANDA, putar ulang CSV, data publik
app/worker.py         putaran latar: harga -> aturan -> kartu -> status -> Telegram
app/backtest.py       backtest dengan mesin yang sama
app/web.py            API dashboard;  app/static/index.html  tampilan 7 menu
```

## Server (deploy)

Alur setiap perubahan: ubah di repo → commit → push ke GitHub → `git pull` di server → bangun ulang container.

```
ssh root@13.140.147.40
cd /var/www/sniper-xau && git pull
cd sniper_desk && docker compose up -d --build desk
```

- Folder: `/var/www/sniper-xau`, container `sniper-xau-desk` di `127.0.0.1:8188`, `.env` hanya ada di server (kunci rahasia).
- Nginx: salinan konfigurasi ada di `deploy/nginx-trade-deluwang.conf`; di server dipasang di `/etc/nginx/sites-available/trade-deluwang.conf`
  (ubah di repo dulu, salin ke server, `nginx -t`, lalu `systemctl reload nginx`). Layanan lain di server tidak boleh disentuh.
- Harga live: EA `mt5/SniperFeedWeb.mq5` di VPS Windows (pasang dengan `mt5/pasang-ea.ps1`) mengirim ke `/api/feed` dengan `FEED_TOKEN`.
