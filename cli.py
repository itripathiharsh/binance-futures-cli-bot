import argparse
import sys
if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
import logging

from bot.config import load_settings
from bot.exceptions import TradingBotError, ConfigError, ValidationError, NetworkError, BinanceAPIError
from bot.logging_config import setup_logging
from bot.validators import validate_order_request
from bot.client import BinanceFuturesClient
from bot.orders import place_order

def build_parser() -> argparse.ArgumentParser:
    epilog = '''
Examples:
  Market buy:  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  Limit sell:  python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
  Stop Limit:  python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 61000 --stop-price 60500
'''
    parser = argparse.ArgumentParser(
        description="Trading Bot for Binance USDT-M Futures Testnet",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--symbol", type=str, required=True, help="e.g. BTCUSDT")
    parser.add_argument("--side", type=str, required=True, choices=["BUY", "SELL", "buy", "sell"], help="BUY or SELL")
    parser.add_argument("--type", type=str, required=True, choices=["MARKET", "LIMIT", "STOP_LIMIT", "market", "limit", "stop_limit"], help="MARKET, LIMIT or STOP_LIMIT")
    parser.add_argument("--quantity", type=float, required=True, help="Order quantity in base asset")
    parser.add_argument("--price", type=float, required=False, help="Required only if type is LIMIT or STOP_LIMIT")
    parser.add_argument("--stop-price", type=float, required=False, help="Required only if type is STOP_LIMIT")
    parser.add_argument("--time-in-force", type=str, required=False, choices=["GTC", "IOC", "FOK", "gtc", "ioc", "fok"], help="One of GTC, IOC, FOK (default: GTC)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print the would-be request without calling the API")
    
    return parser

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    
    try:
        settings = load_settings()
    except ConfigError as e:
        print(f"Configuration Error: {e}")
        return 2
        
    setup_logging(settings.log_dir, settings.log_level)
    logger = logging.getLogger("trading_bot")
    
    raw_request = {
        "symbol": args.symbol,
        "side": args.side,
        "type": args.type,
        "quantity": args.quantity,
        "price": args.price,
        "stop_price": args.stop_price,
        "time_in_force": args.time_in_force
    }
    
    try:
        order = validate_order_request(raw_request)
    except ValidationError as e:
        print("Validation Error:")
        for violation in e.violations:
            print(f"  - {violation}")
        if not e.violations:
            print(f"  - {e}")
        return 2

    price_str = f" | Price: {order.price}" if order.price else ""
    tif_str = f" | TIF: {order.time_in_force}" if order.time_in_force else ""
    stop_str = f" | Stop Price: {order.stop_price}" if order.stop_price else ""
    
    print("--- Order Request Summary ---")
    print(f"Symbol: {order.symbol} | Side: {order.side} | Type: {order.type} | Qty: {order.quantity}{price_str}{stop_str}{tif_str}")
    print("-----------------------------")

    if args.dry_run:
        print("[DRY RUN] No order was sent.")
        return 0

    client = BinanceFuturesClient(settings)
    
    try:
        result = place_order(client, order)
        
        print("\n--- Order Response ---")
        print(f"Order ID: {result.order_id}")
        print(f"Status: {result.status}")
        
        if result.avg_price and result.avg_price > 0:
            print(f"Executed Qty: {result.executed_qty}")
            print(f"Avg Price: {result.avg_price}")
        else:
            print(f"Orig Qty: {result.orig_qty}")
            if result.price:
                print(f"Price: {result.price}")
            print("(Note: Market orders may not return avgPrice synchronously)")
            
        print("✅ SUCCESS")
        return 0
        
    except BinanceAPIError as e:
        print(f"\nBinance API Error {e.code}: {e.msg}")
        print("❌ FAILED")
        logger.exception("Binance API Error")
        return 1
    except NetworkError as e:
        print(f"\nNetwork Error: {e}")
        print("❌ FAILED")
        logger.exception("Network Error")
        return 3
    except Exception as e:
        print(f"\nUnexpected Error: {e}")
        print("❌ FAILED")
        logger.exception("Unexpected Error")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
