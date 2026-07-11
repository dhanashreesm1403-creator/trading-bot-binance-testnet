"""
Thin wrapper around the Binance Futures (USDT-M) Testnet REST API.

Implemented with plain `requests` calls (signed with HMAC-SHA256) rather
than the python-binance SDK, so there is one fewer dependency and the
signing logic is fully visible/auditable. Swapping this module out for a
python-binance-backed implementation later would not require changing
orders.py or cli.py, since they only depend on the methods defined here.
"""

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot")

DEFAULT_BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW_MS = 5000
REQUEST_TIMEOUT_S = 10


class BinanceAPIError(Exception):
    """Raised when Binance returns an error response (4xx/5xx with a Binance error body)."""

    def __init__(self, status_code: int, code: Any, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code} (HTTP {status_code}): {message}")


class NetworkError(Exception):
    """Raised for connection failures, timeouts, or other transport-level problems."""


class BinanceFuturesClient:
    """Minimal signed REST client for Binance Futures Testnet."""

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = DEFAULT_BASE_URL,
        session: Optional[requests.Session] = None,
    ):
        if not api_key or not api_secret:
            raise ValueError("API key and secret are required.")
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params = dict(params)
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW_MS
        query = urlencode(params, doseq=True)
        signature = hmac.new(self.api_secret, query.encode("utf-8"), hashlib.sha256).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self, method: str, path: str, params: Dict[str, Any], signed: bool = True
    ) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        req_params = self._sign(params) if signed else params

        # Log the outgoing request (redact the signature so logs stay safe to share)
        safe_params = {k: v for k, v in req_params.items() if k != "signature"}
        logger.debug("Request: %s %s params=%s", method, url, safe_params)

        try:
            response = self.session.request(
                method, url, params=req_params, timeout=REQUEST_TIMEOUT_S
            )
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise NetworkError(f"Request to {url} timed out.") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s -> %s", method, url, exc)
            raise NetworkError(f"Could not connect to {url}: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request failure: %s %s -> %s", method, url, exc)
            raise NetworkError(f"Request to {url} failed: {exc}") from exc

        logger.debug("Response: HTTP %s body=%s", response.status_code, response.text)

        try:
            body = response.json()
        except ValueError:
            body = {}

        if not response.ok:
            code = body.get("code", response.status_code)
            message = body.get("msg", response.text or "Unknown error")
            logger.error("Binance API error: HTTP %s code=%s msg=%s", response.status_code, code, message)
            raise BinanceAPIError(response.status_code, code, message)

        return body

    def ping(self) -> Dict[str, Any]:
        """Check connectivity to the API (unsigned)."""
        return self._request("GET", "/fapi/v1/ping", {}, signed=False)

    def get_symbol_price(self, symbol: str) -> Dict[str, Any]:
        """Fetch the latest price for a symbol (unsigned)."""
        return self._request("GET", "/fapi/v1/ticker/price", {"symbol": symbol}, signed=False)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        time_in_force: str = "GTC",
    ) -> Dict[str, Any]:
        """Place an order on Binance Futures Testnet.

        Args:
            symbol: e.g. "BTCUSDT"
            side: "BUY" or "SELL"
            order_type: "MARKET" or "LIMIT"
            quantity: order quantity in base asset units
            price: required for LIMIT orders
            time_in_force: only used for LIMIT orders (default "GTC")

        Returns:
            The parsed JSON response from Binance.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force

        return self._request("POST", "/fapi/v1/order", params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query an existing order's status."""
        return self._request(
            "GET", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id}, signed=True
        )
