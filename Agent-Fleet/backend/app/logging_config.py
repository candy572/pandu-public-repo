"""Logging setup: one consistent, greppable line format for app and server logs."""

from __future__ import annotations

import logging
import logging.config

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configure root and uvicorn loggers to write to stdout (container friendly)."""
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"default": {"format": LOG_FORMAT}},
            "handlers": {
                "stdout": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "stream": "ext://sys.stdout",
                }
            },
            "root": {"handlers": ["stdout"], "level": level.upper()},
            "loggers": {
                "uvicorn": {"handlers": ["stdout"], "level": level.upper(), "propagate": False},
                "uvicorn.access": {"handlers": ["stdout"], "level": "WARNING", "propagate": False},
            },
        }
    )
