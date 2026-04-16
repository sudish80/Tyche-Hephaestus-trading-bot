import os
import threading
import uuid
from datetime import datetime

_lock = threading.Lock()
_cash = float(os.getenv("PAPER_STARTING_CASH", "100000"))
_positions = {}
_orders = []


def _to_float(value, default):
    try:
        return float(value)
    except Exception:
        return float(default)


def _mark_price(symbol, fallback=100.0):
    env_key = f"PAPER_PRICE_{symbol.upper().replace('-', '_').replace('/', '_')}"
    return _to_float(os.getenv(env_key), fallback)


def submit_paper_order(symbol, qty, side, order_type="market", time_in_force="gtc", stop_loss=None, take_profit=None):
    global _cash
    if not symbol or not isinstance(symbol, str):
        raise ValueError("symbol must be a non-empty string")
    if side not in {"buy", "sell"}:
        raise ValueError("side must be 'buy' or 'sell'")
    if qty <= 0:
        raise ValueError("qty must be positive")

    price = _mark_price(symbol)
    notional = price * float(qty)

    with _lock:
        position = float(_positions.get(symbol, 0.0))
        if side == "buy":
            if _cash < notional:
                raise RuntimeError("Insufficient paper cash")
            _cash -= notional
            position += float(qty)
        else:
            if position < float(qty):
                raise RuntimeError("Insufficient paper position")
            _cash += notional
            position -= float(qty)

        _positions[symbol] = position
        order = {
            "order_id": f"paper-{uuid.uuid4().hex[:12]}",
            "status": "filled",
            "filled_qty": float(qty),
            "avg_fill_price": price,
            "commission": 0.0,
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "time_in_force": time_in_force,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        _orders.append(order)
        return order


def get_paper_account_analytics():
    with _lock:
        positions_value = sum(_mark_price(sym) * qty for sym, qty in _positions.items() if qty > 0)
        equity = _cash + positions_value
        return {
            "total_money": equity,
            "cash": _cash,
            "buying_power": _cash,
            "portfolio_value": equity,
            "total_profit": 0.0,
            "total_loss": 0.0,
            "net_difference": 0.0,
            "commission_paid": 0.0,
            "positions": [
                {"symbol": sym, "qty": qty, "market_price": _mark_price(sym), "market_value": _mark_price(sym) * qty}
                for sym, qty in _positions.items() if qty > 0
            ],
            "recent_orders": _orders[-20:],
        }
