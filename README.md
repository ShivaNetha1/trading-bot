# Binance Futures Testnet Trading Bot

## Project Overview

This project is a command-line Python trading bot for placing Binance USDT-M
Futures Testnet orders. It reads API credentials from `.env`, validates user
input, submits MARKET and LIMIT orders, prints clear request/response summaries,
and writes detailed logs for audit and troubleshooting.

The bot is for Testnet use only. Do not use mainnet API keys.

## Features

- Binance Futures Testnet endpoint: `https://testnet.binancefuture.com`
- MARKET orders
- LIMIT orders with `GTC` time in force
- BUY and SELL sides
- CLI arguments with optional interactive prompts
- Input validation for symbol, side, order type, quantity, and price
- Clear `ORDER REQUEST`, `ORDER RESPONSE`, `SUCCESS`, and `FAILED` console output
- Timestamped request, response, validation, network, API, and stack-trace logs

## Architecture

- `cli.py` parses arguments, prints summaries, and handles user-facing errors.
- `bot/config.py` loads `.env` and exposes project configuration.
- `bot/validators.py` contains pure validation helpers.
- `bot/orders.py` validates, logs, rate-limits, and calls the client layer.
- `bot/client.py` wraps `python-binance` Futures Testnet API calls.
- `bot/logging_config.py` creates the required log files.
- `bot/exceptions.py` defines custom domain exceptions.

## Folder Structure

```text
trading_bot/
|-- bot/
|   |-- __init__.py
|   |-- client.py
|   |-- config.py
|   |-- exceptions.py
|   |-- logging_config.py
|   |-- orders.py
|   `-- validators.py
|-- logs/
|   |-- limit_order.log
|   |-- market_order.log
|   `-- trading_bot.log
|-- .env.example
|-- .gitignore
|-- README.md
|-- cli.py
`-- requirements.txt
```

## Installation

Use Python 3.11 or newer.

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

macOS/Linux:

```bash
source venv/bin/activate
```

Install Requirements:

```bash
pip install -r requirements.txt
```

## Setup

### Create Testnet Account

Create or log in to a Binance Futures Testnet account:

```text
https://testnet.binancefuture.com
```

### Generate API Keys

Open API Management in the Futures Testnet UI, create an API key, save the API
secret, and enable the required Futures Testnet permissions.

### Create `.env`

Copy the example file:

```bash
cp .env.example .env
```

Add your Testnet credentials:

```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

## Run Commands

All commands run from the project root.

### Example MARKET Order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Example LIMIT Order

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 200000
```

### Interactive Mode

```bash
python cli.py --interactive
```

## Expected Output

Successful orders print:

```text
====================================
ORDER REQUEST
====================================
Symbol: BTCUSDT
Side: BUY
Order Type: MARKET
Quantity: 0.001
====================================
====================================
ORDER RESPONSE
====================================
Order ID: 123456789
Status: NEW
Executed Quantity: 0.0000
Average Price: 0
====================================
SUCCESS
```

Failures print:

```text
====================================
FAILED
====================================
Validation error for 'side': Side must be either 'BUY' or 'SELL'.
```

## Logging

The application writes logs under `logs/`:

- `logs/trading_bot.log`: general application, validation, network, API, and stack-trace logs
- `logs/market_order.log`: MARKET request payloads, responses, errors, and stack traces
- `logs/limit_order.log`: LIMIT request payloads, responses, errors, and stack traces

The submitted sample logs are intentionally preserved by `.gitignore` exceptions,
while `.env` and unrelated generated log files remain ignored.

## Error Handling

The bot handles:

- missing `.env` credentials
- invalid side
- invalid quantity
- negative quantity
- missing LIMIT price
- empty symbol
- invalid Binance symbol
- Binance API errors
- network failures
- unexpected exceptions with stack traces in logs

## Assumptions

- The bot is used only on Binance Futures Testnet.
- `.env` contains valid Testnet API credentials.
- Quantities and prices must satisfy Binance Futures symbol precision and minimums.
- LIMIT orders use `GTC`.
- MARKET order price is not accepted from the CLI.

## Troubleshooting

| Problem | Likely Cause | Fix |
| --- | --- | --- |
| Missing credential error | `.env` is absent or incomplete | Copy `.env.example` to `.env` and fill both variables |
| Invalid API key | Wrong key, wrong secret, or missing permissions | Regenerate Testnet keys and enable Futures permissions |
| Invalid symbol | Symbol is not listed on Futures Testnet | Use a valid symbol such as `BTCUSDT` |
| Precision or minimum error | Quantity or price does not meet Binance rules | Adjust quantity or price to symbol rules |
| Timestamp error | Local clock differs from Binance | Sync system time and retry |
| Network error | Internet, firewall, or Binance connectivity issue | Check connectivity and rerun |

## Future Improvements

- Add unit tests with mocked Binance responses.
- Add symbol precision checks before submitting orders.
- Add account balance checks before order placement.
- Add cancel-order support.
- Add Docker packaging.
- Add CI checks for formatting, linting, and tests.
