from __future__ import annotations

import logging
import os
from typing import Optional


def setup_logging(log_file: Optional[str] = None):
    logger = logging.getLogger("fae")
    logger.setLevel(logging.INFO)

    # Clear existing handlers to avoid duplicate logs
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    logger.addHandler(stream)

    if log_file:
        try:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            fh = logging.FileHandler(log_file, encoding="utf-8")
            fh.setFormatter(formatter)
            logger.addHandler(fh)
        except Exception:
            # ignore file handler setup failure
            pass

    return logger

