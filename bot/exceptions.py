class TradingBotError(Exception):
    """Base class for all bot-specific exceptions."""
    pass

class ConfigError(TradingBotError):
    """Missing/invalid configuration (.env)."""
    pass

class ValidationError(TradingBotError):
    """Invalid CLI input. May carry a list of individual violation messages."""
    def __init__(self, message: str, violations: list[str] | None = None):
        super().__init__(message)
        self.violations = violations or []

class NetworkError(TradingBotError):
    """Connection/timeout failure talking to Binance, after retries exhausted."""
    pass

class BinanceAPIError(TradingBotError):
    """Non-2xx response from Binance with a parsed error code/message."""
    def __init__(self, code: int, msg: str, http_status: int):
        super().__init__(f"Binance API Error {code}: {msg} (HTTP {http_status})")
        self.code = code
        self.msg = msg
        self.http_status = http_status
