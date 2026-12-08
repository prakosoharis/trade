#!/bin/bash
# Layar virtual + layar jarak jauh (noVNC, hanya localhost) + MT5. Login akun broker dilakukan Haris sendiri lewat layar jarak jauh.
rm -f /tmp/.X1-lock /tmp/.X11-unix/X1
Xvfb :1 -screen 0 1366x768x24 >/dev/null 2>&1 &
sleep 2
fluxbox >/dev/null 2>&1 &
x11vnc -display :1 -forever -shared -nopw -localhost -rfbport 5900 -quiet >/dev/null 2>&1 &
websockify --web /usr/share/novnc 6080 localhost:5900 >/dev/null 2>&1 &

MT5="$WINEPREFIX/drive_c/Program Files/MetaTrader 5"
if [ ! -f "$MT5/terminal64.exe" ]; then
  echo "memasang MT5 (sekali saja)..."
  wineboot -i >/dev/null 2>&1
  wget -qO /tmp/mt5setup.exe https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe
  wine /tmp/mt5setup.exe /auto >/dev/null 2>&1 &
  for i in $(seq 1 180); do [ -f "$MT5/terminal64.exe" ] && break; sleep 5; done
  sleep 30
  pkill -f terminal64.exe || true
fi

mkdir -p "$MT5/MQL5/Experts" "$MT5/MQL5/Files/feed"
cp /opt/SniperFeed.mq5 "$MT5/MQL5/Experts/SniperFeed.mq5"
(cd "$MT5" && wine metaeditor64.exe /compile:"MQL5\\Experts\\SniperFeed.mq5" /log >/dev/null 2>&1)
ls -la "$MT5/MQL5/Experts/" | grep -i sniperfeed

while true; do
  echo "menjalankan MT5..."
  wine "$MT5/terminal64.exe" >/dev/null 2>&1
  sleep 10
done
