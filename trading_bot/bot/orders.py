"""
Order placement logic: sits between the CLI and the API client.

Responsible for logging a clear "before/after" picture of each order
(request summary + response summary) and translating low-level
client exceptions into a single OrderExecutionError the CLI can handle
uniformly.
"""

import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .client import BinanceAPIError, BinanceFuturesClient, NetworkError
from .validators import OrderRequest

logger = logging.getLogger("trading_bot")


class OrderExecutionError(Exception):
    """Raised when an order could not be placed, wrapping the root cause."""


@dataclass
class OrderResult:
    """Normalized, display-friendly view of a Binance order response."""

    order_id: Any
    status: str
    executed_qty: str
    avg_price: Optional[str]
    raw: Dict[str, Any]


class OrderService:
    """High-level order operations built on top of BinanceFuturesClient."""

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def place_order(self, order_request: OrderRequest) -> OrderResult:
        """Place a validated order and return a normalized result.

        Raises:
            OrderExecutionError: if the API call fails for any reason
                (bad request, auth failure, network issue, etc.)
        """
        logger.info(
            "Order request: symbol=%s side=%s type=%s quantity=%s price=%s",
            order_request.symbol,
            order_request.side,
            order_request.order_type,
            order_request.quantity,
            order_request.price if order_request.price is not None else "N/A",
        )

        try:
            response = self.client.place_order(
                symbol=order_request.symbol,
                side=order_request.side,
                order_type=order_request.order_type,
                quantity=order_request.quantity,
                price=order_request.price,
            )
        except BinanceAPIError as exc:
            logger.error("Order failed (API error): %s", exc)
            raise OrderExecutionError(str(exc)) from exc
        except NetworkError as exc:
            logger.error("Order failed (network error): %s", exc)
            raise OrderExecutionError(str(exc)) from exc

        result = OrderResult(
            order_id=response.get("orderId"),
            status=response.get("status", "UNKNOWN"),
            executed_qty=response.get("executedQty", "0"),
            avg_price=response.get("avgPrice"),
            raw=response,
        )

        logger.info(
            "Order response: orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )

        return result
