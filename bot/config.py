import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from .exceptions import ConfigError

class Settings(BaseSettings):
    api_key: str
    api_secret: str
    base_url: str = "https://testnet.binancefuture.com"
    recv_window: int = 5000
    request_timeout_seconds: float = 10.0
    log_dir: str = "logs"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="BINANCE_",
        extra="ignore",
    )

def load_settings() -> Settings:
    """
    Loads .env via python-dotenv/pydantic-settings.
    Raises ConfigError if api_key or api_secret are missing/empty.
    Also validates base_url starts with https://.
    """
    # pydantic-settings will automatically load from .env if it exists
    # If API_KEY or API_SECRET are missing in env vars or .env, it raises ValidationError from pydantic.
    # We will catch that and raise our own ConfigError.
    
    # We manually check the environment or let Pydantic handle it.
    try:
        # pydantic settings will look for BINANCE_API_KEY etc due to prefix
        settings = Settings()
    except Exception as e:
        raise ConfigError(f"Configuration error: {e}. Ensure BINANCE_API_KEY and BINANCE_API_SECRET are set.") from e
        
    if not settings.api_key:
        raise ConfigError("BINANCE_API_KEY cannot be empty.")
    if not settings.api_secret:
        raise ConfigError("BINANCE_API_SECRET cannot be empty.")
    if not settings.base_url.startswith("https://"):
        raise ConfigError(f"BINANCE_BASE_URL must start with https://, got: {settings.base_url}")
        
    # Apply LOG_DIR and LOG_LEVEL from env explicitly if they were set without prefix
    # Actually pydantic-settings might miss them if they don't have BINANCE_ prefix and we used env_prefix="BINANCE_".
    # Wait, the spec says LOG_DIR and LOG_LEVEL, not BINANCE_LOG_DIR. 
    # Let's adjust settings to explicitly read them without prefix if needed, or we just rely on os.environ.
    # Let's override using os.environ for non-prefixed vars.
    if "LOG_DIR" in os.environ:
        settings.log_dir = os.environ["LOG_DIR"]
    if "LOG_LEVEL" in os.environ:
        settings.log_level = os.environ["LOG_LEVEL"]
    if "RECV_WINDOW" in os.environ:
        settings.recv_window = int(os.environ["RECV_WINDOW"])
    if "REQUEST_TIMEOUT_SECONDS" in os.environ:
        settings.request_timeout_seconds = float(os.environ["REQUEST_TIMEOUT_SECONDS"])

    return settings
