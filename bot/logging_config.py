"""Centralized logging configuration for the trading bot.

This module configures the root logger so that every module in the project
writes to the expected log files with a consistent format.  Three loggers
are provided:

* ``trading_bot``  – general application logs (always on).
* ``market_order`` – logs specific to market-order operations.
* ``limit_order``  – logs specific to limit-order operations.

All log files are stored in the ``logs/`` directory relative to the
project root.
"""


import logging
from pathlib import Path
from typing import Final

# ---------------------------------------------------------------------------
# Log-directory resolution
# ---------------------------------------------------------------------------
# The logs directory lives two levels up from this file:
#   trading_bot/bot/logging_config.py  →  trading_bot/logs/
_LOG_DIR: Final[Path] = Path(__file__).resolve().parent.parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Log format
# ---------------------------------------------------------------------------
_LOG_FORMAT: Final[str] = (
    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
)
_DATE_FORMAT: Final[str] = "%Y-%m-%d %H:%M:%S"


def _create_file_handler(
    logger: logging.Logger,
    filename: str,
    level: int = logging.DEBUG,
) -> logging.FileHandler:
    """Create a :class:`~logging.FileHandler` and attach it to *logger*.

    Args:
        logger: The logger to attach the handler to.
        filename: Name of the log file inside the ``logs/`` directory.
        level: Minimum log level to capture (default ``DEBUG``).

    Returns:
        The newly created :class:`~logging.FileHandler`.
    """
    log_path = _LOG_DIR / filename
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
    logger.addHandler(handler)
    return handler


def setup_logging() -> None:
    """Configure all loggers used by the trading bot.

    This function is idempotent: calling it multiple times will not
    duplicate handlers on the existing loggers.
    """
    # ---- Main application logger -------------------------------------------
    main_logger = logging.getLogger("trading_bot")
    main_logger.setLevel(logging.DEBUG)
    if not main_logger.handlers:
        _create_file_handler(main_logger, "trading_bot.log", logging.DEBUG)

    # ---- Market-order logger -----------------------------------------------
    market_logger = logging.getLogger("market_order")
    market_logger.setLevel(logging.DEBUG)
    market_logger.propagate = False
    if not market_logger.handlers:
        _create_file_handler(market_logger, "market_order.log", logging.DEBUG)

    # ---- Limit-order logger ------------------------------------------------
    limit_logger = logging.getLogger("limit_order")
    limit_logger.setLevel(logging.DEBUG)
    limit_logger.propagate = False
    if not limit_logger.handlers:
        _create_file_handler(limit_logger, "limit_order.log", logging.DEBUG)

    # ---- Binance library logger -------------------------------------------
    binance_logger = logging.getLogger("binance")
    binance_logger.setLevel(logging.DEBUG)
    if not binance_logger.handlers:
        _create_file_handler(binance_logger, "trading_bot.log", logging.DEBUG)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the ``trading_bot`` namespace.

    Args:
        name: Typically the module name (e.g. ``"trading_bot.orders"``).

    Returns:
        A configured :class:`~logging.Logger` instance.
    """
    if name in {"market_order", "limit_order"}:
        return logging.getLogger(name)
    return logging.getLogger(f"trading_bot.{name}")
