# MT5 di Linux lewat Wine, terpisah dari aplikasi lain. Semua dari sumber resmi:
# Ubuntu (Xvfb, x11vnc, noVNC), WineHQ (Wine), MetaQuotes (installer MT5, diunduh saat pertama jalan).
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive WINEPREFIX=/wine WINEARCH=win64 DISPLAY=:1 WINEDEBUG=-all
RUN dpkg --add-architecture i386 \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates wget gnupg xvfb x11vnc fluxbox novnc websockify xauth procps \
 && mkdir -pm755 /etc/apt/keyrings \
 && wget -qO /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key \
 && wget -qNP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/ubuntu/dists/noble/winehq-noble.sources \
 && apt-get update \
 && apt-get install -y --install-recommends winehq-stable \
 && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /entrypoint.sh
COPY SniperFeed.mq5 /opt/SniperFeed.mq5
RUN chmod +x /entrypoint.sh
CMD ["/entrypoint.sh"]
