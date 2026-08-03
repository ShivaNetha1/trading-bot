"""Order business-logic layer for Binance Futures.

This module provides the high-level functions that the CLI (and any future
caller) uses to place orders.  It sits between the CLI and the low-level
:mod:`bot.client` wrapper, performing:

* **Validation** – delegates to :mod:`bot.validators`.
* **Logging** – records the full order payload and the parsed Binance
  response in every relevant log file.
* **Orchestration** – calls the appropriate client function, catches
  domain exceptions, and returns a *parsed* response (a plain ``dict``
  with only the fields specified in the project requirements).

The module never talks to Binance directly; that responsibility belongs to
:mod:`bot.client`.
"""

import logging
import threading
import time
from typing import Any, Dict, Optional

from .client import (
    initialize_binance_client,
    place_limit_order as client_place_limit_order,
    place_market_order as client_place_market_order,
)
from .config import Config
from .exceptions import (
    AuthenticationError,
    ConfigurationError,
    NetworkError,
    OrderPlacementError,
    TradingBotError,
)
from .logging_config import get_logger
from .validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)

logger = get_logger("orders")
market_logger = get_logger("market_order")
limit_logger = get_logger("limit_order")

# ---------------------------------------------------------------------------
# Rate-limiting helper
# ---------------------------------------------------------------------------
# Binance imposes rate limits; we use a simple semaphore to stay within the
# documented testnet limit.  Production systems should implement a more
# sophisticated token-bucket or leaky-bucket strategy.
_rate_limiter = threading.Semaphore(10)


class RateLimitError(TradingBotError):
    """Raised when too many concurrent API calls are attempted."""


def _acquire_rate_limit() -> Optional[RateLimitError]:
    """Block until a rate-limit slot is available.

    Returns:
        ``None`` on success, or a :class:`RateLimitError` if the call would
        need to wait longer than the configured timeout.
    """
    acquired = _rate_limiter.acquire(blocking=False)
    if not acquired:
        # Retry once after a short delay to avoid thundering-herd issues.
        time.sleep(0.1)
        acquired = _rate_limiter.acquire(blocking=False)
        if not acquired:
            return RateLimitError("Rate limit exceeded – too many concurrent requests.")
    return None


def _release_rate_limit() -> None:
    """Release the rate-limit semaphore."""
    _rate_limiter.release()


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------
def _parse_order_response(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the fields the CLI needs from a raw Binance order response.

    Args:
        raw: The full response dictionary returned by the Binance API.

    Returns:
        A dictionary with keys: ``orderId``, ``status``, ``executedQty``,
        ``avgPrice``, ``symbol``, ``type``, ``side``.
    """
    parsed = {
        "orderId": raw.get("orderId"),
        "status": raw.get("status", "UNKNOWN"),
        "executedQty": raw.get("executedQty", "0"),
        "avgPrice": raw.get("avgPrice", "0"),
        "symbol": raw.get("symbol"),
        "type": raw.get("type"),
        "side": raw.get("side"),
    }

    # Log the full raw response for debugging.
    logger.debug("Parsed order response: %s", parsed)

    return parsed


# ---------------------------------------------------------------------------
# Public order functions
# ---------------------------------------------------------------------------
def ensure_config(config: Config) -> None:
    """Validate that the configuration object contains all required values."""
    if not config.BINANCE_API_KEY:
        raise ConfigurationError("BINANCE_API_KEY")
    if not config.BINANCE_API_SECRET:
        raise ConfigurationError("BINANCE_API_SECRET")


def place_market_order(
    symbol: str,
    side: str,
    quantity: str,
    price: Optional[str] = None,
) -> Dict[str, Any]:
    """Place a MARKET order and return a parsed response.

    Args:
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        quantity: Quantity as a string (converted to float internally).
        price: Must be ``None`` for market orders.

    Returns:
        Parsed response dictionary.

    Raises:
        ValidationError: If any argument fails validation.
        AuthenticationError: If Binance credentials are invalid.
        OrderPlacementError: If Binance rejects the order.
        NetworkError: On network failures.
    """
    # ---- 1. Validate inputs (pure, no side-effects) -----------------------
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    quantity_f = validate_quantity(quantity)
    price_f = validate_price(price, order_type="MARKET")

    logger.info(
        "Preparing MARKET order – symbol=%s, side=%s, quantity=%s", symbol, side, quantity_f
    )
    logger.debug("MARKET order payload: %s", {"symbol": symbol, "side": side, "quantity": quantity_f})
    market_logger.info(
        "MARKET request payload: %s",
        {
            "symbol": symbol,
            "side": side,
            "type": "MARKET",
            "quantity": quantity_f,
            "newOrderRespType": "RESULT",
        },
    )

    # ---- 2. Acquire rate-limit slot ---------------------------------------
    rl_err = _acquire_rate_limit()
    if rl_err is not None:
        raise rl_err

    config = Config()
    ensure_config(config)

    # ---- 3. Delegate to client --------------------------------------------
    try:
        # Ensure the client is initialized before attempting the order.
        initialize_binance_client(config)

        raw_response = client_place_market_order(
            symbol=symbol,
            side=side,
            quantity=quantity_f,
            config=config,
        )

        logger.info("MARKET order succeeded – orderId=%s", raw_response.get("orderId"))
        market_logger.info("MARKET response payload: %s", raw_response)
        return _parse_order_response(raw_response)

    except (AuthenticationError, NetworkError, OrderPlacementError) as exc:
        market_logger.error("MARKET order failed: %s", exc, exc_info=True)
        raise
    except Exception as exc:
        logger.error("Unexpected error placing MARKET order: %s", exc, exc_info=True)
        market_logger.error("Unexpected MARKET order error: %s", exc, exc_info=True)
        raise OrderPlacementError(f"Unexpected error: {exc}") from exc
    finally:
        _release_rate_limit()


def place_limit_order(
    symbol: str,
    side: str,
    quantity: str,
    price: str,
) -> Dict[str, Any]:
    """Place a LIMIT order and return a parsed response.

    Args:
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        quantity: Quantity as a string (converted to float internally).
        price: Limit price as a string (converted to float internally).

    Returns:
        Parsed response dictionary.

    Raises:
        ValidationError: If any argument fails validation.
        AuthenticationError: If Binance credentials are invalid.
        OrderPlacementError: If Binance rejects the order.
        NetworkError: On network failures.
    """
    # ---- 1. Validate inputs -----------------------------------------------
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    quantity_f = validate_quantity(quantity)
    price_f = validate_price(price, order_type="LIMIT")

    logger.info(
        "Preparing LIMIT order – symbol=%s, side=%s, quantity=%s, price=%s",
        symbol, side, quantity_f, price_f,
    )
    logger.debug(
        "LIMIT order payload: %s",
        {"symbol": symbol, "side": side, "quantity": quantity_f, "price": price_f},
    )
    limit_logger.info(
        "LIMIT request payload: %s",
        {
            "symbol": symbol,
            "side": side,
            "type": "LIMIT",
            "timeInForce": "GTC",
            "quantity": quantity_f,
            "price": price_f,
        },
    )

    # ---- 2. Acquire rate-limit slot ---------------------------------------
    rl_err = _acquire_rate_limit()
    if rl_err is not None:
        raise rl_err

    config = Config()
    ensure_config(config)

    # ---- 3. Delegate to client --------------------------------------------
    try:
        # Ensure the client is initialized before attempting the order.
        initialize_binance_client(config)

        raw_response = client_place_limit_order(
            symbol=symbol,
            side=side,
            quantity=quantity_f,
            price=price_f,
            config=config,
        )

        logger.info("LIMIT order succeeded – orderId=%s", raw_response.get("orderId"))
        limit_logger.info("LIMIT response payload: %s", raw_response)
        return _parse_order_response(raw_response)

    except (AuthenticationError, NetworkError, OrderPlacementError) as exc:
        limit_logger.error("LIMIT order failed: %s", exc, exc_info=True)
        raise
    except Exception as exc:
        logger.error("Unexpected error placing LIMIT order: %s", exc, exc_info=True)
        limit_logger.error("Unexpected LIMIT order error: %s", exc, exc_info=True)
        raise OrderPlacementError(f"Unexpected error: {exc}") from exc
    finally:
        _release_rate_limit()
