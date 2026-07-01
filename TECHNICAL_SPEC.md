# TECHNICAL_SPEC.md
## Simplified Trading Bot — Binance Futures Testnet (USDT-M)

> **Purpose of this document**
> This is a complete, self-contained software specification for an autonomous coding agent (e.g. Antigravity/Claude/other) to build the entire project end-to-end, with no additional clarification needed. Every requirement, structure, contract, and acceptance criterion needed to produce a submittable deliverable is defined below. The agent should implement **exactly** what is specified, ask no follow-up questions, and make reasonable, clearly-documented assumptions only where explicitly permitted.

---

## 1. Project Overview

Build a Python 3.x CLI application ("Trading Bot") that places **MARKET** and **LIMIT** orders on **Binance USDT-M Futures Testnet** (`https://testnet.binancefuture.com`), for both **BUY** and **SELL** sides, with strict input validation, structured logging, and clean separation between the API/client layer and the CLI/command layer.

The final deliverable is a runnable, well-documented, testable Python project that a human reviewer can clone, configure with their own testnet API keys, and use to place real testnet orders — with all requests/responses/errors captured in log files.

### Goals
- Correctness: orders must actually place successfully against the real testnet API.
- Clarity: readable, modular, reusable code — no god-files, no logic in the CLI layer.
- Robustness: predictable behavior on bad input, API errors, and network failures.
- Traceability: every API interaction is logged in a structured, non-noisy way.
- Documentation: a README that lets a stranger run this in under 5 minutes.

### Non-Goals (explicitly out of scope for core requirements)
- No live/mainnet trading support (testnet base URL only, hardcoded default, overridable via env var only for test purposes).
- No persistent database, no web server, no GUI (unless the bonus lightweight UI is implemented, see §20).
- No portfolio/PnL tracking, no strategy backtesting.

---

## 2. Functional Requirements

FR1. The application MUST place orders on Binance USDT-M Futures Testnet via the official REST API.

FR2. The application MUST support order type `MARKET` and `LIMIT`.

FR3. The application MUST support order side `BUY` and `SELL`.

FR4. The application MUST accept the following inputs via CLI arguments:
   - `--symbol` (str, required) — e.g. `BTCUSDT`
   - `--side` (str, required) — `BUY` or `SELL`
   - `--type` (str, required) — `MARKET` or `LIMIT`
   - `--quantity` (float, required) — order quantity in base asset
   - `--price` (float, required only if `--type LIMIT`)
   - `--time-in-force` (str, optional, default `GTC`, only relevant for LIMIT) — one of `GTC`, `IOC`, `FOK`
   - `--dry-run` (flag, optional) — validate and print the would-be request without calling the API

FR5. The application MUST validate all inputs **before** any network call is made (see §10).

FR6. The application MUST print to stdout, for every order attempt:
   - A formatted "Order Request Summary" block (symbol, side, type, quantity, price if applicable, time-in-force if applicable, timestamp).
   - On success: a formatted "Order Response" block containing `orderId`, `status`, `executedQty`, `avgPrice` (if present in response; otherwise show `origQty`/`price` and note that market orders may not return avgPrice synchronously and a fallback query is attempted, see §9.5), plus a clear `✅ SUCCESS` line.
   - On failure: the error type, human-readable message, and a clear `❌ FAILED` line. The process must exit with non-zero status code on failure.

FR7. The application MUST log every API request, every API response, and every error/exception to a rotating log file on disk (see §12). Logs must NOT contain the API secret key in plaintext.

FR8. The application MUST implement a third order type as a bonus: **STOP-LIMIT** (`STOP` order type on Binance Futures API), selectable via `--type STOP_LIMIT`, requiring `--price` and `--stop-price`. This is optional but the agent SHOULD implement it since it is a low-cost bonus (see §20).

FR9. The CLI MUST support a `--help` flag (via argparse's built-in help) documenting every argument with examples.

FR10. Configuration (API key/secret/base URL) MUST be supplied via environment variables loaded from a `.env` file, never hardcoded, never passed as CLI arguments.

---

## 3. Non-Functional Requirements

NFR1. **Language/runtime**: Python ≥ 3.10.

NFR2. **Dependencies**: minimal, pinned in `requirements.txt`. Allowed: `requests`, `python-dotenv`, `pydantic` (v2), `click` (or `argparse` from stdlib — use **argparse**, stdlib, no extra dependency needed for CLI, per §11), `tenacity` (optional, for retry backoff — allowed but not required).
   - Do **NOT** use `python-binance` — implement direct REST calls via `requests`. This keeps the HTTP contract fully visible/auditable in the client layer, which is better for grading on "correctness" and "code quality."

NFR3. **No network calls at import time.** All I/O happens inside functions/methods, never at module load.

NFR4. **No global mutable state** except a module-level logger.

NFR5. **Testability**: the client layer (`bot/client.py`) MUST be unit-testable with mocked HTTP responses (no real network needed for unit tests).

NFR6. **Performance**: single order placement round-trip should add no more than the network latency itself — no artificial sleeps except documented retry/backoff and the market-order fill-status polling described in §9.5 (bounded, max 3 attempts, 500ms apart).

NFR7. **Security**: see §19.

NFR8. **Portability**: must run on Linux/macOS/Windows with only stdlib + pinned pip packages. No shell-specific syntax in Python code.

NFR9. **Idempotency of validation**: running with `--dry-run` must never hit the network.

---

## 4. Architecture

Layered architecture, strict one-directional dependency flow:

```
cli.py  →  bot/orders.py  →  bot/client.py  →  Binance REST API
   ↓             ↓                ↓
bot/validators.py     bot/exceptions.py
   ↓             ↓                ↓
        bot/logging_config.py (used by all layers)
        bot/config.py (used by client.py only)
        bot/models.py (used by orders.py, client.py, cli.py)
```

- **`cli.py`** — argument parsing, human-facing I/O (print statements), calls into `bot/orders.py`, catches exceptions from lower layers and converts them into exit codes + friendly messages. Contains **no** business logic and **no** direct `requests` calls.
- **`bot/orders.py`** — the "service" layer. Builds an `OrderRequest` model from validated CLI input, calls `bot/client.py`, interprets the response into an `OrderResult` model, handles the market-order avgPrice fallback lookup.
- **`bot/client.py`** — thin, testable wrapper around Binance Futures REST endpoints. Owns HMAC signing, timestamp, request/response logging, retry-on-network-error, and raises typed exceptions (see §13) on HTTP/API errors. Knows nothing about CLI or argparse.
- **`bot/validators.py`** — pure functions, no I/O. Validates symbol format, side, order type, quantity, price, time-in-force, stop-price. Raises `ValidationError`.
- **`bot/models.py`** — Pydantic v2 models: `OrderRequest`, `OrderResponse`, `AccountConfig` (see §16).
- **`bot/exceptions.py`** — exception hierarchy (see §13).
- **`bot/config.py`** — loads and validates environment/config via `pydantic-settings` or manual `os.environ` + `python-dotenv`.
- **`bot/logging_config.py`** — configures a rotating file handler + console handler (see §12).

---

## 5. Directory Structure

The agent MUST produce exactly this structure (file names must match):

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py
│   ├── orders.py
│   ├── validators.py
│   ├── models.py
│   ├── exceptions.py
│   ├── config.py
│   └── logging_config.py
├── tests/
│   ├── __init__.py
│   ├── test_validators.py
│   ├── test_client.py
│   └── test_orders.py
├── logs/
│   └── .gitkeep
├── cli.py
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
└── pyproject.toml   (optional, may exist alongside requirements.txt for packaging/linting config only)
```

---

## 6. Module Responsibilities & Function Specifications

### 6.1 `bot/config.py`

```python
class Settings(BaseModel):
    api_key: str
    api_secret: str
    base_url: str = "https://testnet.binancefuture.com"
    recv_window: int = 5000
    request_timeout_seconds: float = 10.0
    log_dir: str = "logs"
    log_level: str = "INFO"

def load_settings() -> Settings:
    """
    Loads .env via python-dotenv, reads BINANCE_API_KEY, BINANCE_API_SECRET,
    BINANCE_BASE_URL (optional override), RECV_WINDOW (optional),
    REQUEST_TIMEOUT_SECONDS (optional), LOG_DIR (optional), LOG_LEVEL (optional).
    Raises ConfigError if api_key or api_secret are missing/empty.
    """
```

### 6.2 `bot/exceptions.py`

See full hierarchy in §13. All custom exceptions live here.

### 6.3 `bot/models.py`

Pydantic v2 models — see §17 for full field definitions.

### 6.4 `bot/validators.py`

Pure, stateless, side-effect-free functions. Each raises `ValidationError` (with a specific, actionable message) on failure, returns the normalized value on success.

```python
def validate_symbol(symbol: str) -> str:
    """Uppercases, strips whitespace. Must match regex ^[A-Z0-9]{5,20}$.
    Must end with a known quote asset suffix from an allow-list
    {"USDT","BUSD","USDC"} — reject otherwise with a clear message."""

def validate_side(side: str) -> str:
    """Uppercases. Must be exactly 'BUY' or 'SELL'."""

def validate_order_type(order_type: str) -> str:
    """Uppercases. Must be one of 'MARKET', 'LIMIT', 'STOP_LIMIT'."""

def validate_quantity(quantity: float) -> float:
    """Must be > 0. Must not exceed 8 decimal places. Rejects NaN/inf."""

def validate_price(price: float | None, order_type: str) -> float | None:
    """If order_type in ('LIMIT','STOP_LIMIT'): price is required and must be > 0.
    If order_type == 'MARKET': price must be None (reject if provided)."""

def validate_stop_price(stop_price: float | None, order_type: str) -> float | None:
    """Required and > 0 if order_type == 'STOP_LIMIT', else must be None."""

def validate_time_in_force(tif: str, order_type: str) -> str | None:
    """Only relevant for LIMIT/STOP_LIMIT. Must be one of GTC, IOC, FOK.
    Returns None for MARKET orders regardless of input."""

def validate_order_request(raw: dict) -> OrderRequest:
    """Orchestrates all of the above, returns a fully validated OrderRequest
    Pydantic model or raises ValidationError with all violations concatenated
    (validate all fields, don't fail fast on first error — collect and report
    all problems in one pass for a better UX)."""
```

### 6.5 `bot/client.py`

```python
class BinanceFuturesClient:
    def __init__(self, settings: Settings) -> None: ...

    def _sign(self, params: dict) -> dict:
        """Adds timestamp + recvWindow, computes HMAC-SHA256 signature using
        api_secret, returns params dict with 'signature' appended."""

    def _headers(self) -> dict:
        """Returns {'X-MBX-APIKEY': api_key}."""

    def _request(self, method: str, path: str, params: dict, signed: bool) -> dict:
        """
        Core HTTP call.
        - Builds full URL from base_url + path.
        - Logs outgoing request (method, path, params with secret/key redacted).
        - Executes via requests with timeout=settings.request_timeout_seconds.
        - Retries on network-level errors (requests.exceptions.ConnectionError,
          Timeout) up to 3 attempts with exponential backoff (0.5s, 1s, 2s).
        - Logs response status + body (truncated/summarized, not raw dump if huge).
        - On HTTP 4xx/5xx: parses Binance error JSON {"code": ..., "msg": ...}
          and raises BinanceAPIError(code, msg, http_status).
        - On network failure after retries exhausted: raises NetworkError.
        - On non-JSON response: raises BinanceAPIError with parse failure message.
        - Returns parsed JSON dict on success.
        """

    def ping(self) -> dict:
        """GET /fapi/v1/ping — connectivity check, unsigned."""

    def get_server_time(self) -> dict:
        """GET /fapi/v1/time — unsigned."""

    def place_order(self, order: OrderRequest) -> dict:
        """
        POST /fapi/v1/order — signed.
        Maps OrderRequest -> Binance params:
          symbol, side, type, quantity, price (if LIMIT/STOP_LIMIT),
          timeInForce (if LIMIT/STOP_LIMIT), stopPrice (if STOP_LIMIT).
        For STOP_LIMIT, Binance Futures order 'type' param value is 'STOP'.
        Returns raw response dict.
        """

    def get_order(self, symbol: str, order_id: int) -> dict:
        """GET /fapi/v1/order — signed. Used for the market-order avgPrice
        fallback poll described in §9.5."""
```

### 6.6 `bot/orders.py`

```python
def place_order(client: BinanceFuturesClient, order: OrderRequest) -> OrderResult:
    """
    1. Logs the order request summary.
    2. Calls client.place_order(order).
    3. Builds OrderResult from response.
    4. If order.type == 'MARKET' and response lacks a usable avgPrice
       (i.e. avgPrice == '0' or missing), polls client.get_order() up to
       3 times / 500ms apart to fetch the filled avgPrice, best-effort —
       does not fail the overall order if this fallback fails, just logs
       a warning and proceeds with whatever data is available.
    5. Returns OrderResult. Raises typed exceptions on failure (propagated
       from client layer; this function does not swallow exceptions).
    """
```

### 6.7 `bot/logging_config.py`

```python
def setup_logging(log_dir: str, log_level: str) -> logging.Logger:
    """
    Creates log_dir if missing.
    Returns a logger named 'trading_bot' with:
      - RotatingFileHandler -> {log_dir}/trading_bot.log
        (maxBytes=5_000_000, backupCount=5, encoding='utf-8')
      - StreamHandler -> stdout (level WARNING and above only, to keep
        stdout clean for the human-facing print() output which is separate
        from logging)
    Format: '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'
    File handler level = log_level (default INFO).
    """
```

### 6.8 `cli.py`

```python
def build_parser() -> argparse.ArgumentParser:
    """Defines all arguments from FR4, with argparse choices=[...] for
    side/type/time-in-force, type=float for quantity/price/stop-price,
    required=True where applicable, and a rich epilog with usage examples."""

def main(argv: list[str] | None = None) -> int:
    """
    1. Parse args.
    2. Load settings (config.load_settings()) — catch ConfigError, print
       friendly message, return exit code 2.
    3. Setup logging.
    4. Validate args via bot.validators.validate_order_request() — catch
       ValidationError, print all violations, return exit code 2.
    5. Print 'Order Request Summary' block.
    6. If --dry-run: print '[DRY RUN] No order was sent.' and return 0.
    7. Instantiate BinanceFuturesClient(settings).
    8. Call bot.orders.place_order(client, order) inside try/except covering
       BinanceAPIError, NetworkError, and a final catch-all Exception.
    9. On success: print 'Order Response' block + '✅ SUCCESS', return 0.
    10. On BinanceAPIError: print Binance's error code+msg + '❌ FAILED',
        log exception with traceback, return 1.
    11. On NetworkError: print network failure message + '❌ FAILED',
        log exception, return 3.
    12. On unexpected Exception: print generic failure message, log full
        traceback, return 1.
    """

if __name__ == "__main__":
    raise SystemExit(main())
```

---

## 7. CLI Design

### 7.1 Invocation

```
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000 --time-in-force GTC
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 61000 --stop-price 60500
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
```

### 7.2 Help output requirement

`python cli.py --help` MUST show every flag, its type, whether required, and at least one usage example in the epilog, e.g.:

```
Examples:
  Market buy:  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  Limit sell:  python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
```

### 7.3 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success (or dry-run completed) |
| 1 | API-level error (order rejected) or unexpected error |
| 2 | Input validation / configuration error |
| 3 | Network/connectivity failure |

---

## 8. Binance API Integration Details

- Base URL: `https://testnet.binancefuture.com` (from config, overridable via `BINANCE_BASE_URL` env var for testing only).
- Endpoints used:
  - `GET /fapi/v1/ping` (optional startup connectivity check)
  - `GET /fapi/v1/time`
  - `POST /fapi/v1/order` (signed) — place order
  - `GET /fapi/v1/order` (signed) — query order (for avgPrice fallback)
- Auth: HMAC-SHA256 signature over the query string using the API secret; `X-MBX-APIKEY` header with the API key; `timestamp` (ms epoch) and `recvWindow` params required on every signed request.
- Order params mapping:

| CLI field | Binance param | Notes |
|---|---|---|
| symbol | `symbol` | uppercased |
| side | `side` | BUY / SELL |
| type | `type` | MARKET / LIMIT / STOP (for STOP_LIMIT) |
| quantity | `quantity` | string-formatted to avoid float precision issues |
| price | `price` | only for LIMIT/STOP |
| time_in_force | `timeInForce` | only for LIMIT/STOP |
| stop_price | `stopPrice` | only for STOP |

- All numeric params sent to Binance MUST be converted to strings with fixed-point formatting (no scientific notation) before being placed in the request, to avoid Binance `-1100` illegal characters errors.
- Response fields of interest: `orderId`, `status`, `executedQty`, `origQty`, `avgPrice`, `price`, `side`, `type`, `symbol`.

---

## 9. Business Rules & Behavior Details

9.1 MARKET orders never include `price` or `timeInForce`.

9.2 LIMIT and STOP_LIMIT orders always require `price`; STOP_LIMIT additionally requires `stopPrice`.

9.3 Default `timeInForce` is `GTC` if not explicitly provided for LIMIT/STOP_LIMIT.

9.4 Quantity precision: validate against 8 decimals client-side; do NOT attempt to fetch/enforce exchange-specific `LOT_SIZE` filters (out of scope) — but document this limitation clearly in the README as an assumption.

9.5 MARKET order `avgPrice` fallback: Binance Futures market order responses sometimes return `avgPrice: "0"` immediately after placement because fill confirmation is asynchronous. The bot MUST attempt up to 3 polls (500ms apart) of `GET /fapi/v1/order` to retrieve a non-zero `avgPrice`/final `status`, best-effort, non-fatal if it never resolves.

9.6 `--dry-run` performs full validation and prints the request summary but makes zero network calls.

---

## 10. Validation Rules (Summary Table)

| Field | Rule |
|---|---|
| symbol | Non-empty, uppercased, `^[A-Z0-9]{5,20}$`, must end in USDT/BUSD/USDC |
| side | Exactly `BUY` or `SELL` (case-insensitive input, normalized) |
| type | Exactly `MARKET`, `LIMIT`, or `STOP_LIMIT` |
| quantity | Float > 0, ≤ 8 decimal places, finite |
| price | Required & > 0 for LIMIT/STOP_LIMIT; must be absent for MARKET |
| stop_price | Required & > 0 for STOP_LIMIT only; must be absent otherwise |
| time_in_force | One of GTC/IOC/FOK; ignored/None for MARKET |

All validation errors are collected and reported together (not fail-fast) so the user sees every problem in one run.

---

## 11. CLI Framework Choice

Use **argparse** (Python stdlib) — zero extra dependency, fully sufficient for the flat flag structure required, keeps `requirements.txt` minimal. (Click/Typer are acceptable alternatives but argparse is the default choice for this spec; do not introduce Typer/Click unless implementing the bonus "enhanced CLI UX," in which case Click MAY be added and documented in the README.)

---

## 12. Logging Specification

- Logger name: `trading_bot`.
- Destination: `logs/trading_bot.log` (rotating, 5MB × 5 backups).
- Also stream WARNING+ to console (keeps normal stdout output — the human-facing summaries — uncluttered).
- Every API request logged at INFO with: HTTP method, endpoint path, and params **with `signature` and any secret redacted** (replace with `***REDACTED***`).
- Every API response logged at INFO with: HTTP status code and a summarized body (orderId/status/etc., not the full raw JSON if excessively large — it won't be for this API, so full JSON is fine here).
- All exceptions logged at ERROR with full stack trace (`logger.exception(...)`).
- No secrets (API key/secret) ever appear in any log line.
- Log lines must be single-purpose and structured — avoid duplicate/noisy logging of the same event at multiple levels.

**Required deliverable**: after implementation, the agent (or the human running this) must execute at least one MARKET order and one LIMIT order against the real testnet and include the resulting `logs/trading_bot.log` excerpts (or the full file) as part of deliverables — this cannot be faked/mocked for the submission.

---

## 13. Exception Hierarchy

Defined in `bot/exceptions.py`:

```python
class TradingBotError(Exception):
    """Base class for all bot-specific exceptions."""

class ConfigError(TradingBotError):
    """Missing/invalid configuration (.env)."""

class ValidationError(TradingBotError):
    """Invalid CLI input. May carry a list of individual violation messages."""
    def __init__(self, message: str, violations: list[str] | None = None): ...

class NetworkError(TradingBotError):
    """Connection/timeout failure talking to Binance, after retries exhausted."""

class BinanceAPIError(TradingBotError):
    """Non-2xx response from Binance with a parsed error code/message."""
    def __init__(self, code: int, msg: str, http_status: int): ...
```

`cli.py` catches these at the top level ONLY (no broad `except Exception` inside lower layers swallowing errors silently — lower layers let exceptions propagate).

---

## 14. Configuration Management

- `.env` file (git-ignored) loaded via `python-dotenv` at startup in `bot/config.py`.
- Required vars: `BINANCE_API_KEY`, `BINANCE_API_SECRET`.
- Optional vars: `BINANCE_BASE_URL`, `RECV_WINDOW`, `REQUEST_TIMEOUT_SECONDS`, `LOG_DIR`, `LOG_LEVEL`.
- Missing required vars → `ConfigError` with an actionable message ("Set BINANCE_API_KEY in your .env file — see .env.example").

---

## 15. `.env.example` Specification

```
# Binance Futures Testnet credentials
# Get these from https://testnet.binancefuture.com after registering
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here

# Optional overrides
BINANCE_BASE_URL=https://testnet.binancefuture.com
RECV_WINDOW=5000
REQUEST_TIMEOUT_SECONDS=10
LOG_DIR=logs
LOG_LEVEL=INFO
```

---

## 16. `requirements.txt` Specification

```
requests>=2.31,<3
python-dotenv>=1.0,<2
pydantic>=2.5,<3
pytest>=8.0,<9
pytest-mock>=3.12,<4
```

(Add `click>=8.1,<9` only if the bonus enhanced CLI UX is implemented.)

---

## 17. Pydantic Models (`bot/models.py`)

```python
from pydantic import BaseModel, Field
from typing import Literal

class OrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    type: Literal["MARKET", "LIMIT", "STOP_LIMIT"]
    quantity: float = Field(gt=0)
    price: float | None = Field(default=None, gt=0)
    stop_price: float | None = Field(default=None, gt=0)
    time_in_force: Literal["GTC", "IOC", "FOK"] | None = None

class OrderResult(BaseModel):
    order_id: int
    symbol: str
    side: str
    type: str
    status: str
    orig_qty: float
    executed_qty: float
    price: float | None = None
    avg_price: float | None = None
    raw_response: dict
```

---

## 18. Type Hints & Coding Standards

- Full type hints on every function signature (params + return type). No untyped `def foo(x):`.
- `mypy`-clean is a stretch goal, not mandatory, but avoid obviously untyped code.
- Follow PEP 8. Use `black`-style formatting (line length 100).
- Docstrings (Google or reST style, be consistent) on every public function/class describing purpose, args, returns, raises.
- No bare `except:`; always catch specific exception types.
- No `print()` inside `bot/*` modules — only `cli.py` prints to stdout for human-facing output; `bot/*` modules only log.
- Constants (allowed order types, sides, quote assets, retry counts) defined at module top, not magic literals inline.

---

## 19. Security Requirements

- API secret NEVER logged, NEVER printed, NEVER committed. `.env` MUST be in `.gitignore`.
- `.env.example` contains placeholder values only.
- README MUST explicitly instruct: use **testnet-only** keys, never mainnet keys.
- No eval/exec, no shell=True subprocess calls anywhere in the codebase.
- HTTPS only — base URL must be validated to start with `https://` in `config.py` (reject `http://` with `ConfigError`).

---

## 20. Bonus / Optional Enhancements

Pick **one** (agent should implement the first, as it's the most natural extension of the existing architecture):

1. **STOP_LIMIT order type** (already specified as part of the core spec in §6.5/§8/§10 — implement this by default since it reuses the LIMIT code path almost entirely).
2. Enhanced CLI UX: interactive confirmation prompt before sending a real (non-dry-run) order, colored terminal output (via stdlib only — no extra dependency, or `colorama` if added to requirements and documented), input re-prompting on validation errors.
3. Lightweight UI: out of scope unless explicitly requested later; do not implement by default.

Document whichever bonus was implemented clearly in the README under a "Bonus Features" section.

---

## 21. Testing Requirements

- `tests/test_validators.py`: covers every rule in §10 — valid cases and each rejection case, including the "all violations collected" behavior.
- `tests/test_client.py`: mocks `requests.post`/`requests.get` (via `pytest-mock` or `unittest.mock.patch`) to verify:
  - correct signing/param construction,
  - correct handling of a successful response,
  - correct exception raised on a 4xx Binance error body,
  - correct exception raised on a `requests.exceptions.ConnectionError` after retries.
- `tests/test_orders.py`: verifies `place_order()` correctly builds `OrderResult`, and exercises the avgPrice fallback polling logic with a mocked client.
- Tests must run via `pytest` with **zero** real network calls — all Binance interaction mocked.
- Include a one-line command in the README: `pytest -v`.

---

## 22. README.md Requirements

The generated `README.md` MUST contain, in this order:

1. **Project title + one-paragraph description.**
2. **Setup steps**:
   - Clone repo, create venv, `pip install -r requirements.txt`.
   - Register a Binance Futures Testnet account at https://testnet.binancefuture.com and generate API key/secret.
   - Copy `.env.example` to `.env` and fill in credentials.
3. **How to run — examples** (reuse §7.1 examples verbatim, plus the STOP_LIMIT example, plus `--dry-run` and `--help`).
4. **Exit codes table** (reuse §7.3).
5. **Project structure** (reuse §5 tree).
6. **Logging** — where logs are written, how to inspect them.
7. **Running tests** — `pytest -v`.
8. **Assumptions** (explicit bullet list) — MUST include at minimum:
   - Testnet only; not intended for mainnet use.
   - No exchange `LOT_SIZE`/`PRICE_FILTER` enforcement beyond basic client-side validation (per §9.4).
   - Market order `avgPrice` may be approximate/best-effort due to async fill confirmation (per §9.5).
9. **Bonus features implemented** (per §20).
10. **Known limitations.**

---

## 23. Documentation Standards

- All public functions/classes have docstrings (see §18).
- README is the single source of truth for a human running the project — it must be copy-paste runnable with zero guessing.
- Inline comments only where logic is non-obvious (signature generation, retry/backoff, avgPrice polling) — do not over-comment trivial code.

---

## 24. Implementation Constraints

- Do not use `python-binance` (see NFR2 rationale).
- Do not use any async framework (no `asyncio`/`aiohttp`) — synchronous `requests` only; this is a simple single-order CLI tool, not a high-throughput system.
- Do not add a database, ORM, or persistent state store.
- Do not add authentication/user-account systems beyond the single Binance API key/secret pair.
- Do not hardcode API keys anywhere in source.
- Keep the entire project under roughly 800–1000 lines of application code (excluding tests/docs) — if it's growing much larger, something is over-engineered relative to this spec.

---

## 25. Acceptance Criteria

AC1. `python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01` successfully places a market order on testnet and prints a success block with `orderId`.

AC2. `python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price <valid_price>` successfully places a limit order on testnet.

AC3. Invalid inputs (bad symbol, bad side, missing price for LIMIT, negative quantity, etc.) are rejected **before** any network call, with clear, specific error messages, and exit code 2.

AC4. A deliberately wrong API key produces a clean `BinanceAPIError`-driven failure message (not a raw traceback dump to the user), exit code 1, and a full traceback in the log file.

AC5. Killing network connectivity (or pointing `BINANCE_BASE_URL` at an unreachable host) produces a `NetworkError` failure message after retries, exit code 3.

AC6. `--dry-run` never contacts the network (verifiable by unplugging network / pointing at invalid host and confirming it still succeeds).

AC7. `logs/trading_bot.log` contains one full request/response cycle for a MARKET order and one for a LIMIT order, with no secrets present.

AC8. `pytest -v` passes with zero real network calls.

AC9. README allows a new developer to go from `git clone` to a successful test order in under 5 minutes, following only the README.

AC10. All code has type hints and docstrings per §18.

---

## 26. Definition of Done

- [ ] All files in §5 directory structure exist.
- [ ] All functions/classes in §6 implemented per spec.
- [ ] All validation rules in §10 enforced and tested.
- [ ] Exception hierarchy in §13 fully implemented and used correctly (no generic exceptions leaking to the user).
- [ ] Logging per §12 implemented; log file demonstrates a real MARKET and a real LIMIT order.
- [ ] `.env.example`, `requirements.txt`, `.gitignore` present and correct.
- [ ] `README.md` complete per §22.
- [ ] `pytest -v` passes, zero network calls in tests.
- [ ] STOP_LIMIT bonus implemented (§20 option 1) or another bonus clearly documented.
- [ ] All items in §25 Acceptance Criteria verified manually against the real testnet.
- [ ] No secrets committed anywhere (double-check git history/diff before final submission).

---

## 27. Final Verification Checklist (run before calling the task complete)

1. `pip install -r requirements.txt` in a clean venv succeeds.
2. `cp .env.example .env` then fill in real testnet keys.
3. `python cli.py --help` shows full usage.
4. `python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run` → validates, prints summary, makes no network call.
5. `python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01` → real order placed, response printed, log written.
6. `python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price <price near current mark>` → real order placed, response printed, log written.
7. Trigger a validation error (e.g. omit `--price` for LIMIT) → clean error, exit code 2, no network call, no log entry beyond the validation error.
8. Trigger an API error (e.g. absurd price like 1) → clean error, exit code 1, error logged with traceback.
9. `pytest -v` → all green.
10. Inspect `logs/trading_bot.log` → confirm no secrets present, confirm both MARKET and LIMIT request/response cycles are visible.
11. Review directory against §5 — no extra stray files, no `__pycache__` committed (ensure `.gitignore` covers it).
12. Zip or push to a public GitHub repo as the final deliverable, including the log file excerpts as required in §12.

---

## 28. Deliverables Checklist (matches original task requirements)

- [ ] Public GitHub repo (or zip) with source code.
- [ ] `README.md` with setup steps, run examples, assumptions.
- [ ] `requirements.txt`.
- [ ] Log file(s) showing at least one MARKET order and one LIMIT order executed against testnet.
- [ ] (Bonus) STOP_LIMIT order type implemented and documented.

---

*End of specification. Build exactly this — no scope additions, no scope reductions, no clarifying questions needed.*