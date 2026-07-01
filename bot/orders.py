import logging
import time

from .client import BinanceFuturesClient
from .models import OrderRequest, OrderResult

logger = logging.getLogger("trading_bot")

def place_order(client: BinanceFuturesClient, order: OrderRequest) -> OrderResult:
    """
    1. Logs the order request summary.
    2. Calls client.place_order(order).
    3. Builds OrderResult from response.
    4. If order.type == 'MARKET' and response lacks a usable avgPrice
       (i.e. avgPrice == '0' or missing), polls client.get_order() up to
       3 times / 500ms apart to fetch the filled avgPrice.
    5. Returns OrderResult.
    """
    
    price_str = f", price={order.price}" if order.price else ""
    tif_str = f", tif={order.time_in_force}" if order.time_in_force else ""
    stop_str = f", stop_price={order.stop_price}" if order.stop_price else ""
    
    logger.info(f"Order Request Summary: {order.symbol} {order.side} {order.type} "
                f"qty={order.quantity}{price_str}{stop_str}{tif_str}")
                
    response = client.place_order(order)
    
    order_id = response.get("orderId", 0)
    status = response.get("status", "UNKNOWN")
    orig_qty = float(response.get("origQty", "0"))
    executed_qty = float(response.get("executedQty", "0"))
    price = float(response.get("price", "0")) if "price" in response and response["price"] else None
    avg_price = float(response.get("avgPrice", "0")) if "avgPrice" in response and response["avgPrice"] else None
    
    if order.type == "MARKET" and (avg_price is None or avg_price == 0):
        # Poll up to 3 times / 500ms apart
        for attempt in range(3):
            time.sleep(0.5)
            try:
                poll_resp = client.get_order(order.symbol, order_id)
                new_avg_price = float(poll_resp.get("avgPrice", "0"))
                new_status = poll_resp.get("status", status)
                status = new_status
                if new_avg_price > 0:
                    avg_price = new_avg_price
                    logger.info(f"Market order filled avgPrice fetched successfully: {avg_price} (Attempt {attempt+1})")
                    break
            except Exception as e:
                logger.warning(f"Failed to fetch market order filled avgPrice (Attempt {attempt+1}): {e}")
                
        if avg_price == 0:
            logger.warning("Could not fetch a non-zero avgPrice for MARKET order after polling.")
            
    return OrderResult(
        order_id=order_id,
        symbol=response.get("symbol", order.symbol),
        side=response.get("side", order.side),
        type=response.get("type", order.type),
        status=status,
        orig_qty=orig_qty,
        executed_qty=executed_qty,
        price=price,
        avg_price=avg_price,
        raw_response=response
    )
