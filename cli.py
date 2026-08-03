"""Command-line interface for the Binance Futures Testnet trading bot."""

import argparse
import logging
import sys
from typing import Any, Dict, Optional

from bot.config import Config
from bot.exceptions import TradingBotError, ValidationError
from bot.logging_config import setup_logging
from bot.orders import place_limit_order, place_market_order
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


logger = logging.getLogger("trading_bot.cli")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Place MARKET and LIMIT orders on Binance Futures Testnet."
    )
    parser.add_argument("--symbol", help="Trading pair, for example BTCUSDT.")
    parser.add_argument("--side", help="BUY or SELL.")
    parser.add_argument("--type", dest="order_type", help="MARKET or LIMIT.")
    parser.add_argument("--quantity", help="Order quantity.")
    parser.add_argument("--price", help="Limit price. Required for LIMIT orders.")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Prompt for missing order values.",
    )
    return parser


def prompt_missing(args: argparse.Namespace) -> argparse.Namespace:
    args.symbol = args.symbol or input("Enter symbol: ").strip()
    args.side = args.side or input("Enter side (BUY/SELL): ").strip()
    args.order_type = args.order_type or input("Enter order type (MARKET/LIMIT): ").strip()
    args.quantity = args.quantity or input("Enter quantity: ").strip()

    order_type = (args.order_type or "").upper()
    if order_type == "LIMIT" and args.price is None:
        args.price = input("Enter price: ").strip()
    return args


def validate_args(args: argparse.Namespace) -> Dict[str, Optional[str]]:
    missing = [
        name
        for name in ("symbol", "side", "order_type", "quantity")
        if not getattr(args, name)
    ]
    if missing:
        raise ValidationError(
            "arguments",
            f"Missing required argument(s): {', '.join('--' + item.replace('_', '-') for item in missing)}.",
        )

    order_type = validate_order_type(args.order_type)
    symbol = validate_symbol(args.symbol.strip())
    side = validate_side(args.side.strip())
    quantity = args.quantity.strip()
    validate_quantity(quantity)

    price = args.price.strip() if args.price is not None else None
    validate_price(price, order_type=order_type)

    return {
        "symbol": symbol,
        "side": side,
        "order_type": order_type,
        "quantity": quantity,
        "price": price,
    }


def print_request_summary(request: Dict[str, Optional[str]]) -> None:
    print("=" * 36)
    print("ORDER REQUEST")
    print("=" * 36)
    print(f"Symbol: {request['symbol']}")
    print(f"Side: {request['side']}")
    print(f"Order Type: {request['order_type']}")
    print(f"Quantity: {request['quantity']}")
    if request["order_type"] == "LIMIT":
        print(f"Price: {request['price']}")
    print("=" * 36)


def print_response_summary(response: Dict[str, Any]) -> None:
    print("=" * 36)
    print("ORDER RESPONSE")
    print("=" * 36)
    print(f"Order ID: {response.get('orderId')}")
    print(f"Status: {response.get('status')}")
    print(f"Executed Quantity: {response.get('executedQty')}")
    print(f"Average Price: {response.get('avgPrice', '0')}")
    print("=" * 36)


def execute_order(request: Dict[str, Optional[str]]) -> Dict[str, Any]:
    Config.validate()
    if request["order_type"] == "MARKET":
        return place_market_order(
            symbol=request["symbol"] or "",
            side=request["side"] or "",
            quantity=request["quantity"] or "",
        )
    return place_limit_order(
        symbol=request["symbol"] or "",
        side=request["side"] or "",
        quantity=request["quantity"] or "",
        price=request["price"] or "",
    )


def main(argv: Optional[list[str]] = None) -> int:
    setup_logging()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.interactive or (argv is None and len(sys.argv) == 1):
        args = prompt_missing(args)

    try:
        request = validate_args(args)
        print_request_summary(request)
        logger.info("ORDER REQUEST: %s", request)

        response = execute_order(request)
        logger.info("ORDER RESPONSE: %s", response)
        print_response_summary(response)
        print("SUCCESS")
        return 0
    except TradingBotError as exc:
        logger.error("Order failed: %s", exc, exc_info=True)
        print("=" * 36)
        print("FAILED")
        print("=" * 36)
        print(str(exc))
        return 1
    except Exception as exc:
        logger.error("Unexpected failure: %s", exc, exc_info=True)
        print("=" * 36)
        print("FAILED")
        print("=" * 36)
        print(f"Unexpected error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
