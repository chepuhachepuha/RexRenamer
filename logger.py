import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from PySide6.QtCore import QObject, Signal
from logic import DICT_PATH


LOG_FILE = (
    DICT_PATH.with_name("rexrenamer.log")
    if sys.platform == "win32"
    else Path(__file__).parent / "rexrenamer.log"
)


class LogSignal(QObject):
    """Мост между logging и Qt UI"""
    new_log = Signal(str)


# Глобальный экземпляр сигнала
log_signal = LogSignal()


class QtLogHandler(logging.Handler):
    """Кастомный хендлер, отправляющий логи в Qt сигнал"""
    def emit(self, record):
        try:
            msg = self.format(record)
            log_signal.new_log.emit(msg)
        except Exception:
            self.handleError(record)


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("RexRenamer")
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Файловый хендлер с ротацией (макс 500KB, 3 бэкапа)
    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=512_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # Qt хендлер для UI
    qt_handler = QtLogHandler()
    qt_handler.setLevel(logging.INFO)
    qt_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(qt_handler)

    return logger


# Удобные шорткаты
log = setup_logger()
