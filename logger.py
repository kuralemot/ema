"""
EMA conversation logger.
Writes to terminal (stdout) and to ema.log in the project directory.
"""

import logging
import sys
from pathlib import Path

LOG_PATH = Path(__file__).parent / "ema.log"

_fmt = logging.Formatter(
    fmt="%(asctime)s  [%(levelname)-5s]  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

def _setup() -> logging.Logger:
    logger = logging.getLogger("EMA")
    logger.setLevel(logging.DEBUG)

    if logger.handlers:          # avoid duplicate handlers on reload
        return logger

    # ── terminal handler ──────────────────────────────────────────────
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(_fmt)
    logger.addHandler(ch)

    # ── file handler ──────────────────────────────────────────────────
    try:
        fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(_fmt)
        logger.addHandler(fh)
    except Exception as e:
        logger.warning(f"Could not open log file: {e}")

    return logger


log = _setup()


# ── convenience wrappers ──────────────────────────────────────────────────────

def user_said(text: str):
    log.info(f"USER  ▶  {text}")

def ema_said(text: str):
    log.info(f"EMA   ◀  {text}")

def system(msg: str):
    log.debug(f"SYS      {msg}")

def error(msg: str, exc: Exception | None = None):
    if exc:
        log.error(f"{msg}: {exc}", exc_info=exc)
    else:
        log.error(msg)
