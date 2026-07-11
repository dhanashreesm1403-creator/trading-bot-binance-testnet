"""
Input validation for order parameters.

Keeping validation separate from both the CLI and the API client means
the same rules can be reused/tested independently, and API calls are
never attempted with obviously-bad input.
"""

import re
from dataclasses import dataclass
from typing import Optional


class ValidationError(Exception):
    """Raised when user-supplied order input fails validation."""


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT"}
# Binance Futures symbols are uppercase alphanumeric, e.g. BTCUSDT, ETHUSDT
SYMBOL_PATTERN = re.compile(r"^[A-Z0-9]{5,20}$")


@dataclass
class OrderRequest:
    """A validated, normalized order request ready to send to the API."""

    symbol: str
    side: str
    order_type: str
    quantity: float
    price: Optional[float] = None


def validate_order_request(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
) -> OrderRequest:
    """Validate and normalize raw CLI input into an OrderRequest.

    Raises:
        ValidationError: if any field is missing, malformed, or inconsistent.
    """
    if not symbol:
        raise ValidationError("Symbol is required (e.g. BTCUSDT).")
    symbol = symbol.strip().upper()
    if not SYMBOL_PATTERN.match(symbol):
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Expected uppercase alphanumeric, e.g. BTCUSDT."
        )

    side = (side or "").strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"Side must be one of {sorted(VALID_SIDES)}, got '{side}'.")

    order_type = (order_type or "").strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Order type must be one of {sorted(VALID_ORDER_TYPES)}, got '{order_type}'."
        )

    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError(f"Quantity must be a number, got '{quantity}'.")
    if quantity <= 0:
        raise ValidationError(f"Quantity must be > 0, got {quantity}.")

    normalized_price: Optional[float] = None
    if order_type == "LIMIT":
        if price is None:
            raise ValidationError("Price is required for LIMIT orders.")
        try:
            normalized_price = float(price)
        except (TypeError, ValueError):
            raise ValidationError(f"Price must be a number, got '{price}'.")
        if normalized_price <= 0:
            raise ValidationError(f"Price must be > 0, got {normalized_price}.")
    elif price is not None:
        # Silently ignore a stray --price on a MARKET order rather than erroring,
        # but flag it so the caller can warn the user.
        raise ValidationError("Price should not be provided for MARKET orders.")

    return OrderRequest(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=normalized_price,
    )
