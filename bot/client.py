"""Binance Futures client wrapper.

This module encapsulates all direct interactions with the `python-binance`
library so the rest of the application never depends on that concrete
implementation.  It also provides a thin translation layer that converts
low-level library exceptions into the project's own exception hierarchy.

The public interface consists of:

* :func:`initialize_binance_client` – one-time setup using credentials from
  :class:`~bot.config.Config`.
* :func:`place_market_order` / :func:`place_limit_order` – high-level order
  helpers that hide the underlying API call shape.

All functions are deliberately small and focused; they contain **no** business
logic beyond calling the Binance endpoint and returning the raw JSON
response (or raising an appropriate domain exception).
"""

import logging
import threading
from typing import Any, Dict, Optional

from .config import Config
from .exceptions import (
    AuthenticationError,
    ConfigurationError,
    NetworkError,
    OrderPlacementError,
)
from .logging_config import get_logger

# Import the actual python-binance client.  The import is performed inside the
# function that needs it so that the rest of the codebase doesn't have a hard
# dependency on the third-party package at module load time.
logger = get_logger("client")

# ---------------------------------------------------------------------------
# Global (singleton) client state
# ---------------------------------------------------------------------------
_client: Optional[Any] = None
_client_lock = threading.Lock()


def _import_binance() -> Any:
    """Lazy import of ``binance.client.Client``.

    Doing it lazily means unit tests can mock this function without having
    to install the third-party library in the test environment.
    """
    try:
        from binance.client import Client
        return Client
    except ImportError as exc:
        raise RuntimeError(
            "The 'python-binance' package is required. "
            "Install it via 'pip install python-binance'."
        ) from exc


def initialize_binance_client(config: Config) -> Any:
    """Create (or return the cached) Binance Futures client.

    The client is constructed with the API key, secret, and the testnet
    base URL.  The function is thread-safe and idempotent: subsequent calls
    with the *same* ``config`` instance return the same cached client.

    Args:
        config: Application configuration containing credentials and base URL.

    Returns:
        An initialized :class:`binance.client.Client` instance.

    Raises:
        ConfigurationError: If credentials are missing from ``config``.
        AuthenticationError: If the credentials are rejected by Binance.
    """
    global _client

    if _client is not None:
        logger.debug("Returning cached Binance client.")
        return _client

    with _client_lock:
        # Double-checked locking pattern.
        if _client is not None:
            return _client

        # Validate that the configuration actually contains the required data.
        if not config.BINANCE_API_KEY or not config.BINANCE_API_SECRET:
            raise ConfigurationError(
                "BINANCE_API_KEY and BINANCE_API_SECRET must both be set."
            )

        ClientClass = _import_binance()

        try:
            original_ping = getattr(ClientClass, "ping", None)
            if original_ping is not None:
                ClientClass.ping = lambda self: {}
            try:
                try:
                    _client = ClientClass(
                        api_key=config.BINANCE_API_KEY,
                        api_secret=config.BINANCE_API_SECRET,
                        testnet=True,
                    )
                except TypeError:
                    _client = ClientClass(
                        api_key=config.BINANCE_API_KEY,
                        api_secret=config.BINANCE_API_SECRET,
                    )
            finally:
                if original_ping is not None:
                    ClientClass.ping = original_ping

            # python-binance routes Futures calls through FUTURES_URL. Keep the
            # configured assignment endpoint visible while adding the /fapi API
            # prefix expected by the library.
            _client.FUTURES_URL = f"{config.BINANCE_BASE_URL}/fapi"

            # Quick health-check: a lightweight call that fails fast if
            # credentials are invalid.  `futures_exchange_info()` is idempotent and
            # cheap.
            _client.futures_exchange_info()
            logger.info("Binance Futures client initialized successfully (testnet).")

        except Exception as exc:
            _client = None  # Ensure we don't cache a broken client.
            logger.error("Failed to initialize Binance client: %s", exc, exc_info=True)

            # Map known exception classes to our domain exceptions.
            from binance.exceptions import (
                BinanceAPIException,
                BinanceRequestException,
            )

            if isinstance(exc, BinanceAPIException):
                if exc.code == -2015:
                    # Invalid API-key/secret (signature verification failed).
                    raise AuthenticationError(
                        "Invalid API key or secret (signature verification failed)."
                    ) from exc
                raise OrderPlacementError(
                    f"Binance API error {exc.code}: {exc.message}",
                    status_code=exc.code,
                    api_response={"code": exc.code, "msg": exc.message},
                ) from exc
            if isinstance(exc, BinanceRequestException):
                raise NetworkError(f"Network error while contacting Binance: {exc}") from exc

            try:
                from requests.exceptions import RequestException

                if isinstance(exc, RequestException):
                    raise NetworkError(f"Network error while contacting Binance: {exc}") from exc
            except ImportError:
                pass

            # Fallback for any other exception.
            raise OrderPlacementError(
                f"Unexpected error while initializing Binance client: {exc}"
            ) from exc

    return _client


def _ensure_client(config: Config) -> Any:
    """Internal helper that guarantees a valid client is available."""
    if _client is None:
        return initialize_binance_client(config)
    return _client


def _handle_binance_exception(exc: Exception) -> None:
    """Translate low-level `python-binance` exceptions into domain exceptions."""
    from binance.exceptions import (
        BinanceAPIException,
        BinanceRequestException,
    )

    if isinstance(exc, BinanceAPIException):
        if exc.code == -2015:
            raise AuthenticationError(
                "Invalid API key or secret (signature verification failed)."
            ) from exc
        raise OrderPlacementError(
            f"Binance API error {exc.code}: {exc.message}",
            status_code=exc.code,
            api_response={"code": exc.code, "msg": exc.message},
        ) from exc

    if isinstance(exc, BinanceRequestException):
        raise NetworkError(f"Network error while contacting Binance: {exc}") from exc

    try:
        from requests.exceptions import RequestException

        if isinstance(exc, RequestException):
            raise NetworkError(f"Network error while contacting Binance: {exc}") from exc
    except ImportError:
        pass

    # Any other exception is treated as a generic order-placement failure.
    raise OrderPlacementError(f"Unexpected error: {exc}") from exc


def place_market_order(
    symbol: str,
    side: str,
    quantity: float,
    config: Config,
) -> Dict[str, Any]:
    """Place a MARKET order on Binance Futures testnet.

    This is a thin wrapper around ``client.futures_create_order`` with
    ``type=MARKET``.  The function returns the raw JSON response from Binance
    so callers can extract fields like ``orderId``, ``status``, etc.

    Args:
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        quantity: Amount of the asset to trade.
        config: Application configuration (for client initialization).

    Returns:
        Raw response dictionary from the Binance API.

    Raises:
        AuthenticationError: If credentials are invalid.
        OrderPlacementError: If the API rejects the order.
        NetworkError: On network failures.
    """
    client = _ensure_client(config)

    payload = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": quantity,
        "newOrderRespType": "RESULT",
    }

    logger.debug("Sending MARKET order payload: %s", payload)

    try:
        response = client.futures_create_order(**payload)
        logger.info("MARKET order response: %s", response)
        return response
    except Exception as exc:
        logger.error("MARKET order failed: %s", exc, exc_info=True)
        _handle_binance_exception(exc)
        # _handle_binance_exception always raises; the line below is for type checkers.
        raise


def place_limit_order(
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    config: Config,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """Place a LIMIT order on Binance Futures testnet.

    Args:
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        quantity: Amount of the asset to trade.
        price: Limit price.
        config: Application configuration.
        time_in_force: Order duration policy (default ``GTC`` = Good‑Till‑Cancelled).

    Returns:
        Raw response dictionary from the Binance API.

    Raises:
        AuthenticationError: If credentials are invalid.
        OrderPlacementError: If the API rejects the order.
        NetworkError: On network failures.
    """
    client = _ensure_client(config)

    payload = {
        "symbol": symbol,
        "side": side,
        "type": "LIMIT",
        "timeInForce": time_in_force,
        "quantity": quantity,
        "price": price,
    }

    logger.debug("Sending LIMIT order payload: %s", payload)

    try:
        response = client.futures_create_order(**payload)
        logger.info("LIMIT order response: %s", response)
        return response
    except Exception as exc:
        logger.error("LIMIT order failed: %s", exc, exc_info=True)
        _handle_binance_exception(exc)
        raise
