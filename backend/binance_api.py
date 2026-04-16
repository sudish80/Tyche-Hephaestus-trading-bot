import os
from binance.client import Client
import time
import threading
import logging
from tenacity import retry, stop_after_attempt, wait_fixed, RetryError


from news_service.alerting import send_email, send_telegram, alert_circuit_breaker


import hvac

logger = logging.getLogger("binance_api")

_binance_client = None
_binance_creds = None
_binance_lock = threading.Lock()


def get_secret_from_vault(secret_path, key):
    vault_url = os.environ["VAULT_ADDR"] if "VAULT_ADDR" in os.environ else None
    vault_token = os.environ["VAULT_TOKEN"] if "VAULT_TOKEN" in os.environ else None
    if not vault_url or not vault_token:
        raise RuntimeError("Vault address and token must be set in environment.")
    client = hvac.Client(url=vault_url, token=vault_token)
    try:
        secret = client.secrets.kv.v2.read_secret_version(path=secret_path)
        if key not in secret["data"]["data"]:
            raise RuntimeError(f"Key {key} not found in Vault secret {secret_path}")
        return secret["data"]["data"][key]
    except hvac.exceptions.VaultError as e:
        logger.error(f"Vault error: {e}")
        raise


def _get_binance_creds():
    global _binance_creds
    with _binance_lock:
        if _binance_creds is None:
            try:
                key = get_secret_from_vault("binance", "BINANCE_API_KEY")
                secret = get_secret_from_vault("binance", "BINANCE_API_SECRET")
            except Exception as e:
                logger.error(f"Failed to get Binance credentials from Vault: {e}")
                key = os.environ["BINANCE_API_KEY"]
                secret = os.environ["BINANCE_API_SECRET"]
            if not key or not secret:
                raise RuntimeError(
                    "Binance credentials must be set in environment or Vault."
                )
            _binance_creds = (key, secret)
        return _binance_creds


def _get_binance_client():
    global _binance_client
    with _binance_lock:
        if _binance_client is None:
            key, secret = _get_binance_creds()
            _binance_client = Client(key, secret)
        return _binance_client


# Simple circuit breaker
class CircuitBreaker:
    def __init__(self, max_failures=3, reset_timeout=60, service_name="Binance API"):
        self.max_failures = max_failures
        self.reset_timeout = reset_timeout
        self.failures = 0
        self.last_failure = 0
        self.open = False
        self.service_name = service_name
        self.lock = threading.Lock()

    def call(self, func, *args, **kwargs):
        # Check if circuit is open (quick check with lock)
        with self.lock:
            if self.open and (time.time() - self.last_failure < self.reset_timeout):
                alert_circuit_breaker(self.service_name, "Breaker open")
                raise Exception(f"{self.service_name} circuit breaker open")
        # Make the actual call outside the lock to avoid blocking
        try:
            result = func(*args, **kwargs)
            with self.lock:
                self.failures = 0
                self.open = False
            return result
        except Exception as e:
            with self.lock:
                self.failures += 1
                self.last_failure = time.time()
                if self.failures >= self.max_failures:
                    self.open = True
                    alert_circuit_breaker(self.service_name, str(e))
            raise


binance_cb = CircuitBreaker(
    max_failures=3, reset_timeout=60, service_name="Binance API"
)


@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def _get_account_with_retry():
    return _get_binance_client().get_account()


def submit_binance_order(
    symbol, qty, side, order_type="MARKET", stop_loss=None, take_profit=None
):
    client = _get_binance_client()
    try:
        if stop_loss is not None and take_profit is not None:
            # Use OCO order for stop-loss and take-profit with correct listParams
            order = client.create_oco_order(
                symbol=symbol,
                side=side.upper(),
                quantity=qty,
                price=str(take_profit),  # take-profit price
                stopPrice=str(stop_loss),  # stop-loss trigger price
                stopLimitPrice=str(stop_loss),  # stop-loss limit price
                stopLimitTimeInForce="GTC",
            )
        else:
            order = client.create_order(
                symbol=symbol, side=side.upper(), type=order_type, quantity=qty
            )
        logger.info(f"Binance order submitted: {order}")
        # Track order state, commission, and partial fills
        order_id = order.get("orderId") or order.get("order_id")
        status = order.get("status", "unknown")
        filled_qty = order.get("executedQty", 0)
        avg_fill_price = order.get("avgFillPrice", None)
        commission = 0
        fills = order.get("fills", [])
        if fills:
            commission = sum(float(f.get("commission", 0)) for f in fills)
        return {
            "order_id": order_id,
            "status": status,
            "filled_qty": filled_qty,
            "avg_fill_price": avg_fill_price,
            "commission": commission,
            "partial_fills": fills,
        }
    except Exception as e:
        logger.error(f"Binance order failed: {e}")
        raise RuntimeError(f"Binance order failed: {e}")


def get_binance_account_analytics():
    try:
        info = binance_cb.call(_get_account_with_retry)
        balances = info.get("balances", [])
        total_usd = sum(
            float(b["free"]) + float(b["locked"])
            for b in balances
            if b["asset"] == "USDT"
        )
        commission_paid = float(info.get("takerCommission", 0))
        # Try to get realized and unrealized PnL if available
        total_profit = float(info.get("totalUnrealizedProfit", 0))
        # Realized PnL is not always available; set to 0 if missing
        total_loss = (
            float(info.get("totalRealizedProfit", 0))
            if "totalRealizedProfit" in info
            else 0
        )
        net_difference = total_profit + total_loss
        return {
            "total_money": total_usd,
            "total_profit": total_profit,
            "total_loss": total_loss,
            "net_difference": net_difference,
            "commission_paid": commission_paid,
        }
    except RetryError as re:
        logger.error(f"Binance API retry failed: {re}")
        raise RuntimeError(f"Binance API retry failed: {re}")
    except Exception as e:
        logger.error(f"Binance account analytics failed: {e}")
        raise RuntimeError(f"Binance account analytics failed: {e}")
