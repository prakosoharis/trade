# Titik masuk: pekerja latar (harga, sinyal, Telegram) + dashboard web dalam satu proses.
import logging
import os

import uvicorn

from . import backtest, config, tgbot
from .worker import Worker

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')


def main():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    backtest.migrate()
    Worker().start()
    tgbot.start()
    uvicorn.run('app.web:app', host='0.0.0.0', port=config.PORT, log_level='warning')


if __name__ == '__main__':
    main()
