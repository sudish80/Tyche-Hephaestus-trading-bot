import os
from ib_insync import IB, Stock, MarketOrder, BracketOrder
import time
import threading
import logging
from tenacity import retry, stop_after_attempt, wait_fixed, RetryError
import hvac

logger = logging.getLogger("ib_api")

_ib = None
_ib_creds = None
_ib_lock = threading.Lock()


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


def _get_ib_creds():
    global _ib_creds
    with _ib_lock:
        if _ib_creds is None:
            try:
                host = get_secret_from_vault("ib", "IB_HOST")
                port = int(get_secret_from_vault("ib", "IB_PORT"))
                client_id = int(get_secret_from_vault("ib", "IB_CLIENT_ID"))
            except Exception as e:
                logger.error(f"Failed to get IB credentials from Vault: {e}")
                host = os.environ["IB_HOST"]
                port = int(os.environ["IB_PORT"])
                client_id = int(os.environ["IB_CLIENT_ID"])
            if not host or not port or not client_id:
                raise RuntimeError(
                    "IB credentials must be set in environment or Vault."
                )
            _ib_creds = (host, port, client_id)
        return _ib_creds


@retry(stop=stop_after_attempt(5), wait=wait_fixed(2))
def _connect_ib():
    ib = IB()
    host, port, client_id = _get_ib_creds()
    if not ib.isConnected():
        ib.connect(host, port, clientId=client_id, timeout=10)
    return ib


def _get_ib():
    global _ib
    with _ib_lock:
        if _ib is None:
            _ib = _connect_ib()
        return _ib


from news_service.alerting import send_email, send_telegram, alert_circuit_breaker


# Simple circuit breaker
class CircuitBreaker:
    def __init__(self, max_failures=3, reset_timeout=60, service_name="IB API"):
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


ib_cb = CircuitBreaker(max_failures=3, reset_timeout=60, service_name="IB API")


def create_contract(symbol: str):
    if not symbol or not isinstance(symbol, str):
        raise ValueError("symbol must be a non-empty string")
    return Stock(symbol, "SMART", "USD")


@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def _get_account_summary_with_retry():
    return _get_ib().reqAccountSummary()


def submit_ib_order(symbol, qty, side, stop_loss=None, take_profit=None):
    ib = _get_ib()
    contract = Stock(symbol, "SMART", "USD")
    try:
        if stop_loss is not None or take_profit is not None:
            # Use bracket order for stop-loss/take-profit
            price = ib.reqMktData(contract, "", False, False).last
            bracket = BracketOrder(
                side.capitalize(),
                qty,
                price,
                takeProfitPrice=take_profit if take_profit is not None else None,
                stopLossPrice=stop_loss if stop_loss is not None else None,
            )
            order_ids = []
            for o in bracket:
                trade = ib.placeOrder(contract, o)
                order_ids.append(trade.order.orderId)
            logger.info(f"IB bracket order submitted: {order_ids}")
            # Poll for order status
            for oid in order_ids:
                for _ in range(10):
                    o = ib.reqOpenOrders()
                    if any(
                        order.orderId == oid
                        and order.status
                        in ("Filled", "PartiallyFilled", "Cancelled", "Inactive")
                        for order in o
                    ):
                        break
                    time.sleep(1)
            return {"order_ids": order_ids, "status": "bracket_submitted"}
        else:
            order = MarketOrder(side.capitalize(), qty)
            trade = ib.placeOrder(contract, order)
            logger.info(f"IB order submitted: {trade.order.orderId}")
            # Poll for order status
            for _ in range(10):
                o = ib.reqOpenOrders()
                if any(
                    order.orderId == trade.order.orderId
                    and order.status
                    in ("Filled", "PartiallyFilled", "Cancelled", "Inactive")
                    for order in o
                ):
                    break
                time.sleep(1)
            return {"order_id": trade.order.orderId, "status": trade.order.status}
    except Exception as e:
        logger.error(f"IB order failed: {e}")
        raise RuntimeError(f"IB order failed: {e}")


def get_ib_account_analytics():
    try:
        account_summary = ib_cb.call(_get_account_summary_with_retry)
        total_money = float(account_summary.get("TotalCashValue", 0))
        total_profit = float(account_summary.get("UnrealizedPnL", 0))
        # Use RealizedPnL if available, else 0
        total_loss = (
            float(account_summary.get("RealizedPnL", 0))
            if "RealizedPnL" in account_summary
            else 0
        )
        net_difference = total_profit + total_loss
        commission_paid = float(account_summary.get("Commission", 0))
        return {
            "total_money": total_money,
            "total_profit": total_profit,
            "total_loss": total_loss,
            "net_difference": net_difference,
            "commission_paid": commission_paid,
        }
    except RetryError as re:
        logger.error(f"IB API retry failed: {re}")
        raise RuntimeError(f"IB API retry failed: {re}")
    except Exception as e:
        logger.error(f"IB account analytics failed: {e}")
        raise RuntimeError(f"IB account analytics failed: {e}")
