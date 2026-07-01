import hashlib
import hmac
import logging
import time
from urllib.parse import urlencode
import requests

from .config import Settings
from .exceptions import BinanceAPIError, NetworkError
from .models import OrderRequest

logger = logging.getLogger("trading_bot")

class BinanceFuturesClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = requests.Session()
        self.time_offset = 0
        try:
            server_time = self.get_server_time().get("serverTime")
            if server_time:
                local_time = int(time.time() * 1000)
                self.time_offset = server_time - local_time
                logger.info(f"Calculated time offset: {self.time_offset}ms")
        except Exception as e:
            logger.warning(f"Failed to fetch server time for offset: {e}")

    def _sign(self, params: dict) -> dict:
        """Adds timestamp + recvWindow, computes HMAC-SHA256 signature using
        api_secret, returns params dict with 'signature' appended."""
        params["timestamp"] = int(time.time() * 1000) + self.time_offset
        params["recvWindow"] = self.settings.recv_window
        
        query_string = urlencode(params)
        signature = hmac.new(
            self.settings.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        
        params["signature"] = signature
        return params

    def _headers(self) -> dict:
        """Returns {'X-MBX-APIKEY': api_key}."""
        return {"X-MBX-APIKEY": self.settings.api_key}

    def _redact_params(self, params: dict) -> dict:
        redacted = params.copy()
        if "signature" in redacted:
            redacted["signature"] = "***REDACTED***"
        return redacted

    def _request(self, method: str, path: str, params: dict, signed: bool = False) -> dict:
        """
        Core HTTP call.
        """
        url = f"{self.settings.base_url}{path}"
        
        if signed:
            params = self._sign(params)
            
        headers = self._headers()
        
        # Log request
        redacted_params = self._redact_params(params)
        logger.info(f"Request: {method} {path} | params: {redacted_params}")
        
        retries = 3
        backoffs = [0.5, 1.0, 2.0]
        
        for attempt in range(retries + 1):
            try:
                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    headers=headers,
                    timeout=self.settings.request_timeout_seconds
                )
                
                # Truncate response for logging if needed
                resp_text = response.text
                if len(resp_text) > 1000:
                    log_text = resp_text[:1000] + " ... [TRUNCATED]"
                else:
                    log_text = resp_text
                
                logger.info(f"Response: HTTP {response.status_code} | body: {log_text}")
                
                try:
                    data = response.json()
                except ValueError:
                    raise BinanceAPIError(
                        code=0,
                        msg=f"Failed to parse JSON response: {log_text}",
                        http_status=response.status_code
                    )
                
                if not response.ok:
                    code = data.get("code", 0)
                    msg = data.get("msg", "Unknown error")
                    raise BinanceAPIError(code=code, msg=msg, http_status=response.status_code)
                    
                return data
                
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if attempt < retries:
                    sleep_time = backoffs[attempt]
                    logger.warning(f"Network error '{e}'. Retrying in {sleep_time}s... (Attempt {attempt+1}/{retries})")
                    time.sleep(sleep_time)
                else:
                    raise NetworkError(f"Network failure after {retries} retries: {e}") from e

    def ping(self) -> dict:
        """GET /fapi/v1/ping — connectivity check, unsigned."""
        return self._request("GET", "/fapi/v1/ping", {}, signed=False)

    def get_server_time(self) -> dict:
        """GET /fapi/v1/time — unsigned."""
        return self._request("GET", "/fapi/v1/time", {}, signed=False)

    def place_order(self, order: OrderRequest) -> dict:
        """
        POST /fapi/v1/order — signed.
        """
        params = {
            "symbol": order.symbol,
            "side": order.side,
            # For STOP_LIMIT, Binance Futures order 'type' param value is 'STOP'.
            "type": "STOP" if order.type == "STOP_LIMIT" else order.type,
            "quantity": f"{order.quantity:.8f}".rstrip('0').rstrip('.'),
        }
        
        if order.price is not None:
            params["price"] = f"{order.price:.8f}".rstrip('0').rstrip('.')
            
        if order.stop_price is not None:
            params["stopPrice"] = f"{order.stop_price:.8f}".rstrip('0').rstrip('.')
            
        if order.time_in_force is not None:
            params["timeInForce"] = order.time_in_force
            
        return self._request("POST", "/fapi/v1/order", params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """GET /fapi/v1/order — signed."""
        params = {
            "symbol": symbol,
            "orderId": order_id
        }
        return self._request("GET", "/fapi/v1/order", params, signed=True)
