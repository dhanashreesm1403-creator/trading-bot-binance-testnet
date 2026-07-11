# Simplified Trading Bot — Binance Futures Testnet (USDT-M)

A small, structured Python CLI application that places MARKET and LIMIT
orders on the Binance Futures Testnet, with clean separation between the
API layer, order logic, input validation, and the command-line interface.

## Project Structure

```
trading_bot/
  bot/
    __init__.py
    client.py          # Signed REST client for Binance Futures Testnet
    orders.py           # Order placement logic + result formatting
    validators.py        # CLI input validation
    logging_config.py    # Logging setup (console + rotating file)
  cli.py                 # CLI entry point (argparse)
  logs/
    trading_bot.log       # Created automatically on first run
  requirements.txt
  README.md
```

## Setup

### 1. Create a Binance Futures Testnet account

1. Go to https://testnet.binancefuture.com
2. Log in with a GitHub account (this is how the testnet handles auth).
3. Once logged in, go to the **API Key** section of the testnet dashboard
   and generate an API key + secret. These are separate from your real
   Binance account credentials and only work against the testnet.
4. Use the testnet's **Faucet** to fund your testnet USDT-M futures wallet
   with fake balance so you can actually fill orders.

### 2. Install Python dependencies

Requires Python 3.8+.

```bash
cd trading_bot
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Provide your API credentials

Either export environment variables:

```bash
export BINANCE_API_KEY="your_testnet_api_key"
export BINANCE_API_SECRET="your_testnet_api_secret"
```

or pass them directly on the command line with `--api-key` / `--api-secret`
(shown below). Environment variables are recommended so secrets don't end
up in your shell history or logs.

## How to Run

### Place a MARKET order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Place a LIMIT order

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
```

### Full option list

```bash
python cli.py --help
```

| Flag           | Required | Notes                                              |
|----------------|----------|-----------------------------------------------------|
| `--symbol`     | Yes      | e.g. `BTCUSDT`                                       |
| `--side`       | Yes      | `BUY` or `SELL` (case-insensitive)                   |
| `--type`       | Yes      | `MARKET` or `LIMIT` (case-insensitive)               |
| `--quantity`   | Yes      | Order quantity in base asset units                    |
| `--price`      | LIMIT only | Required for LIMIT orders; rejected for MARKET      |
| `--api-key`    | No*      | Falls back to `BINANCE_API_KEY` env var               |
| `--api-secret` | No*      | Falls back to `BINANCE_API_SECRET` env var             |
| `--base-url`   | No       | Defaults to `https://testnet.binancefuture.com`        |
| `--log-level`  | No       | Console verbosity: `DEBUG`/`INFO`/`WARNING`/`ERROR`     |

\* One of env var or CLI flag is required.

### Sample output

```
==================================================
ORDER REQUEST SUMMARY
==================================================
  Symbol:     BTCUSDT
  Side:       BUY
  Type:       MARKET
  Quantity:   0.01
  Price:      N/A (market)
==================================================
ORDER RESPONSE
==================================================
  Order ID:      12345678
  Status:        NEW
  Executed Qty:  0.01
  Avg Price:     60123.40
==================================================
✅ Order placed successfully.
```

## Logging

Every run appends to `logs/trading_bot.log` (auto-created, rotates at 5MB,
keeps 3 backups):

- Every outgoing request (endpoint + parameters, with the HMAC signature
  redacted so logs are safe to share)
- Every raw API response
- Validation errors, API errors, and network errors, each with enough
  context to debug without re-running the command
- The console only shows `INFO`+ by default; the log file always captures
  `DEBUG`+ detail

## Error Handling

The app distinguishes and handles three failure categories:

1. **Invalid input** (`bot/validators.py`) — e.g. missing price on a LIMIT
   order, non-numeric quantity, unsupported side — caught before any
   network call is made.
2. **API errors** (`bot/client.py` → `BinanceAPIError`) — Binance returned
   an HTTP error with a `code`/`msg` body (e.g. insufficient balance,
   invalid symbol, bad signature).
3. **Network errors** (`bot/client.py` → `NetworkError`) — timeouts,
   DNS/connection failures, or other transport-level issues.

All three are caught in `cli.py` and reported with a clear ✅/❌ message
and a non-zero exit code on failure, so the tool is easy to script around.

## Assumptions

- Only **MARKET** and **LIMIT** orders are in scope per the core
  requirements; LIMIT orders use `timeInForce=GTC` (Good-Til-Cancelled).
- The app is a one-shot CLI (one order per invocation) rather than a
  long-running process, per "Accept and validate user input via CLI."
- API credentials are Testnet-only; the base URL is hardcoded to default
  to `https://testnet.binancefuture.com` but can be overridden via
  `--base-url` for flexibility (e.g. pointing at a local mock server for
  testing).
- Quantity/price precision (lot size, tick size) validation is left to
  Binance's own API error response rather than duplicated client-side,
  since those rules vary per symbol and are queryable via
  `/fapi/v1/exchangeInfo` — a natural next step if extending this bot.
- No order-cancellation or order-history commands were implemented, since
  they weren't in the core requirements (a `get_order` method exists in
  `client.py` as a starting point for that extension).

## Possible Extensions (not implemented)

- Stop-Limit / OCO / TWAP order types
- Interactive menu-driven CLI mode
- `exchangeInfo`-based client-side precision/step-size validation
- Order status polling / cancellation commands
