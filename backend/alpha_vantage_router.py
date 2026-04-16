from fastapi import APIRouter, Query
from typing import Optional
from backend.alpha_vantage_api import (
    get_quote,
    get_intraday,
    get_daily,
    get_technical_indicator,
    search_symbol,
)

router = APIRouter(prefix="/api/alpha-vantage", tags=["market-data"])


@router.get("/quote/{symbol}")
def api_get_quote(symbol: str):
    """Get real-time quote for a stock symbol."""
    return get_quote(symbol)


@router.get("/intraday/{symbol}")
def api_get_intraday(
    symbol: str,
    interval: str = Query("5min", enum=["1min", "5min", "15min", "30min", "60min"]),
    output_size: str = Query("compact", enum=["compact", "full"]),
):
    """Get intraday time series data."""
    return get_intraday(symbol, interval, output_size)


@router.get("/daily/{symbol}")
def api_get_daily(
    symbol: str,
    output_size: str = Query("compact", enum=["compact", "full"]),
):
    """Get daily time series data."""
    return get_daily(symbol, output_size)


@router.get("/technical/{symbol}")
def api_get_technical(
    symbol: str,
    indicator: str = Query("RSI", enum=["RSI", "SMA", "EMA", "MACD", "BBANDS", "STOCH"]),
    period: int = Query(14, ge=1, le=200),
):
    """Get technical indicator data."""
    return get_technical_indicator(symbol, indicator, period)


@router.get("/search")
def api_search_symbol(keywords: str = Query(..., min_length=1)):
    """Search for stock symbols by keywords."""
    return {"results": search_symbol(keywords)}


@router.get("/health")
def api_health():
    """Health check for Alpha Vantage API."""
    from backend.alpha_vantage_api import ALPHA_VANTAGE_API_KEY
    return {
        "status": "ok",
        "api_key_configured": bool(ALPHA_VANTAGE_API_KEY),
    }