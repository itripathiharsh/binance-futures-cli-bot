import logging
import os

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
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    logger = logging.getLogger("trading_bot")
    
    # Avoid duplicate handlers if called multiple times in tests/dev
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)  # Let handlers filter by their own levels

    formatter = logging.Formatter('%(asctime)s | %(levelname)-8s | %(name)s | %(message)s')

    from logging.handlers import RotatingFileHandler
    log_file = os.path.join(log_dir, "trading_bot.log")
    file_handler = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=5, encoding='utf-8')
    
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)

    import sys
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.WARNING)
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)

    return logger
