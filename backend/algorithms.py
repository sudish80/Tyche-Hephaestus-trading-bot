"""
Trading Algorithms Implementation
Each function returns a signal: 'buy', 'sell', or 'hold'
Expected data format: {"open": [...], "high": [...], "low": [...], "close": [...], "volume": [...]}
"""
import numpy as np
from typing import Dict, List, Union

# Try to use C++ acceleration for performance-critical functions
try:
    from backend.cpp_algo_wrapper import (
        _calculate_sma as cpp_sma,
        _calculate_ema as cpp_ema,
        _find_local_extrema as cpp_extrema,
        support_resistance as cpp_support_resistance,
        pivot_points as cpp_pivot_points,
        fibonacci_retracement as cpp_fib_retracement,
        volume_profile_vpvr as cpp_vpvr,
        anchored_vwap as cpp_avwap,
        rsi as cpp_rsi,
        macd as cpp_macd,
    )
    _CPP_AVAILABLE = True
except ImportError:
    _CPP_AVAILABLE = False
    # Fallback to pure Python implementations
    cpp_sma = cpp_ema = cpp_extrema = None
    cpp_support_resistance = cpp_pivot_points = cpp_fib_retracement = None
    cpp_vpvr = cpp_avwap = cpp_rsi = cpp_macd = None

def _get_data_array(data: Dict, key: str, default: float = 0.0) -> np.ndarray:
    """Helper to safely get data arrays"""
    arr = data.get(key, [])
    if not arr or len(arr) < 2:
        return np.array([default])
    return np.array(arr)

def _calculate_sma(values: np.ndarray, period: int) -> float:
    """Calculate Simple Moving Average - uses C++ when available"""
    if _CPP_AVAILABLE and cpp_sma is not None:
        try:
            return cpp_sma(values, period)
        except Exception:
            pass
    if len(values) < period:
        return values[-1] if len(values) > 0 else 0
    return float(np.mean(values[-period:]))

def _calculate_ema(values: np.ndarray, period: int) -> float:
    """Calculate Exponential Moving Average - uses C++ when available"""
    if _CPP_AVAILABLE and cpp_ema is not None:
        try:
            return cpp_ema(values, period)
        except Exception:
            pass
    if len(values) < period:
        return values[-1] if len(values) > 0 else 0
    alpha = 2 / (period + 1)
    ema = values[0]
    for val in values[1:]:
        ema = alpha * val + (1 - alpha) * ema
    return float(ema)

def _find_local_extrema(values: np.ndarray, lookback: int) -> tuple:
    """Find local highs and lows - uses C++ when available"""
    if _CPP_AVAILABLE and cpp_extrema is not None:
        try:
            return cpp_extrema(values, lookback)
        except Exception:
            pass
    highs = []
    lows = []
    for i in range(lookback, len(values) - lookback):
        if all(values[i] >= values[i-j] for j in range(1, lookback+1)) and all(values[i] >= values[i+j] for j in range(1, lookback+1)):
            highs.append(i)
        if all(values[i] <= values[i-j] for j in range(1, lookback+1)) and all(values[i] <= values[i+j] for j in range(1, lookback+1)):
            lows.append(i)
    return highs, lows

def _safe_divide(a: float, b: float, default: float = 0.0) -> float:
    """Safe division with default"""
    return default if b == 0 else a / b

# ============ PIVOT POINT INDICATORS ============

def support_resistance(data: Dict) -> str:
    """Identify support and resistance levels - uses C++ when available"""
    if _CPP_AVAILABLE and cpp_support_resistance is not None:
        try:
            return cpp_support_resistance(data)
        except Exception:
            pass
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 10:
            return 'hold'
        
        # Find local extrema
        highs, lows = _find_local_extrema(high, 3)
        
        if len(lows) < 2 or len(highs) < 2:
            return 'hold'
        
        recent_support = low[lows[-1]]
        recent_resistance = high[highs[-1]]
        current_price = close[-1]
        
        # Calculate distance to levels
        dist_to_support = (current_price - recent_support) / current_price
        dist_to_resistance = (recent_resistance - current_price) / current_price
        
        if dist_to_support < 0.02:  # Within 2% of support
            return 'buy'
        elif dist_to_resistance < 0.02:  # Within 2% of resistance
            return 'sell'
        elif dist_to_support < dist_to_resistance:
            return 'buy'
        else:
            return 'sell'
    except Exception:
        return 'hold'

def pivot_points(data: Dict) -> str:
    """Standard Pivot Points"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 2:
            return 'hold'
        
        # Use last complete period
        h, l, c = high[-2], low[-2], close[-2]
        
        pivot = (h + l + c) / 3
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
    except Exception:
        return 'hold'

def fibonacci_retracement(data: Dict) -> str:
    """Fibonacci Retracement Levels"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(high) < 2 or len(close) < 2:
            return 'hold'
        
        swing_high = np.max(high[-20:]) if len(high) >= 20 else np.max(high)
        swing_low = np.min(low[-20:]) if len(low) >= 20 else np.min(low)
        
        diff = swing_high - swing_low
        current_price = close[-1]  # Use close for current price
        
        # Fibonacci levels
        levels = {
            0.236: swing_low + diff * 0.236,
            0.382: swing_low + diff * 0.382,
            0.500: swing_low + diff * 0.500,
            0.618: swing_low + diff * 0.618,
            0.786: swing_low + diff * 0.786,
        }
        
        # Check proximity to Fibonacci levels
        for level, level_price in levels.items():
            if abs(current_price - level_price) / current_price < 0.01:
                # At support (below 0.618) - buy signal
                if level <= 0.618:
                    return 'buy'
                else:
                    return 'sell'
        
        # Determine trend based on price position
        if current_price > swing_high * 0.99:
            return 'sell'  # Near top, expect pullback
        elif current_price < swing_low * 1.01:
            return 'buy'  # Near bottom, expect bounce
        else:
            return 'hold'
    except Exception:
        return 'hold'

def fibonacci_extension(data: Dict) -> str:
    """Fibonacci Extension/Projection"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 3:
            return 'hold'
        
        # Get last 3 swings
        c = close[-3:]
        
        # Determine direction
        if c[-1] > c[-2] > c[-3]:  # Uptrend
            swing = c[-1] - min(c)
            extension_1_618 = c[-1] + swing * 1.618
            extension_2_618 = c[-1] + swing * 2.618
            
            if close[-1] < extension_1_618:
                return 'buy'
            else:
                return 'sell'
        elif c[-1] < c[-2] < c[-3]:  # Downtrend
            swing = max(c) - c[-1]
            extension_1_618 = c[-1] - swing * 1.618
            extension_2_618 = c[-1] - swing * 2.618
            
            if close[-1] > extension_1_618:
                return 'sell'
            else:
                return 'buy'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def camarilla_pivot_points(data: Dict) -> str:
    """Camarilla Pivot Points"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 2:
            return 'hold'
        
        h, l, c = high[-2], low[-2], close[-2]
        
        diff = h - l
        
        # Camarilla levels
        r4 = c + diff * 1.1 / 2
        r3 = c + diff * 1.1 / 4
        r2 = c + diff * 1.1 / 6
        r1 = c + diff * 1.1 / 12
        s1 = c - diff * 1.1 / 12
        s2 = c - diff * 1.1 / 6
        s3 = c - diff * 1.1 / 4
        s4 = c - diff * 1.1 / 2
        
        current = close[-1]
        
        if current < s1:
            return 'buy'
        elif current > r1:
            return 'sell'
        elif current < s2:
            return 'buy'
        elif current > r2:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def woodie_pivot_points(data: Dict) -> str:
    """Woodie Pivot Points"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 2:
            return 'hold'
        
        h, l, c = high[-2], low[-2], close[-2]
        
        # Woodie uses weighted close
        pivot = (h + l + 2 * c) / 4
        r1 = 2 * pivot - l
        r2 = pivot + h - l
        s1 = 2 * pivot - h
        s2 = pivot - h + l
        
        current = close[-1]
        
        if current > r2:
            return 'buy'
        elif current < s2:
            return 'sell'
        elif current > r1:
            return 'buy'
        elif current < s1:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def demark_pivot_points(data: Dict) -> str:
    """DeMark Pivot Points"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 2:
            return 'hold'
        
        h, l, c = high[-2], low[-2], close[-2]
        
        # DeMark conditions
        if c < close[-2]:
            x = h + 2 * l + c
        elif c > close[-2]:
            x = 2 * h + l + c
        else:
            x = h + l + 2 * c
        
        r1 = x / 2 - l
        s1 = x / 2 - h
        
        current = close[-1]
        
        if current > r1:
            return 'buy'
        elif current < s1:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

# ============ GANN INDICATORS ============

def gann_fan(data: Dict) -> str:
    """Gann Fan Lines"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(high) < 20:
            return 'hold'
        
        # Find significant swing
        swing_high = np.max(high[-20:])
        swing_low = np.min(low[-20:])
        
        current = high[-1]
        
        # Gann angles: 1x1 (45°), 2x1 (63.75°), 1x2 (26.25°)
        # Simplified: check if price is above/below trend line
        if current > swing_high * 0.95:
            return 'sell'
        elif current < swing_low * 1.05:
            return 'buy'
        else:
            # Check trend direction
            ma_short = _calculate_sma(high, 5)
            ma_long = _calculate_sma(high, 20)
            
            if ma_short > ma_long:
                return 'buy'
            elif ma_short < ma_long:
                return 'sell'
            else:
                return 'hold'
    except Exception:
        return 'hold'

def gann_square(data: Dict) -> str:
    """Gann Square (Square of 9) - Simplified"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 10:
            return 'hold'
        
        current = close[-1]
        
        # Square of 9 uses angle calculations
        # Simplified: check for resistance at square numbers
        sqrt_price = np.sqrt(current)
        nearest_square = round(sqrt_price) ** 2
        next_square = (round(sqrt_price) + 1) ** 2
        
        # Check proximity to square levels
        if abs(current - nearest_square) / current < 0.02:
            return 'sell'
        elif abs(current - next_square) / current < 0.02:
            return 'sell'
        
        # Trend check
        ma = _calculate_sma(close, 20)
        if current > ma * 1.02:
            return 'buy'
        elif current < ma * 0.98:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def andrews_pitchfork(data: Dict) -> str:
    """Andrews' Pitchfork"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(high) < 20:
            return 'hold'
        
        # Find three pivot points (simplified)
        h = high[-20:]
        l = low[-20:]
        
        # Find significant points
        max_idx = np.argmax(h)
        min_idx = np.argmin(l)
        
        # Use median line concept
        mid_high = np.median(h)
        mid_low = np.median(l)
        current = high[-1]
        
        if current > mid_high:
            return 'sell'
        elif current < mid_low:
            return 'buy'
        else:
            # Check trend
            ma = _calculate_sma(high, 10)
            if current > ma:
                return 'buy'
            elif current < ma:
                return 'sell'
            else:
                return 'hold'
    except Exception:
        return 'hold'

# ============ PROFILE INDICATORS ============

def market_profile(data: Dict) -> str:
    """Market Profile / Value Area"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 20:
            return 'hold'
        
        # Calculate value area (70% of range)
        h = high[-20:]
        l = low[-20:]
        
        range_val = np.max(h) - np.min(l)
        value_area_low = np.min(l) + range_val * 0.15
        value_area_high = np.max(h) - range_val * 0.15
        
        current = close[-1]
        
        if current < value_area_low:
            return 'buy'
        elif current > value_area_high:
            return 'sell'
        elif current < (value_area_low + value_area_high) / 2:
            return 'buy'
        else:
            return 'sell'
    except Exception:
        return 'hold'

def supply_demand_zones(data: Dict) -> str:
    """Supply and Demand Zones"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        volume = _get_data_array(data, 'volume', 1)
        
        if len(high) < 20:
            return 'hold'
        
        # Find supply zone (previous high with high volume)
        # Find demand zone (previous low with high volume)
        h = high[-20:]
        l = low[-20:]
        v = volume[-20:]
        
        # Simple zone detection
        recent_high = np.max(h[-5:])
        recent_low = np.min(l[-5:])
        
        current = close[-1]
        
        # Distance from zones
        dist_to_demand = (current - recent_low) / current
        dist_to_supply = (recent_high - current) / current
        
        if dist_to_demand < 0.03:  # Near demand
            return 'buy'
        elif dist_to_supply < 0.03:  # Near supply
            return 'sell'
        elif dist_to_demand < dist_to_supply:
            return 'buy'
        else:
            return 'sell'
    except Exception:
        return 'hold'

def order_blocks(data: Dict) -> str:
    """Order Blocks (Institutional Activity)"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 20:
            return 'hold'
        
        # Find candle patterns that indicate institutional buying/selling
        # Bullish OB: green candle followed by small pullback
        # Bearish OB: red candle followed by small rally
        
        c = close[-5:]
        h = high[-5:]
        l = low[-5:]
        
        # Check for bullish order block
        if c[-1] > c[-2] and c[-2] < c[-3]:  # Recent up move
            return 'buy'
        # Check for bearish order block
        elif c[-1] < c[-2] and c[-2] > c[-3]:  # Recent down move
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def fair_value_gap(data: Dict) -> str:
    """Fair Value Gap (FVG)"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 3:
            return 'hold'
        
        # FVG: gap between current candle and previous
        # Bullish FVG: low of current > high of previous
        # Bearish FVG: high of current < low of previous
        
        if low[-1] > high[-2]:  # Bullish FVG
            return 'buy'
        elif high[-1] < low[-2]:  # Bearish FVG
            return 'sell'
        else:
            # No FVG, use trend
            ma = _calculate_sma(close, 10)
            if close[-1] > ma:
                return 'buy'
            elif close[-1] < ma:
                return 'sell'
            else:
                return 'hold'
    except Exception:
        return 'hold'

def volume_profile_vpvr(data: Dict) -> str:
    """Volume Profile Visible Range (VPVR)"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        volume = _get_data_array(data, 'volume', 1)
        
        if len(close) < 20:
            return 'hold'
        
        # Create price bins
        price_range = np.max(high[-20:]) - np.min(low[-20:])
        if price_range == 0:
            return 'hold'
        
        num_bins = 10
        bin_size = price_range / num_bins
        
        # Calculate volume at each price level
        volume_profile = np.zeros(num_bins)
        
        for i in range(len(close[-20:])):
            price = close[-20:][i]
            vol = volume[-20:][i]
            bin_idx = min(int((price - np.min(low[-20:])) / bin_size), num_bins - 1)
            volume_profile[bin_idx] += vol
        
        # Find point of control (POC)
        poc_idx = np.argmax(volume_profile)
        poc_price = np.min(low[-20:]) + bin_size * (poc_idx + 0.5)
        
        current = close[-1]
        
        if current < poc_price * 0.98:
            return 'buy'
        elif current > poc_price * 1.02:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def anchored_vwap(data: Dict) -> str:
    """Anchored VWAP"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        volume = _get_data_array(data, 'volume', 1)
        
        if len(close) < 20:
            return 'hold'
        
        # Calculate VWAP from a significant point (e.g., 20 periods ago)
        typical_price = (high[-20:] + low[-20:] + close[-20:]) / 3
        vwap = np.sum(typical_price * volume[-20:]) / np.sum(volume[-20:])
        
        current = close[-1]
        
        if current > vwap * 1.005:
            return 'buy'
        elif current < vwap * 0.995:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

# ============ CHART PATTERNS ============

def heikin_ashi(data: Dict) -> str:
    """Heikin Ashi Candlesticks"""
    try:
        open_price = _get_data_array(data, 'open')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(close) < 5:
            return 'hold'
        
        # Calculate Heikin Ashi
        ha_close = (open_price[-1] + high[-1] + low[-1] + close[-1]) / 4
        ha_open = (open_price[-1] + close[-2]) / 2 if len(open_price) > 1 else open_price[0]
        
        # Simplified: compare to moving average
        ma = _calculate_sma(close, 10)
        
        if close[-1] > ma and close[-1] > open_price[-1]:
            return 'buy'
        elif close[-1] < ma and close[-1] < open_price[-1]:
            return 'sell'
        elif close[-1] > ma:
            return 'buy'
        elif close[-1] < ma:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def renko_charts(data: Dict) -> str:
    """Renko Charts - Simplified"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 10:
            return 'hold'
        
        # Calculate brick size (ATR-based simplified)
        atr = np.std(close[-14:]) if len(close) >= 14 else np.std(close)
        brick_size = atr * 2
        
        # Determine trend from recent bricks
        up_bricks = 0
        down_bricks = 0
        
        for i in range(-10, -1):
            if close[i+1] - close[i] > brick_size:
                up_bricks += 1
            elif close[i] - close[i+1] > brick_size:
                down_bricks += 1
        
        if up_bricks > down_bricks * 2:
            return 'buy'
        elif down_bricks > up_bricks * 2:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def kagi_charts(data: Dict) -> str:
    """Kagi Charts - Simplified"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 20:
            return 'hold'
        
        # Simplified trend detection
        ma_short = _calculate_sma(close, 5)
        ma_long = _calculate_sma(close, 20)
        
        if ma_short > ma_long * 1.02:
            return 'buy'
        elif ma_short < ma_long * 0.98:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def point_figure(data: Dict) -> str:
    """Point & Figure Charts - Simplified"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 20:
            return 'hold'
        
        # Simplified P&F: use trend
        recent = close[-10:]
        peaks = np.where(recent == np.max(recent))[0]
        troughs = np.where(recent == np.min(recent))[0]
        
        if len(peaks) > 0 and len(troughs) > 0:
            if peaks[-1] > troughs[-1]:  # Higher high
                return 'buy'
            elif troughs[-1] > peaks[-1]:  # Lower low
                return 'sell'
        
        ma = _calculate_sma(close, 10)
        if close[-1] > ma:
            return 'buy'
        elif close[-1] < ma:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

# ============ TREND INDICATORS ============

def zig_zag_indicator(data: Dict) -> str:
    """Zig Zag Indicator"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 20:
            return 'hold'
        
        # Find swing points
        threshold = 0.05  # 5% threshold
        swings = []
        
        for i in range(5, len(close) - 5):
            is_swing_high = all(close[i] >= close[i-j] for j in range(1, 6)) and all(close[i] >= close[i+j] for j in range(1, 6))
            is_swing_low = all(close[i] <= close[i-j] for j in range(1, 6)) and all(close[i] <= close[i+j] for j in range(1, 6))
            
            if is_swing_high:
                swings.append(('high', close[i]))
            elif is_swing_low:
                swings.append(('low', close[i]))
        
        if len(swings) >= 2:
            last_type, last_price = swings[-1]
            prev_type, prev_price = swings[-2]
            
            if last_type == 'high' and prev_type == 'low':
                if last_price > prev_price:
                    return 'buy'
            elif last_type == 'low' and prev_type == 'high':
                if last_price < prev_price:
                    return 'sell'
        
        return 'hold'
    except Exception:
        return 'hold'

def elder_impulse_system(data: Dict) -> str:
    """Elder Impulse System"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 26:
            return 'hold'
        
        # EMA 13
        ema13 = _calculate_ema(close, 13)
        # EMA 26
        ema26 = _calculate_ema(close, 26)
        
        # MACD histogram
        macd = ema13 - ema26
        
        # Simple impulse check
        if close[-1] > ema13 and macd > 0:
            return 'buy'
        elif close[-1] < ema13 and macd < 0:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def darvas_box(data: Dict) -> str:
    """Darvas Box System"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        close = _get_data_array(data, 'close')
        
        if len(high) < 20:
            return 'hold'
        
        # Find Darvas box (simplified)
        # Box top: highest high of last 5 days
        box_top = np.max(high[-5:])
        # Box bottom: lowest low of last 5 days  
        box_bottom = np.min(low[-5:])
        
        current = close[-1]
        
        # Breakout
        if current > box_top * 1.01:
            return 'buy'
        # Breakdown
        elif current < box_bottom * 0.99:
            return 'sell'
        # Inside box
        else:
            if current > (box_top + box_bottom) / 2:
                return 'buy'
            else:
                return 'sell'
    except Exception:
        return 'hold'

def ttm_squeeze(data: Dict) -> str:
    """TTM Squeeze Indicator"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 20:
            return 'hold'
        
        # Calculate Bollinger Bands
        ma = _calculate_sma(close, 20)
        std = np.std(close[-20:])
        
        upper_bb = ma + 2 * std
        lower_bb = ma - 2 * std
        
        # Calculate True Range (proper ATR calculation)
        tr = np.zeros(len(close))
        for i in range(1, len(close)):
            high_low = high[i] - low[i]
            high_prev = abs(high[i] - close[i-1])
            low_prev = abs(low[i] - close[i-1])
            tr[i] = max(high_low, high_prev, low_prev)
        
        atr = np.mean(tr[-20:])  # 20-period ATR
        
        # Calculate Keltner Channel using ATR
        upper_kc = ma + 2 * atr
        lower_kc = ma - 2 * atr
        
        # Squeeze: BB inside KC
        squeeze = (upper_bb < upper_kc) and (lower_bb > lower_kc)
        
        if squeeze:
            # Squeeze released - potential breakout
            if close[-1] > upper_bb:
                return 'buy'
            elif close[-1] < lower_bb:
                return 'sell'
            else:
                return 'hold'
        else:
            # No squeeze, use trend
            if close[-1] > ma:
                return 'buy'
            elif close[-1] < ma:
                return 'sell'
            else:
                return 'hold'
    except Exception:
        return 'hold'

def alligator_indicator(data: Dict) -> str:
    """Alligator Indicator (Bill Williams)"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 50:
            return 'hold'
        
        # Alligator lines (simplified)
        jaw = _calculate_sma(close, 13)  # 13-period SMA
        teeth = _calculate_sma(close, 8)  # 8-period SMA
        lips = _calculate_sma(close, 5)   # 5-period SMA
        
        current = close[-1]
        
        # Alligator sleeping (lines crossed)
        if abs(jaw - teeth) < current * 0.001 and abs(teeth - lips) < current * 0.001:
            return 'hold'
        
        # Alligator awake - trend direction
        if lips > teeth > jaw:
            return 'buy'
        elif lips < teeth < jaw:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def accelerator_oscillator(data: Dict) -> str:
    """Accelerator Oscillator (Bill Williams)"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 38:
            return 'hold'
        
        # Calculate median price (midpoint) for each period
        median_price = (high + low) / 2
        
        # Awesome Oscillator - calculate using median price arrays
        ao_fast = _calculate_sma(median_price, 5)
        ao_slow = _calculate_sma(median_price, 34)
        
        ao = ao_fast - ao_slow
        
        # Calculate previous AO for momentum comparison
        median_price_prev = (high[:-1] + low[:-1]) / 2
        ao_fast_prev = _calculate_sma(median_price_prev, 5)
        ao_slow_prev = _calculate_sma(median_price_prev, 34)
        ao_prev = ao_fast_prev - ao_slow_prev
        
        # Accelerator = AO change (current AO - previous AO)
        accelerator = ao - ao_prev
        
        # Signal logic based on accelerator and AO
        if accelerator > 0 and ao > 0:
            return 'buy'  # Bullish: AO positive and accelerating
        elif accelerator < 0 and ao < 0:
            return 'sell'  # Bearish: AO negative and accelerating
        elif ao > 0:
            return 'buy'  # AO positive but decelerating
        elif ao < 0:
            return 'sell'  # AO negative but decelerating
        else:
            return 'hold'
    except Exception:
        return 'hold'

def awesome_oscillator(data: Dict) -> str:
    """Awesome Oscillator"""
    try:
        close = _get_data_array(data, 'close')
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(close) < 34:
            return 'hold'
        
        # Calculate AO
        median_price = (high + low) / 2
        ao_fast = _calculate_sma(median_price, 5)
        ao_slow = _calculate_sma(median_price, 34)
        
        ao = ao_fast - ao_slow
        
        # Previous AO
        median_price_prev = median_price[-2:]
        ao_fast_prev = _calculate_sma(median_price_prev, 5)
        ao_slow_prev = _calculate_sma(median_price_prev, 34)
        ao_prev = ao_fast_prev - ao_slow_prev
        
        # Buy signal: AO crosses zero upward
        if ao > 0 and ao_prev <= 0:
            return 'buy'
        # Sell signal: AO crosses zero downward
        elif ao < 0 and ao_prev >= 0:
            return 'sell'
        # Buy signal: AO above zero and two green bars
        elif ao > 0 and ao > ao_prev:
            return 'buy'
        # Sell signal: AO below zero and two red bars
        elif ao < 0 and ao < ao_prev:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def fractals(data: Dict) -> str:
    """Fractals (Bill Williams)"""
    try:
        high = _get_data_array(data, 'high')
        low = _get_data_array(data, 'low')
        
        if len(high) < 5:
            return 'hold'
        
        # Look for fractal pattern
        # Up fractal: high > 2 bars on each side
        # Down fractal: low < 2 bars on each side
        
        last_high = high[-3]
        last_low = low[-3]
        
        is_up_fractal = all(high[-3] >= high[-i] for i in [1, 2, 4, 5])
        is_down_fractal = all(low[-3] <= low[-i] for i in [1, 2, 4, 5])
        
        if is_up_fractal:
            return 'sell'  # Resistance
        elif is_down_fractal:
            return 'buy'  # Support
        else:
            # Use trend
            ma = _calculate_sma(high, 10)
            if high[-1] > ma:
                return 'buy'
            elif high[-1] < ma:
                return 'sell'
            else:
                return 'hold'
    except Exception:
        return 'hold'

def mcclellan_oscillator(data: Dict) -> str:
    """McClellan Oscillator"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 26:
            return 'hold'
        
        # Simplified: use momentum
        # Advance/Decline would require market breadth data
        # Use price momentum as proxy
        
        momentum = close[-1] - close[-26]
        
        if momentum > 0:
            return 'buy'
        elif momentum < 0:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def advance_decline_line(data: Dict) -> str:
    """Advance-Decline Line"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 20:
            return 'hold'
        
        # Simplified: use internal A/D (up days vs down days)
        up_days = sum(1 for i in range(-20, 0) if close[i] > close[i-1])
        down_days = sum(1 for i in range(-20, 0) if close[i] < close[i-1])
        
        if up_days > down_days * 1.5:
            return 'buy'
        elif down_days > up_days * 1.5:
            return 'sell'
        elif up_days > down_days:
            return 'buy'
        elif down_days > up_days:
            return 'sell'
        else:
            return 'hold'
    except Exception:
        return 'hold'

def hurst_exponent(data: Dict) -> str:
    """Hurst Exponent"""
    try:
        close = _get_data_array(data, 'close')
        
        if len(close) < 50:
            return 'hold'
        
        # Calculate Hurst exponent (simplified)
        # H < 0.5: mean reverting
        # H > 0.5: trending
        # H = 0.5: random walk
        
        # Use R/S analysis simplified
        returns = np.diff(np.log(close[-50:]))
        
        # Variance of returns
        var = np.var(returns)
        
        # Simplified H estimation
        # Higher variance = more trending
        if var > 0.001:
            # Trending
            ma = _calculate_sma(close, 10)
            if close[-1] > ma:
                return 'buy'
            elif close[-1] < ma:
                return 'sell'
            else:
                return 'hold'
        elif var < 0.0001:
            # Mean reverting
            ma = _calculate_sma(close, 20)
            if close[-1] < ma:
                return 'buy'
            elif close[-1] > ma:
                return 'sell'
            else:
                return 'hold'
        else:
            return 'hold'
    except Exception:
        return 'hold'
