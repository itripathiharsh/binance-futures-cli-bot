import math
import re
from typing import Any
from .exceptions import ValidationError
from .models import OrderRequest

def validate_symbol(symbol: str) -> str:
    """Uppercases, strips whitespace. Must match regex ^[A-Z0-9]{5,20}$.
    Must end with a known quote asset suffix from an allow-list
    {"USDT","BUSD","USDC"} — reject otherwise with a clear message."""
    symbol = symbol.strip().upper()
    if not re.match(r"^[A-Z0-9]{5,20}$", symbol):
        raise ValidationError(f"Symbol '{symbol}' must be alphanumeric and 5-20 characters long.")
    
    valid_suffixes = ("USDT", "BUSD", "USDC")
    if not any(symbol.endswith(suffix) for suffix in valid_suffixes):
        raise ValidationError(f"Symbol '{symbol}' must end with one of {valid_suffixes}.")
    
    return symbol

def validate_side(side: str) -> str:
    """Uppercases. Must be exactly 'BUY' or 'SELL'."""
    side = side.strip().upper()
    if side not in ("BUY", "SELL"):
        raise ValidationError(f"Side '{side}' is invalid. Must be 'BUY' or 'SELL'.")
    return side

def validate_order_type(order_type: str) -> str:
    """Uppercases. Must be one of 'MARKET', 'LIMIT', 'STOP_LIMIT'."""
    order_type = order_type.strip().upper()
    if order_type not in ("MARKET", "LIMIT", "STOP_LIMIT"):
        raise ValidationError(f"Order type '{order_type}' is invalid. Must be 'MARKET', 'LIMIT', or 'STOP_LIMIT'.")
    return order_type

def validate_quantity(quantity: float) -> float:
    """Must be > 0. Must not exceed 8 decimal places. Rejects NaN/inf."""
    if not math.isfinite(quantity):
        raise ValidationError(f"Quantity {quantity} must be a finite number.")
    if quantity <= 0:
        raise ValidationError(f"Quantity {quantity} must be strictly positive.")
    
    # Check decimal places
    str_qty = str(quantity)
    if '.' in str_qty:
        decimals = len(str_qty.split('.')[1])
        if decimals > 8:
            raise ValidationError(f"Quantity {quantity} exceeds maximum of 8 decimal places.")
            
    return quantity

def validate_price(price: float | None, order_type: str) -> float | None:
    """If order_type in ('LIMIT','STOP_LIMIT'): price is required and must be > 0.
    If order_type == 'MARKET': price must be None (reject if provided)."""
    if order_type in ("LIMIT", "STOP_LIMIT"):
        if price is None:
            raise ValidationError(f"Price is required for {order_type} orders.")
        if not math.isfinite(price) or price <= 0:
            raise ValidationError(f"Price must be a finite positive number for {order_type} orders.")
        return price
    elif order_type == "MARKET":
        if price is not None:
            raise ValidationError("Price must not be provided for MARKET orders.")
        return None
    return price

def validate_stop_price(stop_price: float | None, order_type: str) -> float | None:
    """Required and > 0 if order_type == 'STOP_LIMIT', else must be None."""
    if order_type == "STOP_LIMIT":
        if stop_price is None:
            raise ValidationError("Stop price is required for STOP_LIMIT orders.")
        if not math.isfinite(stop_price) or stop_price <= 0:
            raise ValidationError("Stop price must be a finite positive number for STOP_LIMIT orders.")
        return stop_price
    else:
        if stop_price is not None:
            raise ValidationError(f"Stop price must not be provided for {order_type} orders.")
        return None

def validate_time_in_force(tif: str | None, order_type: str) -> str | None:
    """Only relevant for LIMIT/STOP_LIMIT. Must be one of GTC, IOC, FOK.
    Returns None for MARKET orders regardless of input."""
    if order_type == "MARKET":
        return None
        
    tif = tif.strip().upper() if tif else "GTC"
    if tif not in ("GTC", "IOC", "FOK"):
        raise ValidationError(f"Time in force '{tif}' is invalid. Must be GTC, IOC, or FOK.")
    return tif

def validate_order_request(raw: dict[str, Any]) -> OrderRequest:
    """Orchestrates all of the above, returns a fully validated OrderRequest
    Pydantic model or raises ValidationError with all violations concatenated
    (validate all fields, don't fail fast on first error — collect and report
    all problems in one pass for a better UX)."""
    violations = []
    
    symbol = raw.get("symbol", "")
    try:
        symbol = validate_symbol(symbol)
    except ValidationError as e:
        violations.append(str(e))
        
    side = raw.get("side", "")
    try:
        side = validate_side(side)
    except ValidationError as e:
        violations.append(str(e))
        
    order_type = raw.get("type", "")
    try:
        order_type = validate_order_type(order_type)
    except ValidationError as e:
        violations.append(str(e))
        
    quantity = raw.get("quantity")
    if quantity is None:
        violations.append("Quantity is required.")
    else:
        try:
            quantity = validate_quantity(float(quantity))
        except (ValueError, TypeError):
            violations.append(f"Quantity must be a valid float.")
        except ValidationError as e:
            violations.append(str(e))
            
    price_val = raw.get("price")
    price = None
    if price_val is not None:
        try:
            price = float(price_val)
        except (ValueError, TypeError):
            violations.append("Price must be a valid float.")
            
    if order_type in ("MARKET", "LIMIT", "STOP_LIMIT"):
        try:
            price = validate_price(price, order_type)
        except ValidationError as e:
            violations.append(str(e))
            
    stop_price_val = raw.get("stop_price")
    stop_price = None
    if stop_price_val is not None:
        try:
            stop_price = float(stop_price_val)
        except (ValueError, TypeError):
            violations.append("Stop price must be a valid float.")
            
    if order_type in ("MARKET", "LIMIT", "STOP_LIMIT"):
        try:
            stop_price = validate_stop_price(stop_price, order_type)
        except ValidationError as e:
            violations.append(str(e))
            
    tif_val = raw.get("time_in_force")
    tif = None
    if order_type in ("MARKET", "LIMIT", "STOP_LIMIT"):
        try:
            tif = validate_time_in_force(tif_val, order_type)
        except ValidationError as e:
            violations.append(str(e))
            
    if violations:
        raise ValidationError("Input validation failed.", violations=violations)
        
    return OrderRequest(
        symbol=symbol,
        side=side,
        type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=tif
    )
