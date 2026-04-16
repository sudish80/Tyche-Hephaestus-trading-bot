"""
C++ Algorithms Wrapper with Pure Python Fallback

This module provides high-performance C++ implementations of trading algorithms
with graceful fallback to pure Python/NumPy when C++ module is not available.

The caller should not know whether they're using C++ or Python -
this wrapper makes the implementation completely transparent.
"""
import numpy as np
from typing import Dict, List, Tuple, Union
import logging

logger = logging.getLogger(__name__)

_CPP_AVAILABLE = False

try:
    from backend import cpp_algorithms
    _CPP_AVAILABLE = True
    logger.info("C++ algorithms module loaded successfully")
except ImportError as e:
    logger.warning(f"C++ module not available, using NumPy fallback: {e}")
    cpp_algorithms = None


def _to_array(data: Union[List, np.ndarray], default: float = 0.0) -> np.ndarray:
    """Ensure data is a numpy array"""
    if isinstance(data, np.ndarray):
        return data
    if isinstance(data, list):
        return np.array(data)
    return np.array([default])


def _calculate_sma(values: Union[List, np.ndarray], period: int) -> float:
    """Calculate Simple Moving Average"""
    arr = _to_array(values)
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._calculate_sma(arr.tolist(), period)
        except Exception:
            pass
    
    if len(arr) < period:
        return arr[-1] if len(arr) > 0 else 0.0
    return float(np.mean(arr[-period:]))


def _calculate_ema(values: Union[List, np.ndarray], period: int) -> float:
    """Calculate Exponential Moving Average"""
    arr = _to_array(values)
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._calculate_ema(arr.tolist(), period)
        except Exception:
            pass
    
    if len(arr) < period:
        return arr[-1] if len(arr) > 0 else 0.0
    alpha = 2.0 / (period + 1)
    ema = arr[0]
    for val in arr[1:]:
        ema = alpha * val + (1 - alpha) * ema
    return float(ema)


def _find_local_extrema(values: Union[List, np.ndarray], lookback: int) -> Tuple[List[int], List[int]]:
    """Find local highs and lows"""
    arr = _to_array(values)
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._find_local_extrema(arr.tolist(), lookback)
        except Exception:
            pass
    
    highs = []
    lows = []
    for i in range(lookback, len(arr) - lookback):
        if all(arr[i] >= arr[i-j] for j in range(1, lookback+1)) and all(arr[i] >= arr[i+j] for j in range(1, lookback+1)):
            highs.append(i)
        if all(arr[i] <= arr[i-j] for j in range(1, lookback+1)) and all(arr[i] <= arr[i+j] for j in range(1, lookback+1)):
            lows.append(i)
    return highs, lows


def _calculate_atr(
    high: Union[List, np.ndarray],
    low: Union[List, np.ndarray],
    close: Union[List, np.ndarray],
    period: int
) -> float:
    """Calculate Average True Range"""
    high_arr = _to_array(high)
    low_arr = _to_array(low)
    close_arr = _to_array(close)
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._calculate_atr(
                high_arr.tolist(),
                low_arr.tolist(),
                close_arr.tolist(),
                period
            )
        except Exception:
            pass
    
    if len(high_arr) < period + 1:
        return 0.0
    
    tr = np.maximum(
        high_arr[1:] - low_arr[1:],
        np.maximum(
            np.abs(high_arr[1:] - close_arr[:-1]),
            np.abs(low_arr[1:] - close_arr[:-1])
        )
    )
    
    if len(tr) < period:
        return float(np.mean(tr))
    return float(np.mean(tr[-period:]))


def _calculate_vwap(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    volume: np.ndarray
) -> float:
    """Calculate Volume Weighted Average Price"""
    typical_price = (high + low + close) / 3.0
    return float(np.sum(typical_price * volume) / np.sum(volume)) if np.sum(volume) > 0 else 0.0


def _calculate_volume_profile(
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    volume: np.ndarray,
    bins: int = 10
) -> Tuple[float, float]:
    """Calculate Volume Profile"""
    if len(close) < bins:
        return close[-1] if len(close) > 0 else 0.0, 0.0
    
    price_range = (np.min(low), np.max(high))
    if price_range[0] == price_range[1]:
        return float(price_range[0]), 0.0
    
    bin_edges = np.linspace(price_range[0], price_range[1], bins + 1)
    bin_volumes = np.zeros(bins)
    
    for i in range(len(close)):
        bin_idx = int((close[i] - price_range[0]) / (price_range[1] - price_range[0]) * bins)
        bin_idx = min(max(bin_idx, 0), bins - 1)
        bin_volumes[bin_idx] += volume[i]
    
    poc_idx = np.argmax(bin_volumes)
    poc_price = (bin_edges[poc_idx] + bin_edges[poc_idx + 1]) / 2.0
    
    total_volume = np.sum(bin_volumes)
    cumsum = 0.0
    for i, v in enumerate(bin_volumes):
        cumsum += v / total_volume if total_volume > 0 else 0.0
        if cumsum >= 0.7:
            return float(poc_price), float((bin_edges[i] + bin_edges[i + 1]) / 2.0)
    
    return float(poc_price), 0.0


def support_resistance(data: Dict) -> str:
    """Identify support and resistance levels"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.support_resistance(
                close.tolist(),
                high.tolist(),
                low.tolist()
            )
        except Exception:
            pass
    
    if len(close) < 10:
        return 'hold'
    
    lookback = min(20, len(close))
    swing_high = float(np.max(high[-lookback:]))
    swing_low = float(np.min(low[-lookback:]))
    
    current = close[-1]
    
    if current < swing_low * 1.02:
        return 'buy'
    elif current > swing_high * 0.98:
        return 'sell'
    else:
        return 'hold'


def pivot_points(data: Dict) -> str:
    """Traditional Pivot Points"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.pivot_points(
                close.tolist(),
                high.tolist(),
                low.tolist()
            )
        except Exception:
            pass
    
    if len(high) < 2 or len(low) < 2:
        return 'hold'
    
    h, l, c = high[-2], low[-2], close[-2]
    pivot = (h + l + c) / 3.0
    r1 = 2 * pivot - l
    s1 = 2 * pivot - h
    r2 = pivot + (h - l)
    s2 = pivot - (h - l)
    
    current = close[-1]
    
    if current < s1:
        return 'buy'
    elif current > r1:
        return 'sell'
    elif current < s2:
        return 'buy'
    elif current > r2:
        return 'sell'
    elif current < s1:
        return 'buy'
    elif current > r1:
        return 'sell'
    else:
        return 'hold'


def fibonacci_retracement(data: Dict) -> str:
    """Fibonacci Retracement Levels"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.fibonacci_retracement(
                close.tolist(),
                high.tolist(),
                low.tolist()
            )
        except Exception:
            pass
    
    if len(high) < 2:
        return 'hold'
    
    lookback = min(20, len(high))
    swing_high = float(np.max(high[-lookback:]))
    swing_low = float(np.min(low[-lookback:]))
    
    diff = swing_high - swing_low
    current_price = close[-1]
    
    levels = {
        0.236: swing_low + diff * 0.236,
        0.382: swing_low + diff * 0.382,
        0.500: swing_low + diff * 0.500,
        0.618: swing_low + diff * 0.618,
        0.786: swing_low + diff * 0.786,
    }
    
    for level, level_price in levels.items():
        if abs(current_price - level_price) / current_price < 0.01:
            if level <= 0.618:
                return 'buy'
            else:
                return 'sell'
    
    if current_price > swing_high * 0.99:
        return 'sell'
    elif current_price < swing_low * 1.01:
        return 'buy'
    else:
        return 'hold'


def bollinger_bands(data: Dict, period: int = 20, num_std: float = 2.0) -> str:
    """Bollinger Bands"""
    close = _to_array(data.get('close', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.bollinger_bands(close.tolist(), period, num_std)
        except Exception:
            pass
    
    if len(close) < period:
        return 'hold'
    
    ma = float(np.mean(close[-period:]))
    std = float(np.std(close[-period:]))
    
    upper = ma + num_std * std
    lower = ma - num_std * std
    
    current = close[-1]
    
    if current < lower:
        return 'buy'
    elif current > upper:
        return 'sell'
    elif current > ma:
        return 'buy'
    else:
        return 'sell'


def rsi(data: Dict, period: int = 14) -> str:
    """Relative Strength Index"""
    close = _to_array(data.get('close', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.rsi(close.tolist(), period)
        except Exception:
            pass
    
    if len(close) < period + 1:
        return 'hold'
    
    deltas = np.diff(close)
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)
    
    avg_gain = float(np.mean(gains[-period:]))
    avg_loss = float(np.mean(losses[-period:]))
    
    if avg_loss == 0.0:
        return 'buy'
    
    rs = avg_gain / avg_loss
    rsi_val = 100.0 - (100.0 / (1.0 + rs))
    
    if rsi_val < 30.0:
        return 'buy'
    elif rsi_val > 70.0:
        return 'sell'
    else:
        return 'hold'


def macd(data: Dict, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9) -> str:
    """MACD (Moving Average Convergence Divergence)"""
    close = _to_array(data.get('close', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.macd(close.tolist(), fast_period, slow_period, signal_period)
        except Exception:
            pass
    
    if len(close) < slow_period:
        return 'hold'
    
    ema_fast = _calculate_ema(close, fast_period)
    ema_slow = _calculate_ema(close, slow_period)
    
    macd_line = ema_fast - ema_slow
    
    if macd_line > 0:
        return 'buy'
    elif macd_line < 0:
        return 'sell'
    else:
        return 'hold'


def stochastic(data: Dict, period: int = 14, smooth_k: int = 3, smooth_d: int = 3) -> str:
    """Stochastic Oscillator"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if _CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.stochastic(
                close.tolist(),
                high.tolist(),
                low.tolist(),
                period,
                smooth_k,
                smooth_d
            )
        except Exception:
            pass
    
    if len(close) < period:
        return 'hold'
    
    lookback = min(period, len(close))
    recent_close = close[-lookback:]
    recent_high = high[-lookback:]
    recent_low = low[-lookback:]
    
    highest_high = float(np.max(recent_high))
    lowest_low = float(np.min(recent_low))
    
    if highest_high == lowest_low:
        return 'hold'
    
    k_percent = 100.0 * (close[-1] - lowest_low) / (highest_high - lowest_low)
    
    if k_percent < 20.0:
        return 'buy'
    elif k_percent > 80.0:
        return 'sell'
    else:
        return 'hold'