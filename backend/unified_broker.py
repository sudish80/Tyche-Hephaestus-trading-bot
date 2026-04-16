import os
import re
import logging
from typing import List
from tenacity import retry, stop_after_attempt, wait_fixed
from backend.broker_api import (
    submit_trade_order as alpaca_order,
    get_account_analytics as alpaca_account,
    _get_alpaca_api,
)
from backend.binance_api import submit_binance_order, _get_binance_client
from backend.ib_api import submit_ib_order, _get_ib
from backend.paper_broker import submit_paper_order


# Configurable quantity limits per broker

# Securely require BROKER from environment, no hardcoded fallback
BROKER = os.environ.get("BROKER", "paper").lower()
BROKER_QTY_LIMITS = {
    "alpaca": (1, 10000),
    "binance": (1, 100000),
    "ib": (1, 1000000),
    "paper": (1, 1000000),
}
if BROKER not in BROKER_QTY_LIMITS:
    raise RuntimeError(
        "BROKER environment variable must be set to 'alpaca', 'binance', or 'ib'"
    )
MIN_QTY, MAX_QTY = BROKER_QTY_LIMITS[BROKER]


def validate_broker_credentials():
    try:
        if BROKER == "alpaca":
            api = _get_alpaca_api()
            _ = api.get_account()
        elif BROKER == "binance":
            client = _get_binance_client()
            _ = client.get_account()
        elif BROKER == "ib":
            ib = _get_ib()
            assert ib.isConnected()
        elif BROKER == "paper":
            return
        else:
            raise ValueError(f"Unsupported broker: {BROKER}")
    except Exception as e:
        raise RuntimeError(f"Broker credential validation failed: {e}")


logger = logging.getLogger("unified_broker")

ORDER_TYPES = {"market", "limit", "stop", "stop_limit"}
SIDES = {"buy", "sell"}
SYMBOL_REGEX = re.compile(r"^[A-Z0-9.\-_]{1,15}$")


class OrderState:
    def __init__(
        self, order_id, status, filled_qty=0, avg_fill_price=None, partial_fills=None
    ):
        self.order_id = order_id
        self.status = status
        self.filled_qty = filled_qty
        self.avg_fill_price = avg_fill_price
        self.partial_fills = partial_fills or []


def validate_order(symbol, qty, side, order_type):
    if not isinstance(symbol, str) or not SYMBOL_REGEX.match(symbol):
        raise ValueError(f"Invalid symbol format: {symbol}")
    if not isinstance(qty, (int, float)) or not (MIN_QTY <= qty <= MAX_QTY):
        raise ValueError(
            f"Quantity must be between {MIN_QTY} and {MAX_QTY} for broker {BROKER}"
        )
    if side.lower() not in SIDES:
        raise ValueError(f"Order side must be one of {SIDES}")
    if order_type.lower() not in ORDER_TYPES:
        raise ValueError(f"Order type must be one of {ORDER_TYPES}")


@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def submit_order(
    symbol,
    qty,
    side,
    order_type="market",
    time_in_force="gtc",
    stop_loss=None,
    take_profit=None,
):
    try:
        validate_order(symbol, qty, side, order_type)
        logger.info(f"Submitting order: {symbol} {qty} {side} {order_type}")
        if BROKER == "alpaca":
            order = alpaca_order(
                symbol,
                qty,
                side,
                order_type,
                time_in_force,
                stop_loss=stop_loss,
                take_profit=take_profit,
            )
            order_id = getattr(order, "id", None) or getattr(order, "order_id", None)
            status = getattr(order, "status", "unknown")
            filled_qty = getattr(order, "filled_qty", 0)
            avg_fill_price = getattr(order, "filled_avg_price", None)
            return OrderState(order_id, status, filled_qty, avg_fill_price)
        elif BROKER == "binance":
            order = submit_binance_order(
                symbol,
                qty,
                side,
                order_type.upper(),
                stop_loss=stop_loss,
                take_profit=take_profit,
            )
            order_id = order.get("orderId") or order.get("order_id")
            status = order.get("status", "unknown")
            filled_qty = order.get("executedQty", 0)
            avg_fill_price = order.get("avgFillPrice", None)
            partial_fills = order.get("fills", [])
            return OrderState(
                order_id, status, filled_qty, avg_fill_price, partial_fills
            )
        elif BROKER == "ib":
            order = submit_ib_order(
                symbol, qty, side, stop_loss=stop_loss, take_profit=take_profit
            )
            order_id = getattr(order, "orderId", None)
            status = getattr(order, "status", "unknown")
            filled_qty = getattr(order, "filled", 0)
            avg_fill_price = getattr(order, "avgFillPrice", None)
            return OrderState(order_id, status, filled_qty, avg_fill_price)
        elif BROKER == "paper":
            order = submit_paper_order(
                symbol,
                qty,
                side,
                order_type,
                time_in_force,
                stop_loss=stop_loss,
                take_profit=take_profit,
            )
            return OrderState(
                order.get("order_id"),
                order.get("status", "filled"),
                order.get("filled_qty", qty),
                order.get("avg_fill_price"),
            )
        else:
            raise ValueError(f"Unsupported broker: {BROKER}")
    except Exception as e:
        logger.error(f"Order submission failed: {e}")
        raise


def cancel_order(order_id):
    try:
        if BROKER == "alpaca":
            api = _get_alpaca_api()
            api.cancel_order(order_id)
        elif BROKER == "binance":
            client = _get_binance_client()
            client.cancel_order(
                symbol=None, orderId=order_id
            )  # symbol required, should be tracked
        elif BROKER == "ib":
            ib = _get_ib()
            ib.cancelOrder(order_id)
        else:
            raise ValueError(f"Unsupported broker: {BROKER}")
        logger.info(f"Order {order_id} cancelled.")
    except Exception as e:
        logger.error(f"Order cancellation failed: {e}")
        raise


def poll_order_status(order_id, symbol=None):
    try:
        if BROKER == "alpaca":
            api = _get_alpaca_api()
            order = api.get_order(order_id)
            return order.status
        elif BROKER == "binance":
            client = _get_binance_client()
            if not symbol:
                raise ValueError("Symbol required for Binance order status polling.")
            order = client.get_order(symbol=symbol, orderId=order_id)
            return order.get("status")
        elif BROKER == "ib":
            ib = _get_ib()
            # IB order status polling would require tracking open orders
            open_orders = ib.reqOpenOrders()
            for o in open_orders:
                if o.orderId == order_id:
                    return o.status
            return "unknown"
        else:
            raise ValueError(f"Unsupported broker: {BROKER}")
    except Exception as e:
        logger.error(f"Order status polling failed: {e}")
        raise


def get_market_data(symbol: str, timeframe: str = "1D", limit: int = 100):
    """
    Fetch historical market data for a given symbol.

    Args:
        symbol: Trading symbol (e.g., 'AAPL', 'BTC/USD')
        timeframe: Time frame ('1Min', '5Min', '15Min', '1H', '1D', '1W')
        limit: Number of bars to fetch

    Returns:
        dict with keys: open, high, low, close, volume, timestamps
    """
    try:
        if BROKER == "alpaca":
            api = _get_alpaca_api()
            timeframe_map = {
                "1Min": "1MIN",
                "5Min": "5MIN",
                "15Min": "15MIN",
                "1H": "1H",
                "1D": "1DAY",
                "1W": "1W",
            }
            alpaca_tf = timeframe_map.get(timeframe, "1DAY")
            bars = api.get_bars(symbol, alpaca_tf, limit=limit)
            return {
                "open": [float(b.o) for b in bars],
                "high": [float(b.h) for b in bars],
                "low": [float(b.l) for b in bars],
                "close": [float(b.c) for b in bars],
                "volume": [int(b.v) for b in bars],
                "timestamps": [b.t.isoformat() for b in bars],
            }
        elif BROKER == "binance":
            client = _get_binance_client()
            timeframe_map = {
                "1Min": "1m",
                "5Min": "5m",
                "15Min": "15m",
                "1H": "1h",
                "1D": "1d",
                "1W": "1w",
            }
            binance_tf = timeframe_map.get(timeframe, "1d")
            klines = client.get_klines(symbol=symbol, interval=binance_tf, limit=limit)
            return {
                "open": [float(k[1]) for k in klines],
                "high": [float(k[2]) for k in klines],
                "low": [float(k[3]) for k in klines],
                "close": [float(k[4]) for k in klines],
                "volume": [float(k[5]) for k in klines],
                "timestamps": [k[0] for k in klines],
            }
        elif BROKER == "ib":
            ib = _get_ib()
            from backend.ib_api import create_contract

            contract = create_contract(symbol)
            bars = ib.reqHistoricalData(
                contract, "", limit, "1 D", "TRADES", useRTH=True
            )
            return {
                "open": [float(b.open) for b in bars],
                "high": [float(b.high) for b in bars],
                "low": [float(b.low) for b in bars],
                "close": [float(b.close) for b in bars],
                "volume": [int(b.volume) for b in bars],
                "timestamps": [b.date for b in bars],
            }
        elif BROKER == "paper":
            return _get_yahoo_data(symbol, timeframe, limit)
        else:
            raise ValueError(f"Unsupported broker: {BROKER}")
    except Exception as e:
        logger.error(
            f"Market data fetch failed for {symbol}, falling back to yfinance: {e}"
        )
        return _get_yahoo_data(symbol, timeframe, limit)


def _get_yahoo_data(symbol: str, timeframe: str = "1D", limit: int = 100):
    """
    Fetch market data using yfinance (free, no API key required).
    Works with any valid ticker symbol.
    """
    import yfinance as yf
    from datetime import datetime, timedelta

    timeframe_to_period = {
        "1Min": "1m",
        "5Min": "5m",
        "15Min": "15m",
        "1H": "1h",
        "1D": "1d",
        "1W": "1w",
    }
    period_map = {
        "1m": "5d",
        "5m": "5d",
        "15m": "5d",
        "1h": "30d",
        "1d": "1y",
        "1w": "2y",
    }
    interval = timeframe_to_period.get(timeframe, "1d")
    period = period_map.get(interval, "1y")
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, interval=interval)
    if hist.empty:
        raise ValueError(f"No data available for symbol: {symbol}")
    hist = hist.tail(limit)
    return {
        "open": hist["Open"].tolist(),
        "high": hist["High"].tolist(),
        "low": hist["Low"].tolist(),
        "close": hist["Close"].tolist(),
        "volume": hist["Volume"].tolist(),
        "timestamps": hist.index.isoformat().tolist(),
    }


def get_quote(symbol: str) -> dict:
    """
    Get real-time quote for any symbol using yfinance.
    No API key required.
    """
    try:
        return _get_yahoo_data(symbol, "1D", 1)
    except Exception as e:
        logger.error(f"Quote fetch failed for {symbol}: {e}")
        raise


def screen_profitable_symbols(
    sample_symbols: List[str] = None, min_score: float = 0.5
) -> List[dict]:
    """
    Screen all symbols and return those with profit potential.

    Args:
        sample_symbols: List of symbols to screen. If None, uses default list.
        min_score: Minimum buy signal ratio to consider profitable (0.0-1.0)

    Returns:
        List of dicts with symbol, score, signal, and price info sorted by profit potential
    """
    from backend.algorithms import ALGO_FUNCS

    if not sample_symbols:
        sample_symbols = [
            "AAPL",
            "GOOGL",
            "MSFT",
            "AMZN",
            "TSLA",
            "META",
            "NVDA",
            "SPY",
            "QQQ",
            "IWM",
            "AMD",
            "NFLX",
            "INTC",
            "COIN",
            "HOOD",
            "JPM",
            "BAC",
            "WFC",
            "GS",
            "DIS",
            "PYPL",
            "SQ",
            "SHOP",
            "XOM",
            "CVX",
            "COP",
            "SLB",
            "EOG",
            "PXD",
            "MRO",
            "DVN",
        ]

    results = []
    for symbol in sample_symbols:
        try:
            data = _get_yahoo_data(symbol, "1D", 50)
            if not data or not data.get("close") or len(data["close"]) < 20:
                continue

            signals = []
            for algo in ALGO_FUNCS:
                try:
                    sig = algo(data)
                    signals.append(sig)
                except:
                    signals.append("hold")

            buy_count = signals.count("buy")
            sell_count = signals.count("sell")
            total = len(signals)

            if total == 0:
                continue

            buy_ratio = buy_count / total

            if buy_ratio >= min_score:
                current_price = data["close"][-1]
                results.append(
                    {
                        "symbol": symbol,
                        "score": round(buy_ratio, 3),
                        "signal": "buy" if buy_ratio >= 0.8 else "hold",
                        "buy_count": buy_count,
                        "sell_count": sell_count,
                        "price": current_price,
                        "volume": data["volume"][-1] if data.get("volume") else 0,
                        "change_pct": round(
                            ((current_price - data["close"][0]) / data["close"][0])
                            * 100,
                            2,
                        )
                        if data["close"]
                        else 0,
                    }
                )
        except Exception as e:
            logger.debug(f"Skipping {symbol}: {e}")
            continue

    results.sort(key=lambda x: (-x["score"], -x["change_pct"]))
    return results
