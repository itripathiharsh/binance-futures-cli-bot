![Trading Bot Banner](assets/banner.png)

# Binance Futures Testnet Trading Bot

## Project Overview

A robust, terminal-based Python application designed to execute MARKET, LIMIT, and STOP_LIMIT orders strictly on the Binance USDT-M Futures Testnet. It is built with a strong emphasis on clean architecture, strict input validation, resilient network handling, and structured logging. The application completely decouples the command-line interface from the core API logic, ensuring high maintainability and testability.

## Features

- **Multiple Order Types:** Natively supports MARKET, LIMIT, and STOP_LIMIT orders.
- **Directional Trading:** Execute both BUY (Long) and SELL (Short) positions.
- **Pre-flight Validation:** Strict formatting, bounds checking, and logical validation occur before any network requests are dispatched.
- **Resilient Connectivity:** Implements exponential backoff and retry mechanisms for transient network failures.
- **Asynchronous Fill Resolution:** Automatically polls the exchange to fetch accurate Average Price (avgPrice) data for Market orders that fill asynchronously.
- **Time Sync Correction:** Automatically detects and calculates the time offset between the local machine and Binance servers to prevent timestamp desynchronization errors.
- **Secure by Design:** API secrets are heavily redacted from all logging outputs, utilizing environment variables for strict security.
- **Dry Run Capability:** Safely validate inputs and simulate request parameters without engaging the network.

## Tech Stack

- **Language:** Python 3.10+
- **HTTP Client:** `requests` (Synchronous HTTP library)
- **Data Validation:** `pydantic` (v2) for strictly typed request/response models.
- **Configuration Management:** `python-dotenv` and `pydantic-settings` for parsing environment configurations.
- **CLI Framework:** Built-in `argparse` for dependency-free terminal interactions.
- **Testing:** `pytest` and `pytest-mock` for network-free, mocked unit testing.

## Folder Structure

```text
trading_bot/
├── assets/
│   └── banner.png
├── bot/
│   ├── __init__.py
│   ├── client.py           # Core HTTP integration and HMAC signing
│   ├── config.py           # Environment variables and Pydantic configuration
│   ├── exceptions.py       # Custom exception hierarchy
│   ├── logging_config.py   # Rotating log handlers
│   ├── models.py           # Pydantic data models for requests/responses
│   ├── orders.py           # Order placement logic and async polling
│   └── validators.py       # Stateless pure-function data validation
├── logs/
│   ├── .gitkeep
│   └── trading_bot.log     # Local execution logs (generated at runtime)
├── tests/
│   ├── __init__.py
│   ├── test_client.py
│   ├── test_orders.py
│   └── test_validators.py
├── cli.py                  # CLI entrypoint
├── README.md               # Documentation
├── requirements.txt        # Pinned dependencies
├── .env.example            # Template for environment variables
└── .gitignore              # Git ignore configuration
```

## Installation

1. Clone the repository and navigate into the root directory.
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Binance Futures Testnet Setup

To interact with the bot, you must obtain API keys strictly for the Futures Testnet. Spot Testnet keys will not work.

1. Navigate to [Binance Futures Testnet](https://testnet.binancefuture.com).
2. Log in with your Binance account (or register a mock account).
3. Under your profile settings, generate a new API Key and Secret.
4. Keep these values secure; they will be placed in your local environment file.

## Creating .env

Duplicate the provided `.env.example` file and rename it to `.env`.

```bash
cp .env.example .env
```

Populate the `.env` file with your generated credentials:

```ini
# Binance Futures Testnet credentials
BINANCE_API_KEY=your_futures_testnet_api_key_here
BINANCE_API_SECRET=your_futures_testnet_api_secret_here

# Advanced Configuration (Optional)
BINANCE_BASE_URL=https://testnet.binancefuture.com
RECV_WINDOW=5000
REQUEST_TIMEOUT_SECONDS=10
LOG_DIR=logs
LOG_LEVEL=INFO
```

## Running Examples

The CLI strictly enforces the structure of arguments based on the order type. Use the `--help` command to view all available parameters:

```bash
python cli.py --help
```

### Sample Commands

**Market Buy:**
Executes an immediate purchase at the current market price.
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

**Limit Sell:**
Places a sell order that will only execute if the price reaches 65,000 or higher.
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000 --time-in-force GTC
```

**Stop Limit Buy:**
Places a trigger (stop price) at 60,500. Once triggered, a limit order to buy at 61,000 is placed on the books.
```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 61000 --stop-price 60500
```

**Dry Run:**
Validates all inputs locally and prints the constructed request to the terminal without communicating with Binance.
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
```

## Assumptions

- **Environment Restriction:** Intended solely for the Binance USDT-M Futures Testnet. It is not configured for Mainnet usage.
- **Precision:** Quantity decimal precision is statically limited to a maximum of 8 decimal places on the client side. Live exchange `LOT_SIZE` and `PRICE_FILTER` endpoints are intentionally bypassed for simplicity.
- **Average Price Latency:** The Binance Testnet often returns an `avgPrice` of 0 immediately after a Market order is placed due to asynchronous matching engines. The bot mitigates this by aggressively polling the `/fapi/v1/order` endpoint up to 3 times (500ms intervals) to retrieve the accurate execution price.

## Error Handling

The application converts specific operational states into distinct exit codes for easy programmatic integration:

| Exit Code | Classification | Meaning |
|---|---|---|
| 0 | Success | The order was successfully executed (or a dry-run completed successfully). |
| 1 | API / Logic Error | Binance rejected the order (e.g., insufficient margin, invalid price) or an unhandled exception occurred. |
| 2 | Validation Error | Command-line inputs failed pre-flight formatting checks or the `.env` configuration is missing. |
| 3 | Network Error | The application failed to reach Binance servers after exhausting all backoff retries. |

## Logging

Structured logs are written safely to disk inside the `logs` directory. 

- **Target:** `logs/trading_bot.log`
- **Rotation:** Maximum 5MB per file, keeping the 5 most recent backups.
- **Redaction:** API secrets and HMAC signatures are permanently redacted from all outputs.
- **Console Output:** Warnings and Errors are streamed to the terminal console, ensuring standard I/O remains unobstructed during successful executions.
