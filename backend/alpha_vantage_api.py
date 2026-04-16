import os
import logging
import requests
from typing import Dict, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger("alpha_vantage")

ALPHA_VANTAGE_API_KEY = os.environ.get("ALPHA_VANTAGE_API_KEY", "")
BASE_URL = "https://www.alphavantage.co/query"

CACHE: Dict = {}
CACHE_EXPIRY = 60

def _get_cached(key: str) -> Optional[Dict]:
    if key in CACHE:
        entry = CACHE[key]
        if datetime.now().timestamp() - entry["timestamp"] < CACHE_EXPIRY:
            return entry["data"]
    return None

def _set_cached(key: str, data: Dict):
    CACHE[key] = {"data": data, "timestamp": datetime.now().timestamp()}

def get_quote(symbol: str) -> Dict:
    """
    Get real-time quote for a stock symbol using Alpha Vantage Global Quote endpoint.
    
    Args:
        symbol: Stock ticker symbol (e.g., 'AAPL', 'MSFT')
    
    Returns:
        Dict with keys: symbol, price, change, changePercent, volume, high, low, open, previousClose
    """
    cache_key = f"quote_{symbol}"
    cached = _get_cached(cache_key)
    if cached:
        return cached
    
    if not ALPHA_VANTAGE_API_KEY:
        logger.warning("Alpha Vantage API key not configured, falling back to yfinance")
        return _fallback_to_yfinance_quote(symbol)
    
    try:
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol.upper(),
            "apikey": ALPHA_VANTAGE_API_KEY
        }
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        
        if "Global Quote" not in data or not data["Global Quote"]:
            logger.warning(f"No quote data for {symbol}, trying fallback")
            return _fallback_to_yfinance_quote(symbol)
        
        quote = data["Global Quote"]
        result = {
            "symbol": quote.get("01. symbol", symbol.upper()),
            "price": float(quote.get("05. price", 0)),
            "change": float(quote.get("09. change", 0)),
            "changePercent": float(quote.get("10. change percent", "0%").rstrip("%")),
            "volume": int(quote.get("06. volume", 0)),
            "high": float(quote.get("03. high", 0)),
            "low": float(quote.get("04. low", 0)),
            "open": float(quote.get("02. open", 0)),
            "previousClose": float(quote.get("08. previous close", 0)),
        }
        _set_cached(cache_key, result)
        return result
        
    except Exception as e:
        logger.error(f"Alpha Vantage quote failed for {symbol}: {e}")
        return _fallback_to_yfinance_quote(symbol)


def get_intraday(symbol: str, interval: str = "5min", output_size: str = "compact") -> Dict:
    """
    Get intraday time series for a symbol.
    
    Args:
        symbol: Stock ticker symbol
        interval: Time interval (1min, 5min, 15min, 30min, 60min)
        output_size: 'compact' (100 data points) or 'full' (full data)
    
    Returns:
        Dict with keys: timestamps, open, high, low, close, volume
    """
    cache_key = f"intraday_{symbol}_{interval}_{output_size}"
    cached = _get_cached(cache_key)
    if cached:
        return cached
    
    if not ALPHA_VANTAGE_API_KEY:
        return _fallback_to_yfinance_data(symbol, "5min", 100)
    
    try:
        params = {
            "function": "TIME_SERIES_INTRADAY",
            "symbol": symbol.upper(),
            "interval": interval,
            "outputsize": output_size,
            "apikey": ALPHA_VANTAGE_API_KEY
        }
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        
        time_series_key = f"Time Series ({interval})"
        if time_series_key not in data:
            logger.warning(f"No intraday data for {symbol}")
            return _fallback_to_yfinance_data(symbol, "5min", 100)
        
        time_series = data[time_series_key]
        timestamps = sorted(time_series.keys(), reverse=True)
        
        result = {
            "timestamps": timestamps,
            "open": [float(time_series[t]["1. open"]) for t in timestamps],
            "high": [float(time_series[t]["2. high"]) for t in timestamps],
            "low": [float(time_series[t]["3. low"]) for t in timestamps],
            "close": [float(time_series[t]["4. close"]) for t in timestamps],
            "volume": [int(time_series[t]["5. volume"]) for t in timestamps],
        }
        _set_cached(cache_key, result)
        return result
        
    except Exception as e:
        logger.error(f"Alpha Vantage intraday failed for {symbol}: {e}")
        return _fallback_to_yfinance_data(symbol, "5min", 100)


def get_daily(symbol: str, output_size: str = "compact") -> Dict:
    """
    Get daily time series for a symbol.
    
    Args:
        symbol: Stock ticker symbol
        output_size: 'compact' (100 data points) or 'full' (full data)
    
    Returns:
        Dict with keys: timestamps, open, high, low, close, volume
    """
    cache_key = f"daily_{symbol}_{output_size}"
    cached = _get_cached(cache_key)
    if cached:
        return cached
    
    if not ALPHA_VANTAGE_API_KEY:
        return _fallback_to_yfinance_data(symbol, "1d", 100)
    
    try:
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol.upper(),
            "outputsize": output_size,
            "apikey": ALPHA_VANTAGE_API_KEY
        }
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        
        if "Time Series (Daily)" not in data:
            logger.warning(f"No daily data for {symbol}")
            return _fallback_to_yfinance_data(symbol, "1d", 100)
        
        time_series = data["Time Series (Daily)"]
        timestamps = sorted(time_series.keys(), reverse=True)
        
        result = {
            "timestamps": timestamps,
            "open": [float(time_series[t]["1. open"]) for t in timestamps],
            "high": [float(time_series[t]["2. high"]) for t in timestamps],
            "low": [float(time_series[t]["3. low"]) for t in timestamps],
            "close": [float(time_series[t]["4. close"]) for t in timestamps],
            "volume": [int(time_series[t]["5. volume"]) for t in timestamps],
        }
        _set_cached(cache_key, result)
        return result
        
    except Exception as e:
        logger.error(f"Alpha Vantage daily failed for {symbol}: {e}")
        return _fallback_to_yfinance_data(symbol, "1d", 100)


def get_technical_indicator(symbol: str, indicator: str = "RSI", period: int = 14) -> Dict:
    """
    Get technical indicator data.
    
    Args:
        symbol: Stock ticker symbol
        indicator: RSI, SMA, EMA, MACD, BBANDS, STOCH
        period: Time period for the indicator
    
    Returns:
        Dict with indicator values
    """
    if not ALPHA_VANTAGE_API_KEY:
        logger.warning("Alpha Vantage API key required for technical indicators")
        return {}
    
    indicator_functions = {
        "RSI": "RSI",
        "SMA": "SMA",
        "EMA": "EMA",
        "MACD": "MACD",
        "BBANDS": "BBANDS",
        "STOCH": "STOCH",
    }
    
    func = indicator_functions.get(indicator, "RSI")
    
    try:
        params = {
            "function": func,
            "symbol": symbol.upper(),
            "interval": "daily",
            "time_period": period,
            "series_type": "close",
            "apikey": ALPHA_VANTAGE_API_KEY
        }
        
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        
        if f"Technical Signals: {func}" in data:
            return data[f"Technical Signals: {func}"]
        elif "Technical Analysis" in str(data):
            return data
        
        return {}
        
    except Exception as e:
        logger.error(f"Alpha Vantage indicator failed for {symbol}: {e}")
        return {}


def search_symbol(keywords: str) -> List[Dict]:
    """
    Search for symbols matching keywords.
    
    Args:
        keywords: Search query (company name or symbol)
    
    Returns:
        List of matching symbols with details
    """
    if not ALPHA_VANTAGE_API_KEY:
        logger.warning("Alpha Vantage API key required for symbol search")
        return []
    
    try:
        params = {
            "function": "SYMBOL_SEARCH",
            "keywords": keywords,
            "apikey": ALPHA_VANTAGE_API_KEY
        }
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        
        if "bestMatches" not in data:
            return []
        
        return [
            {
                "symbol": match.get("1. symbol"),
                "name": match.get("2. name"),
                "type": match.get("3. type"),
                "region": match.get("4. region"),
                "currency": match.get("8. currency"),
            }
            for match in data["bestMatches"]
        ]
        
    except Exception as e:
        logger.error(f"Alpha Vantage search failed: {e}")
        return []


def _fallback_to_yfinance_quote(symbol: str) -> Dict:
    """Fallback to yfinance for quotes."""
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        info = ticker.info.get
        
        return {
            "symbol": symbol.upper(),
            "price": info("currentPrice", 0) or info("regularMarketPrice", 0),
            "change": info("regularMarketChange", 0),
            "changePercent": info("regularMarketChangePercent", 0),
            "volume": info("regularMarketVolume", 0),
            "high": info("regularMarketDayHigh", 0),
            "low": info("regularMarketDayLow", 0),
            "open": info("regularMarketOpen", 0),
            "previousClose": info("regularMarketPreviousClose", 0),
        }
    except Exception as e:
        logger.error(f"Fallback quote failed for {symbol}: {e}")
        return {"symbol": symbol.upper(), "price": 0, "error": str(e)}


def _fallback_to_yfinance_data(symbol: str, timeframe: str, limit: int) -> Dict:
    """Fallback to yfinance for historical data."""
    try:
        import yfinance as yf
        
        interval_map = {
            "1min": "1m",
            "5min": "5m",
            "15min": "15m",
            "30min": "30m",
            "60min": "1h",
            "1d": "1d",
        }
        
        interval = interval_map.get(timeframe, "1d")
        period_map = {
            "1m": "5d",
            "5m": "5d",
            "15m": "5d",
            "30m": "5d",
            "1h": "30d",
            "1d": "1y",
        }
        period = period_map.get(interval, "1y")
        
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval=interval)
        
        if hist.empty:
            return {"timestamps": [], "open": [], "high": [], "low": [], "close": [], "volume": []}
        
        hist = hist.tail(limit)
        
        return {
            "timestamps": hist.index.isoformat().tolist(),
            "open": hist["Open"].tolist(),
            "high": hist["High"].tolist(),
            "low": hist["Low"].tolist(),
            "close": hist["Close"].tolist(),
            "volume": hist["Volume"].tolist(),
        }
    except Exception as e:
        logger.error(f"Fallback data failed for {symbol}: {e}")
        return {"timestamps": [], "open": [], "high": [], "low": [], "close": [], "volume": []}


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python alpha_vantage_api.py <symbol>")
        sys.exit(1)
    
    symbol = sys.argv[1]
    
    print(f"Fetching data for {symbol}...")
    
    quote = get_quote(symbol)
    print(f"\nQuote: {quote}")
    
    daily = get_daily(symbol)
    print(f"\nDaily data points: {len(daily.get('timestamps', []))}")
    
    intraday = get_intraday(symbol)
    print(f"\nIntraday data points: {len(intraday.get('timestamps', []))}")