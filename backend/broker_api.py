import os
import alpaca_trade_api as tradeapi
import time
import threading
import logging
from tenacity import retry, stop_after_attempt, wait_fixed, RetryError


from news_service.alerting import send_email, send_telegram, alert_circuit_breaker


import hvac

logger = logging.getLogger("broker_api")

_alpaca_api = None
_alpaca_creds = None
_alpaca_lock = threading.Lock()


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


def _get_alpaca_creds():
    global _alpaca_creds
    with _alpaca_lock:
        if _alpaca_creds is None:
            try:
                key = get_secret_from_vault("alpaca", "ALPACA_API_KEY")
                secret = get_secret_from_vault("alpaca", "ALPACA_API_SECRET")
                base_url = os.environ["ALPACA_BASE_URL"]
            except Exception as e:
                logger.error(f"Failed to get Alpaca credentials from Vault: {e}")
                raise RuntimeError(
                    "Alpaca credentials must be loaded from Vault. Fallback to environment variables is not allowed."
                )
            if not key or not secret or not base_url:
                raise RuntimeError("Alpaca credentials must be set in Vault.")
            _alpaca_creds = (key, secret, base_url)
        return _alpaca_creds


def _get_alpaca_api():
    global _alpaca_api
    with _alpaca_lock:
        if _alpaca_api is None:
            key, secret, base_url = _get_alpaca_creds()
            _alpaca_api = tradeapi.REST(key, secret, base_url)
        return _alpaca_api


class CircuitBreaker:
    def __init__(self, max_failures=3, reset_timeout=60, service_name="Alpaca API"):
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


alpaca_cb = CircuitBreaker(max_failures=3, reset_timeout=60, service_name="Alpaca API")


@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def _get_account_with_retry():
    return _get_alpaca_api().get_account()


def submit_trade_order(
    symbol,
    qty,
    side,
    order_type="market",
    time_in_force="gtc",
    stop_loss=None,
    take_profit=None,
):
    api = _get_alpaca_api()
    order_args = dict(
        symbol=symbol, qty=qty, side=side, type=order_type, time_in_force=time_in_force
    )
    if stop_loss is not None or take_profit is not None:
        order_args["order_class"] = "oco"  # One-Cancels-Other for stop-loss/take-profit
        if stop_loss is not None:
            order_args["stop_loss"] = {"stop_price": stop_loss}
        if take_profit is not None:
            order_args["take_profit"] = {"limit_price": take_profit}
    try:
        order = api.submit_order(**order_args)
        logger.info(f"Order submitted: {order}")
        # Poll for order status and handle partial fills
        order_id = getattr(order, "id", None) or getattr(order, "order_id", None)
        status = getattr(order, "status", "unknown")
        filled_qty = getattr(order, "filled_qty", 0)
        avg_fill_price = getattr(order, "filled_avg_price", None)
        # Add commission tracking if available
        commission = getattr(order, "commission", 0)
        # Poll for fill confirmation (simplified)
        for _ in range(10):
            o = api.get_order(order_id)
            if o.status in ("filled", "partially_filled", "canceled", "rejected"):
                logger.info(f"Order status: {o.status}, filled: {o.filled_qty}")
                break
            time.sleep(1)
        return {
            "order_id": order_id,
            "status": status,
            "filled_qty": filled_qty,
            "avg_fill_price": avg_fill_price,
            "commission": commission,
        }
    except tradeapi.rest.APIError as e:
        logger.error(f"Alpaca API error: {e}")
        raise RuntimeError(f"Alpaca order failed: {e}")
    except Exception as e:
        logger.error(f"Order failed: {e}")
        raise RuntimeError(f"Alpaca order failed: {e}")


def get_account_analytics():
    try:
        account = alpaca_cb.call(_get_account_with_retry)
        return {
            "total_money": float(account.equity),
            "cash": float(account.cash),
            "buying_power": float(account.buying_power),
            "portfolio_value": float(account.portfolio_value),
            "total_profit": float(account.equity) - float(account.last_equity),
            "total_loss": float(account.last_equity) - float(account.equity)
            if float(account.equity) < float(account.last_equity)
            else 0,
            "net_difference": float(account.equity) - float(account.last_equity),
            "commission_paid": getattr(account, "commission", 0),
        }
    except RetryError as re:
        logger.error(f"Alpaca API retry failed: {re}")
        raise RuntimeError(f"Alpaca API retry failed: {re}")
    except Exception as e:
        logger.error(f"Account analytics failed: {e}")
        raise RuntimeError(f"Alpaca account analytics failed: {e}")
