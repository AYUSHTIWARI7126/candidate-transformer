"""
Shared logger configuration.

Every module imports `get_logger(__name__)` instead of configuring its
own logging, so log format and level stay consistent across the whole
pipeline and can be controlled from one place (main.py).
"""
import logging
import sys


def get_logger(name: str) -> logging.Logger:
    """
    Return a module-scoped logger with a consistent, readable format.

    Args:
        name: Typically `__name__` of the calling module.

    Returns:
        A configured logging.Logger. Safe to call multiple times for
        the same name — handlers are only attached once.
    """
    logger = logging.getLogger(name)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        formatter = logging.Formatter(
            fmt="%(asctime)s  %(levelname)-7s  %(name)s  -  %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    return logger
