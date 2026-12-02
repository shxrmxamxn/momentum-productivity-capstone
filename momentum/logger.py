"""Logging configuration.

Errors are logged to a rotating file so the application keeps an audit trail
without cluttering the console output.
"""

import logging
from logging.handlers import RotatingFileHandler

from .config import LOG_DIR

_LOGGER_NAME = "momentum"
_LOG_FILE = LOG_DIR / "momentum.log"


def get_logger(name: str = _LOGGER_NAME) -> logging.Logger:
    """Return the shared application logger, configuring it on first use."""

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler = RotatingFileHandler(
        _LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


logger = get_logger()
