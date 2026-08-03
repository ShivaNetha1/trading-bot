"""Input validation for CLI arguments.

This module contains small, pure functions that validate the user-supplied
arguments coming from the CLI.  Each validator raises :class:`ValidationError`
with a helpful message when the input is invalid, letting the CLI layer
print a user-friendly error and exit cleanly.
"""


import re
from .exceptions import ValidationError


def validate_symbol(symbol: str) -> str:
    """Validate the trading-pair symbol.

    Rules:
    * Must not be empty.
    * Must consist only of uppercase letters and digits (Binance convention).

    Args:
        symbol: Raw string from the CLI (e.g. ``"BTCUSDT"``).

    Returns:
        The symbol itself if validation passes.

    Raises:
        ValidationError: If the symbol is empty or contains invalid characters.
    """
    if not symbol:
        raise ValidationError("symbol", "Symbol must not be empty.")

    if not re.fullmatch(r"[A-Z0-9]+", symbol):
        raise ValidationError(
            "symbol", "Symbol must contain only uppercase letters and digits."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate the order side.

    Rules:
    * Must be either ``BUY`` or ``SELL`` (case-insensitive input accepted).

    Args:
        side: Raw string from the CLI (e.g. ``"buy"``).

    Returns:
        Normalized side (always uppercase).

    Raises:
        ValidationError: If the value is not one of the two allowed sides.
    """
    side_upper = side.upper()
    if side_upper not in {"BUY", "SELL"}:
        raise ValidationError("side", "Side must be either 'BUY' or 'SELL'.")
    return side_upper


def validate_order_type(order_type: str) -> str:
    """Validate the order type.

    Rules:
    * Must be either ``MARKET`` or ``LIMIT`` (case-insensitive input accepted).

    Args:
        order_type: Raw string from the CLI (e.g. ``"limit"``).

    Returns:
        Normalized order type (always uppercase).

    Raises:
        ValidationError: If the value is not one of the two allowed types.
    """
    type_upper = order_type.upper()
    if type_upper not in {"MARKET", "LIMIT"}:
        raise ValidationError("type", "Type must be either 'MARKET' or 'LIMIT'.")
    return type_upper


def validate_quantity(quantity_str: str) -> float:
    """Validate the order quantity.

    Rules:
    * Must be a positive floating-point number.
    * Must be greater than zero.

    Args:
        quantity_str: Raw string from the CLI (e.g. ``"0.001"``).

    Returns:
        The quantity as a ``float`` if validation passes.

    Raises:
        ValidationError: If the string cannot be parsed as a float or is
            not positive.
    """
    try:
        quantity = float(quantity_str)
    except ValueError:
        raise ValidationError(
            "quantity", "Quantity must be a valid floating-point number."
        )

    if quantity <= 0:
        raise ValidationError("quantity", "Quantity must be greater than zero.")
    return quantity


def validate_price(price_str: str | None, order_type: str) -> float | None:
    """Validate the order price.

    Rules:
    * Required for ``LIMIT`` orders.
    * Must be a positive floating-point number when provided.
    * Ignored (and must be ``None``) for ``MARKET`` orders.

    Args:
        price_str: Raw string from the CLI (or ``None`` if omitted).
        order_type: Already validated order type (``MARKET`` or ``LIMIT``).

    Returns:
        The price as a ``float`` for limit orders, or ``None`` for market orders.

    Raises:
        ValidationError: If the price is missing for a limit order, or if it
            is not a positive number.
    """
    if order_type == "MARKET":
        if price_str is not None:
            raise ValidationError(
                "price", "Price must not be provided for market orders."
            )
        return None

    # order_type == "LIMIT"
    if price_str is None:
        raise ValidationError("price", "Price is required for limit orders.")

    try:
        price = float(price_str)
    except ValueError:
        raise ValidationError("price", "Price must be a valid floating-point number.")

    if price <= 0:
        raise ValidationError("price", "Price must be greater than zero.")
    return price