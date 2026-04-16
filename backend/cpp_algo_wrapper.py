"""
C++ Algorithm Wrapper with NumPy Fallback

This module provides high-performance C++ implementations of trading algorithms
with graceful fallback to NumPy when C++ module is not available.
"""
import numpy as np
from typing import Dict, List, Tuple, Union
import logging

logger = logging.getLogger(__name__)

CPP_AVAILABLE = False

try:
    from backend import cpp_algorithms
    CPP_AVAILABLE = True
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
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    
    if CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._calculate_atr(
                high_arr.tolist(),
                low_arr.tolist(),
                close_arr.tolist(),
                period
            )
        except Exception:
            pass
    
    if len(high_arr) < 2:
        return 0.0
    
    tr = np.zeros(len(close_arr) - 1)
    for i in range(1, len(close_arr)):
        high_low = high_arr[i] - low_arr[i]
        high_prev = abs(high_arr[i] - close_arr[i-1])
        low_prev = abs(low_arr[i] - close_arr[i-1])
        tr[i-1] = max(high_low, high_prev, low_prev)
    
    if len(tr) < period:
        return 0.0
    return float(np.mean(tr[-period:]))


def _calculate_vwap(
    high: Union[List, np.ndarray],
    low: Union[List, np.ndarray],
    close: Union[List, np.ndarray],
    volume: Union[List, np.ndarray]
) -> float:
    """Calculate Volume Weighted Average Price"""
    high_arr = _to_array(high)
    low_arr = _to_array(low)
    close_arr = _to_array(close)
    volume_arr = _to_array(volume)
    
    if CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms._calculate_vwap(
                high_arr.tolist(),
                low_arr.tolist(),
                close_arr.tolist(),
                volume_arr.tolist()
            )
        except Exception:
            pass
    
    if len(high_arr) != len(low_arr):
        return 0.0
    
    typical_price = (high_arr + low_arr + close_arr) / 3.0
    sum_pv = np.sum(typical_price * volume_arr)
    sum_vol = np.sum(volume_arr)
    
    return float(sum_pv / sum_vol) if sum_vol > 0 else 0.0


def _calculate_volume_profile(
    close: Union[List, np.ndarray],
    high: Union[List, np.ndarray],
    low: Union[List, np.ndarray],
    volume: Union[List, np.ndarray],
    num_bins: int = 10
) -> Tuple[float, np.ndarray]:
    """Calculate Volume Profile and return POC price"""
    close_arr = _to_array(close)
    high_arr = _to_array(high)
    low_arr = _to_array(low)
    volume_arr = _to_array(volume)
    
    if CPP_AVAILABLE and cpp_algorithms:
        try:
            poc, profile = cpp_algorithms._calculate_volume_profile(
                close_arr.tolist(),
                high_arr.tolist(),
                low_arr.tolist(),
                volume_arr.tolist(),
                num_bins
            )
            return poc, np.array(profile)
        except Exception:
            pass
    
    min_price = float(np.min(low_arr))
    max_price = float(np.max(high_arr))
    price_range = max_price - min_price
    
    if price_range == 0.0:
        return min_price, np.zeros(num_bins)
    
    bin_size = price_range / num_bins
    volume_profile = np.zeros(num_bins)
    
    for i in range(len(close_arr)):
        bin_idx = int((close_arr[i] - min_price) / bin_size)
        bin_idx = max(0, min(bin_idx, num_bins - 1))
        volume_profile[bin_idx] += volume_arr[i]
    
    poc_idx = np.argmax(volume_profile)
    poc_price = min_price + bin_size * (poc_idx + 0.5)
    
    return float(poc_price), volume_profile


def support_resistance(data: Dict) -> str:
    """Support and Resistance indicator"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    
    highs, lows = _find_local_extrema(high, 3)
    
    if len(lows) < 2 or len(highs) < 2:
        return 'hold'
    
    recent_support = low[lows[-1]]
    recent_resistance = high[highs[-1]]
    current_price = close[-1]
    
    dist_to_support = (current_price - recent_support) / current_price
    dist_to_resistance = (recent_resistance - current_price) / current_price
    
    if dist_to_support < 0.02:
        return 'buy'
    elif dist_to_resistance < 0.02:
        return 'sell'
    elif dist_to_support < dist_to_resistance:
        return 'buy'
    else:
        return 'sell'


def pivot_points(data: Dict) -> str:
    """Standard Pivot Points"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if CPP_AVAILABLE and cpp_algorithms:
        try:
            return cpp_algorithms.pivot_points(
                high.tolist(),
                low.tolist(),
                close.tolist()
            )
        except Exception:
            pass
    
    if len(high) < 2:
        return 'hold'
    
    h, l, c = high[-2], low[-2], close[-2]
    
    pivot = (h + l + c) / 3.0
    r1 = 2 * pivot - l
    s1 = 2 * pivot - h
    r2 = pivot + (h - l)
    s2 = pivot - (h - l)
    
    current_close = close[-1]
    
    if current_close > r2:
        return 'buy'
    elif current_close < s2:
        return 'sell'
    elif current_close > r1:
        return 'buy'
    elif current_close < s1:
        return 'sell'
    else:
        return 'hold'


def fibonacci_retracement(data: Dict) -> str:
    """Fibonacci Retracement Levels"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    
    if CPP_AVAILABLE and cpp_algorithms:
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


def volume_profile_vpvr(data: Dict) -> str:
    """Volume Profile Visible Range"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    volume = _to_array(data.get('volume', [1]))
    
    poc_price, _ = _calculate_volume_profile(close, high, low, volume, 10)
    current = close[-1]
    
    if current < poc_price * 0.98:
        return 'buy'
    elif current > poc_price * 1.02:
        return 'sell'
    else:
        return 'hold'


def anchored_vwap(data: Dict) -> str:
    """Anchored VWAP"""
    close = _to_array(data.get('close', []))
    high = _to_array(data.get('high', []))
    low = _to_array(data.get('low', []))
    volume = _to_array(data.get('volume', [1]))
    
    vwap = _calculate_vwap(high, low, close, volume)
    current = close[-1]
    
    if current > vwap * 1.005:
        return 'buy'
    elif current < vwap * 0.995:
        return 'sell'
    else:
        return 'hold'


def bollinger_bands(data: Dict, period: int = 20, num_std: float = 2.0) -> str:
    """Bollinger Bands"""
    close = _to_array(data.get('close', []))
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    
    if CPP_AVAILABLE and cpp_algorithms:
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
    """MACD"""
    close = _to_array(data.get('close', []))
    
    if CPP_AVAILABLE and cpp_algorithms:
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


def batch_run_algorithms(data: Dict, algorithm_names: List[str]) -> Dict[str, str]:
    """Run multiple algorithms efficiently using C++"""
    close = _to_array(data.get('close', [])).tolist()
    high = _to_array(data.get('high', [])).tolist()
    low = _to_array(data.get('low', [])).tolist()
    open_price = _to_array(data.get('open', [])).tolist()
    volume = _to_array(data.get('volume', [1])).tolist()
    
    if not CPP_AVAILABLE or not cpp_algorithms:
        return {name: 'hold' for name in algorithm_names}
    
    results = {}
    for name in algorithm_names:
        try:
            signal = cpp_algorithms.calculate_signal_dict(
                close, high, low, open_price, volume, name
            )
            results[name] = signal
        except Exception:
            results[name] = 'hold'
    
    return results