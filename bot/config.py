"""Configuration handling for the trading bot.

This module loads environment variables from a .env file (or the system
environment) and validates that all required values are present.  It also
provides a single ``Config`` class that the rest of the application can
use to access configuration values in a type-safe way.
"""


import os
from pathlib import Path
from typing import Final

from dotenv import load_dotenv

from .exceptions import ConfigurationError

PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """Centralized configuration container.

    The bot reads its configuration from the following sources:

    1. A ``.env`` file in the project root.
    2. Explicit environment variables (e.g. ``BINANCE_API_KEY``).

    All configuration values are final and read-only.
    """

    # Binance API credentials
    BINANCE_API_KEY: Final[str] = os.getenv("BINANCE_API_KEY")  # type: ignore
    BINANCE_API_SECRET: Final[str] = os.getenv("BINANCE_API_SECRET")  # type: ignore

    # Binance API base URL for testnet
    BINANCE_BASE_URL: Final[str] = "https://testnet.binancefuture.com"

    @classmethod
    def validate(cls) -> None:
        """Validate that required configuration values are present.

        Raises:
            ConfigurationError: If any required value is missing or empty.
        """
        if not cls.BINANCE_API_KEY:
            raise ConfigurationError("BINANCE_API_KEY")
        if not cls.BINANCE_API_SECRET:
            raise ConfigurationError("BINANCE_API_SECRET")
