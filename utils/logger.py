"""
Central logging module for the email automation system.
Outputs logs to both console and a rotating file with timestamps and log levels.
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


# ─── Constants ───────────────────────────────────────────────────────────────
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "email_automation.log"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_BYTES = 5 * 1024 * 1024   # 5 MB per log file
BACKUP_COUNT = 3               # Keep last 3 rotated files


def get_logger(name: str, level: int = logging.DEBUG) -> logging.Logger:
    """
    Return a named logger configured with a console handler and a rotating
    file handler.

    Args:
        name:  The logger name (typically __name__ of the calling module).
        level: The minimum log level to capture (default: DEBUG).

    Returns:
        A fully configured :class:`logging.Logger` instance.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if the logger is requested more than once.
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # ── Console handler ──────────────────────────────────────────────────────
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # ── Rotating file handler ────────────────────────────────────────────────
    file_handler = RotatingFileHandler(
        filename=LOG_FILE,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    logger.propagate = False  # Prevent bubbling to root logger

    return logger
