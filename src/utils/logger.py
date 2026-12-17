"""
logger.py

Gives every script the same kind of log line, so when the pipeline runs you
can read the output top to bottom and see exactly what happened, in order.

Example of what a line looks like:
    2026-12-16 21:40:02 | extract_worldbank | Fetched 120 rows for NY.GDP.MKTP.KD.ZG

Usage in any script:
    from src.utils.logger import get_logger
    log = get_logger(__name__)
    log.info("Something happened")
"""

import logging
import sys


def get_logger(name: str) -> logging.Logger:
    """Hand back a logger with our standard format. Safe to call many times."""

    # Step 1: Grab (or create) the logger for this script. We only keep the
    #         last part of the name, so "src.extract.extract_worldbank" shows
    #         up as just "extract_worldbank" in the output.
    #         When a script is run directly (python -m ...), Python calls it
    #         "__main__", so we look up its real module name instead.
    if name == "__main__":
        main_spec = getattr(sys.modules["__main__"], "__spec__", None)
        name = main_spec.name if main_spec else sys.argv[0].rsplit("/", 1)[-1].removesuffix(".py")
    short_name = name.split(".")[-1]
    logger = logging.getLogger(short_name)

    # Step 2: If it already has a handler, hand it straight back. Otherwise
    #         every call would add another handler and we'd see each line twice.
    if logger.handlers:
        return logger

    # Step 3: Print to the terminal as "time | script name | message".
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(name)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    # Don't also pass messages up to Python's root logger, or pytest and other
    # tools would print them a second time.
    logger.propagate = False

    return logger
