# MT5 di Linux lewat Wine, terpisah dari aplikasi lain. Semua dari sumber resmi:
# Ubuntu (Wine 9, Xvfb, x11vnc, noVNC) dan MetaQuotes (installer MT5, diunduh saat pertama jalan).
# Wine 11 dari WineHQ ditolak installer MT5 ("A debugger has been found"), jadi dipakai Wine 9 bawaan Ubuntu.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive WINEPREFIX=/wine WINEARCH=win64 DISPLAY=:1 WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
RUN dpkg --add-architecture i386 \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates wget xvfb x11vnc fluxbox novnc websockify xauth procps \
    wine wine64 wine32:i386 \
 && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /entrypoint.sh
COPY SniperFeed.mq5 /opt/SniperFeed.mq5
RUN chmod +x /entrypoint.sh
CMD ["/entrypoint.sh"]
