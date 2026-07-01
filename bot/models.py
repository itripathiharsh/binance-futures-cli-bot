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
