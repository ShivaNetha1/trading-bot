"""Custom exceptions for the trading bot.

This module defines domain-specific exception classes used throughout the
application.  Catching these exceptions lets callers distinguish between
configuration problems, validation failures, and errors originating from
the Binance API.
"""


class TradingBotError(Exception):
    """Base exception for all custom trading-bot errors.

    Every other custom exception inherits from this class so that callers
    can catch ``TradingBotError`` to handle any bot-specific error in one
    place.
    """

    def __init__(self, message: str = "An error occurred in the trading bot") -> None:
        self.message = message
        super().__init__(self.message)


class ConfigurationError(TradingBotError):
    """Raised when the application is missing required configuration.

    Typically this means an environment variable (e.g. ``BINANCE_API_KEY``)
    is not set or is empty.
    """

    def __init__(self, variable_name: str) -> None:
        self.variable_name = variable_name
        super().__init__(
            f"Configuration error: environment variable '{variable_name}' is not set or is empty."
        )


class ValidationError(TradingBotError):
    """Raised when a user-supplied argument fails validation.

    The ``field`` attribute stores the name of the invalid argument so the
    CLI layer can produce a user-friendly message.
    """

    def __init__(self, field: str, reason: str) -> None:
        self.field = field
        self.reason = reason
        super().__init__(f"Validation error for '{field}': {reason}")


class OrderPlacementError(TradingBotError):
    """Raised when the Binance API rejects an order request.

    The ``status_code`` and ``api_response`` attributes preserve the raw
    details for logging and debugging.
    """

    def __init__(
        self,
        message: str = "Failed to place order on Binance",
        status_code: int | None = None,
        api_response: dict | None = None,
    ) -> None:
        self.status_code = status_code
        self.api_response = api_response
        super().__init__(message)


class NetworkError(TradingBotError):
    """Raised when a network-level failure prevents communication with Binance."""

    def __init__(self, message: str = "Network error while contacting Binance") -> None:
        super().__init__(message)


class AuthenticationError(TradingBotError):
    """Raised when Binance rejects the provided API credentials."""

    def __init__(self, message: str = "Authentication failed with Binance") -> None:
        super().__init__(message)
