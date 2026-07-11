#!/usr/bin/env python3
"""
CLI entry point for the simplified Binance Futures Testnet trading bot.

Examples:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
"""

import argparse
import os
import sys

from bot.client import BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import OrderExecutionError, OrderService
from bot.validators import ValidationError, validate_order_request

DEFAULT_BASE_URL = "https://testnet.binancefuture.com"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place MARKET or LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side", required=True, choices=["BUY", "SELL", "buy", "sell"])
    parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "market", "limit"],
        help="Order type",
    )
    parser.add_argument("--quantity", required=True, help="Order quantity, e.g. 0.01")
    parser.add_argument(
        "--price", required=False, default=None, help="Limit price (required for LIMIT orders)"
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("BINANCE_API_KEY"),
        help="Binance Testnet API key (or set BINANCE_API_KEY env var)",
    )
    parser.add_argument(
        "--api-secret",
        default=os.environ.get("BINANCE_API_SECRET"),
        help="Binance Testnet API secret (or set BINANCE_API_SECRET env var)",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("BINANCE_BASE_URL", DEFAULT_BASE_URL),
        help=f"API base URL (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log verbosity (full detail always goes to the log file)",
    )
    return parser


def main(argv=None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    logger = setup_logging(args.log_level)

    # --- Validate input ---------------------------------------------------
    try:
        order_request = validate_order_request(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
        )
    except ValidationError as exc:
        logger.error("Invalid input: %s", exc)
        print(f"❌ Invalid input: {exc}")
        return 1

    # --- Check credentials ---------------------------------------------------
    if not args.api_key or not args.api_secret:
        logger.error("Missing API credentials.")
        print(
            "❌ Missing API credentials. Set BINANCE_API_KEY / BINANCE_API_SECRET "
            "env vars or pass --api-key / --api-secret."
        )
        return 1

    # --- Print order summary before sending --------------------------------
    print("=" * 50)
    print("ORDER REQUEST SUMMARY")
    print("=" * 50)
    print(f"  Symbol:     {order_request.symbol}")
    print(f"  Side:       {order_request.side}")
    print(f"  Type:       {order_request.order_type}")
    print(f"  Quantity:   {order_request.quantity}")
    print(f"  Price:      {order_request.price if order_request.price else 'N/A (market)'}")
    print("=" * 50)

    # --- Place the order -----------------------------------------------------
    try:
        client = BinanceFuturesClient(
            api_key=args.api_key, api_secret=args.api_secret, base_url=args.base_url
        )
        service = OrderService(client)
        result = service.place_order(order_request)
    except OrderExecutionError as exc:
        print(f"❌ Order failed: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 - final safety net, logged with full detail
        logger.exception("Unexpected error while placing order.")
        print(f"❌ Unexpected error: {exc}")
        return 1

    # --- Print result ---------------------------------------------------------
    print("ORDER RESPONSE")
    print("=" * 50)
    print(f"  Order ID:      {result.order_id}")
    print(f"  Status:        {result.status}")
    print(f"  Executed Qty:  {result.executed_qty}")
    print(f"  Avg Price:     {result.avg_price or 'N/A'}")
    print("=" * 50)
    print("✅ Order placed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
