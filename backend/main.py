# Placeholder - will be moved after app, bcrypt, get_current_user are defined
pass

from pydantic import BaseModel

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    role: Optional[str] = "user"


@app.post("/auth/register")
async def register_user(data: RegisterRequest):
    email = data.email.strip().lower()
    password = data.password
    role = data.role if data.role in {"user", "admin"} else "user"
    if len(password) < 8:
        raise HTTPException(
            status_code=400, detail="Password must be at least 8 characters."
        )
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Email already registered.")
            password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            cur.execute(
                "INSERT INTO users (email, password_hash, role, is_active, created_at) VALUES (%s, %s, %s, TRUE, NOW()) RETURNING id",
                (email, password_hash, role),
            )
            user_id = cur.fetchone()[0]
            # Audit log
            cur.execute(
                "INSERT INTO audit_logs (timestamp, user_id, action, details) VALUES (NOW(), %s, %s, %s)",
                (user_id, "register", json.dumps({"email": email, "role": role})),
            )
            conn.commit()
        return {
            "status": "registered",
            "user_id": user_id,
            "email": email,
            "role": role,
        }
    finally:
        release_pg_connection(conn)


import bcrypt


def get_user_by_email(email):
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, password_hash, role, is_active, last_login, failed_attempts, locked_until FROM users WHERE email = %s",
                (email,),
            )
            user = cur.fetchone()
        return user
    finally:
        release_pg_connection(conn)


def update_login_success(user_id):
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET last_login = NOW(), failed_attempts = 0, locked_until = NULL WHERE id = %s",
                (user_id,),
            )
            conn.commit()
    finally:
        release_pg_connection(conn)


def update_login_failure(user_id, failed_attempts, lock_minutes=15):
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            locked_until = None
            if failed_attempts >= 5:
                locked_until = datetime.utcnow() + timedelta(minutes=lock_minutes)
                cur.execute(
                    "UPDATE users SET failed_attempts = %s, locked_until = %s WHERE id = %s",
                    (failed_attempts, locked_until, user_id),
                )
            else:
                cur.execute(
                    "UPDATE users SET failed_attempts = %s WHERE id = %s",
                    (failed_attempts, user_id),
                )
            conn.commit()
    finally:
        release_pg_connection(conn)


# --- Standard Library Imports ---
import os
import re
import sys
import json
import random
import time
from datetime import datetime, timedelta
from typing import List, Optional


# --- Third-Party Imports ---
import redis
import numpy as np
from fastapi import (
    APIRouter,
    FastAPI,
    Request,
    Depends,
    HTTPException,
    status,
    WebSocket,
    WebSocketDisconnect,
    BackgroundTasks,
    Query,
)
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import Response
from jose import jwt as jose_jwt, JWTError
from pydantic import BaseModel, EmailStr, Field
import requests

# --- Standard Library ---
from collections import defaultdict

# --- Internal Imports ---
from backend.algorithms import *
from backend.paper_broker import submit_paper_order, get_paper_account_analytics
from backend.health import router as health_router
from backend.tick_data import router as tick_data_router
from backend.orderbook_data import router as orderbook_router
from backend.pg_db import (
    get_pg_connection,
    release_pg_connection,
    init_pg_db,
    close_pg_db,
)


from news_service.alerting import send_email, send_telegram


try:
    from backend.ml_predictions import (
        train_model,
        predict_price,
        predict_trend,
        predict_volatility,
        generate_signals,
        get_predictions_summary,
    )
except Exception as e:
    logger.warning(f"ML predictions module not available: {e}")
    train_model = None
    predict_price = None
    predict_trend = None
    predict_volatility = None
    generate_signals = None
    get_predictions_summary = None

try:
    from backend.broker_api import (
        _get_alpaca_api,
        get_account_analytics,
        submit_trade_order as submit_alpaca_order,
    )
except Exception:
    _get_alpaca_api = None
    get_account_analytics = None
    submit_alpaca_order = None

try:
    from backend.binance_api import (
        _get_binance_client,
        get_binance_account_analytics,
        submit_binance_order,
    )
except Exception:
    _get_binance_client = None
    get_binance_account_analytics = None
    submit_binance_order = None

try:
    from backend.ib_api import _get_ib, get_ib_account_analytics, submit_ib_order
except Exception:
    _get_ib = None
    get_ib_account_analytics = None
    submit_ib_order = None


# --- Order Submission Helper ---
def submit_order(
    symbol,
    qty,
    side,
    order_type,
    time_in_force,
    stop_loss,
    take_profit,
    broker="alpaca",
):
    selected_broker = (broker or "alpaca").lower()
    if selected_broker == "paper":
        return submit_paper_order(
            symbol=symbol,
            qty=qty,
            side=side,
            order_type=order_type,
            time_in_force=time_in_force,
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
    if selected_broker == "binance":
        if submit_binance_order is None:
            raise RuntimeError("Binance broker dependencies are unavailable")
        return submit_binance_order(
            symbol=symbol,
            qty=qty,
            side=side,
            order_type=order_type.upper(),
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
    if selected_broker == "ib":
        if submit_ib_order is None:
            raise RuntimeError("Interactive Brokers dependencies are unavailable")
        return submit_ib_order(
            symbol=symbol,
            qty=qty,
            side=side,
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
    if submit_alpaca_order is None:
        raise RuntimeError("Alpaca broker dependencies are unavailable")
    return submit_alpaca_order(
        symbol=symbol,
        qty=qty,
        side=side,
        order_type=order_type,
        time_in_force=time_in_force,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )


# --- Security and Config ---
JWT_SECRET = os.environ.get("JWT_SECRET")
if (
    not JWT_SECRET
    or JWT_SECRET.strip() == ""
    or JWT_SECRET.lower() in {"changeme", "secret", "default", "123456", "password"}
):
    raise RuntimeError(
        "JWT_SECRET environment variable must be set to a strong, non-default value."
    )
JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
JWT_EXPIRY_MINUTES = int(os.environ.get("JWT_EXPIRY_MINUTES", "60"))
security = HTTPBearer()

# --- FastAPI App ---
app = FastAPI()


# --- Request Validation and CSRF Middleware ---
class RequestValidationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: StarletteRequest, call_next):
        max_body_size = 2 * 1024 * 1024
        # CSRF protection for state-changing requests
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            # CSRF token expected in header 'x-csrf-token'
            csrf_token = request.headers.get("x-csrf-token")
            if not csrf_token or not re.match(r"^[A-Za-z0-9\-_]{32,}$", csrf_token):
                return JSONResponse(
                    status_code=403, content={"detail": "Missing or invalid CSRF token"}
                )
            body = await request.body()
            if len(body) > max_body_size:
                return JSONResponse(
                    status_code=413, content={"detail": "Request body too large"}
                )
            if request.url.path.startswith("/api") or request.url.path.startswith(
                "/trade"
            ):
                if (
                    request.headers.get("content-type", "").split(";")[0]
                    != "application/json"
                ):
                    return JSONResponse(
                        status_code=415,
                        content={"detail": "Content-Type must be application/json"},
                    )
        return await call_next(request)


@app.get("/health/alpaca")
def health_alpaca():
    try:
        if _get_alpaca_api is None:
            raise RuntimeError("Alpaca broker dependencies are unavailable")
        api = _get_alpaca_api()
        account = api.get_account()
        return {"status": "ok", "account_id": getattr(account, "id", None)}
    except Exception as e:
        return JSONResponse(
            status_code=503, content={"status": "error", "detail": str(e)}
        )


@app.get("/health/binance")
def health_binance():
    try:
        if _get_binance_client is None:
            raise RuntimeError("Binance broker dependencies are unavailable")
        client = _get_binance_client()
        account = client.get_account()
        return {"status": "ok", "account": account.get("accountId", None)}
    except Exception as e:
        return JSONResponse(
            status_code=503, content={"status": "error", "detail": str(e)}
        )


def create_jwt_token(email, user_id, role):
    payload = {
        "email": email,
        "user_id": user_id,
        "role": role,
        "exp": (datetime.utcnow() + timedelta(minutes=JWT_EXPIRY_MINUTES)).timestamp(),
    }
    return jose_jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jose_jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("user_id")
        role = payload.get("role")
        if not user_id or not role:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return {"user_id": user_id, "role": role, "email": payload.get("email")}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


@app.get("/health/ib")
def health_ib():
    try:
        if _get_ib is None:
            raise RuntimeError("Interactive Brokers dependencies are unavailable")
        ib = _get_ib()
        # Try a lightweight call to check connection
        if ib.isConnected():
            return {"status": "ok"}
        else:
            return JSONResponse(
                status_code=503, content={"status": "error", "detail": "Not connected"}
            )
    except Exception as e:
        return JSONResponse(
            status_code=503, content={"status": "error", "detail": str(e)}
        )


@app.get("/health/readiness")
def health_readiness():
    broker_mode = os.getenv("BROKER", "paper").lower()
    skip_db_init = os.getenv("SKIP_DB_INIT", "").lower() in {"1", "true", "yes"}
    checks = {}

    if skip_db_init:
        checks["database"] = {"status": "skipped", "detail": "SKIP_DB_INIT enabled"}
    else:
        conn = None
        try:
            conn = get_pg_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            checks["database"] = {"status": "ok"}
        except Exception as e:
            checks["database"] = {"status": "error", "detail": str(e)}
        finally:
            if conn is not None:
                release_pg_connection(conn)

    try:
        redis_client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            db=0,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        redis_client.ping()
        checks["redis"] = {"status": "ok"}
    except Exception as e:
        checks["redis"] = {"status": "error", "detail": str(e)}

    try:
        if broker_mode == "paper":
            checks["broker"] = {"status": "ok", "detail": "paper mode"}
        elif broker_mode == "alpaca":
            if _get_alpaca_api is None:
                raise RuntimeError("Alpaca broker dependencies are unavailable")
            _get_alpaca_api().get_account()
            checks["broker"] = {"status": "ok", "detail": "alpaca"}
        elif broker_mode == "binance":
            if _get_binance_client is None:
                raise RuntimeError("Binance broker dependencies are unavailable")
            _get_binance_client().get_account()
            checks["broker"] = {"status": "ok", "detail": "binance"}
        elif broker_mode == "ib":
            if _get_ib is None:
                raise RuntimeError("Interactive Brokers dependencies are unavailable")
            checks["broker"] = {
                "status": "ok" if _get_ib().isConnected() else "error",
                "detail": "ib",
            }
        else:
            checks["broker"] = {
                "status": "error",
                "detail": f"Unsupported BROKER mode: {broker_mode}",
            }
    except Exception as e:
        checks["broker"] = {"status": "error", "detail": str(e)}

    statuses = [v.get("status") for v in checks.values()]
    ready = all(s in {"ok", "skipped"} for s in statuses)
    status_code = 200 if ready else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if ready else "not_ready",
            "broker_mode": broker_mode,
            "checks": checks,
        },
    )


# --- Market Data API (any symbol, no company list required) ---
@app.get("/data/{symbol}")
def get_market_data_endpoint(
    symbol: str,
    timeframe: str = Query("1D", regex="^(1Min|5Min|15Min|1H|1D|1W)$"),
    limit: int = Query(100, ge=1, le=1000),
    user=Depends(get_current_user),
):
    """Fetch historical market data for any symbol using yfinance (free, no API keys needed)."""
    import re

    if not isinstance(symbol, str) or not re.match(r"^[A-Z0-9.\-_]{1,15}$", symbol):
        raise HTTPException(status_code=400, detail="Invalid symbol format")
    try:
        from backend.unified_broker import get_market_data

        data = get_market_data(symbol.upper(), timeframe, limit)
        return {"symbol": symbol.upper(), "timeframe": timeframe, "data": data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch data: {str(e)}")


@app.get("/quote/{symbol}")
def get_quote_endpoint(symbol: str, user=Depends(get_current_user)):
    """Get real-time quote for any symbol."""
    import re

    if not isinstance(symbol, str) or not re.match(r"^[A-Z0-9.\-_]{1,15}$", symbol):
        raise HTTPException(status_code=400, detail="Invalid symbol format")
    try:
        from backend.unified_broker import get_quote

        data = get_quote(symbol.upper())
        return {"symbol": symbol.upper(), "quote": data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch quote: {str(e)}")


@app.get("/screener")
def screen_profitable_symbols(
    min_score: float = Query(0.5, ge=0.0, le=1.0),
    limit: int = Query(10, ge=1, le=50),
    user=Depends(get_current_user),
):
    """
    Screen all symbols and return those with highest profit potential.

    Uses 32 technical algorithms to score each symbol.
    Returns symbols where >= min_score (default 0.5 = 50%) of algorithms signal buy.
    Sorted by score and price change percentage.
    """
    try:
        from backend.unified_broker import screen_profitable_symbols

        results = screen_profitable_symbols(min_score=min_score)
        return {"count": len(results), "symbols": results[:limit]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Screening failed: {str(e)}")


# --- In-Memory Job Tracker for Multi-Agent Analysis ---
analysis_jobs: dict = {}
analysis_results: list = []
current_universe_stats: dict = {"total": 0, "filtered": 0, "last_updated": None}


class AnalysisJob(BaseModel):
    job_id: str
    status: str
    max_stocks: int
    min_score: float
    progress: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class AnalyzeRunRequest(BaseModel):
    max_stocks: int = 50
    min_score: float = 82.0


def run_analysis_task(job_id: str, max_stocks: int, min_score: float):
    import threading

    def task():
        try:
            analysis_jobs[job_id]["status"] = "running"
            analysis_jobs[job_id]["progress"] = 0

            async def broadcast_progress(progress: int, status: str):
                try:
                    await ws_manager.broadcast_analysis({
                        "type": "analysis_progress",
                        "job_id": job_id,
                        "progress": progress,
                        "status": status,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                except Exception:
                    pass

            from backend.unified_broker import screen_profitable_symbols

            asyncio.run(broadcast_progress(10, "running"))

            results = screen_profitable_symbols(min_score=min_score / 100.0)
            asyncio.run(broadcast_progress(30, "running"))

            filtered = [r for r in results if r.get("score", 0) >= min_score / 100.0]
            asyncio.run(broadcast_progress(50, "running"))

            analyzed = filtered[:max_stocks]
            asyncio.run(broadcast_progress(70, "running"))

            global analysis_results, current_universe_stats
            analysis_results = [
                {
                    "symbol": r["symbol"],
                    "score": r.get("score", 0),
                    "price": r.get("price", 0),
                    "change": r.get("change", 0),
                    "signals": r.get("signals", []),
                }
                for r in analyzed
            ]
            current_universe_stats = {
                "total": len(results),
                "filtered": len(filtered),
                "last_updated": datetime.utcnow().isoformat(),
            }
            analysis_jobs[job_id]["status"] = "completed"
            analysis_jobs[job_id]["progress"] = 100
            analysis_jobs[job_id]["completed_at"] = datetime.utcnow()
            asyncio.run(broadcast_progress(100, "completed"))
        except Exception as e:
            analysis_jobs[job_id]["status"] = "failed"
            analysis_jobs[job_id]["error"] = str(e)
            try:
                asyncio.run(ws_manager.broadcast_analysis({
                    "type": "analysis_progress",
                    "job_id": job_id,
                    "progress": 0,
                    "status": "failed",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat(),
                }))
            except Exception:
                pass

    thread = threading.Thread(target=task)
    thread.start()


@app.post("/analyze/run")
def start_analysis(
    data: AnalyzeRunRequest = None,
    user=Depends(get_current_user),
):
    """
    Trigger full multi-agent analysis.
    - max_stocks: maximum number of stocks to analyze (default 50)
    - min_score: minimum score threshold (default 82)
    Returns: job_id and status
    """
    max_stocks = data.max_stocks if data else 50
    min_score = data.min_score if data else 82.0
    job_id = (
        f"job_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"
    )
    analysis_jobs[job_id] = {
        "job_id": job_id,
        "status": "pending",
        "max_stocks": max_stocks,
        "min_score": min_score,
        "progress": 0,
        "started_at": datetime.utcnow(),
    }
    run_analysis_task(job_id, max_stocks, min_score)
    return {
        "job_id": job_id,
        "status": "pending",
        "max_stocks": max_stocks,
        "min_score": min_score,
    }


@app.get("/analyze/status/{job_id}")
def get_analysis_status(job_id: str, user=Depends(get_current_user)):
    """Get analysis progress/status by job_id."""
    job = analysis_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job["job_id"],
        "status": job["status"],
        "progress": job.get("progress", 0),
        "started_at": job["started_at"].isoformat() if job.get("started_at") else None,
        "completed_at": job["completed_at"].isoformat()
        if job.get("completed_at")
        else None,
        "error": job.get("error"),
    }


@app.get("/analyze/results")
def get_analysis_results(
    limit: int = Query(10, ge=1, le=100),
    user=Depends(get_current_user),
):
    """Get latest analysis results."""
    return {"count": len(analysis_results), "results": analysis_results[:limit]}


@app.get("/analyze/universe")
def get_universe_stats(user=Depends(get_current_user)):
    """Get current filtered universe stats."""
    return current_universe_stats


# --- Enhanced Scanner Endpoints ---
@app.get("/scan/quick")
def scan_quick_endpoint(
    market: str = Query("us", regex="^(us|india|crypto)$"),
    user=Depends(get_current_user),
):
    """
    Quick scan of top 50 stocks by volume.
    Returns list with symbol, price, volume, change, rsi, score.
    """
    try:
        from backend.enhanced_scanner import scan_quick
        results = scan_quick(market=market.capitalize())
        return {
            "count": len(results),
            "market": market,
            "results": [
                {
                    "symbol": r["symbol"],
                    "name": r.get("name", ""),
                    "price": r.get("price", 0),
                    "volume": r.get("volume", 0),
                    "change": r.get("change", 0),
                    "rsi": r.get("rsi", 50),
                    "score": r.get("score", 0),
                }
                for r in results
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quick scan failed: {str(e)}")


@app.get("/scan/full")
def scan_full_endpoint(
    market: str = Query("us", regex="^(us|india|crypto)$"),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    min_volume: Optional[int] = Query(None, ge=0),
    min_market_cap: Optional[int] = Query(None, ge=0),
    sector: Optional[str] = Query(None),
    user=Depends(get_current_user),
):
    """
    Full scan with optional filters.
    Params: market (us/india/crypto), min_price, max_price, min_volume, min_market_cap, sector
    """
    try:
        from backend.enhanced_scanner import scan_full, filter_by_price, filter_by_volume, filter_by_market_cap, scan_by_sector

        if sector:
            results = scan_by_sector(sector)
        else:
            results = scan_full(market=market.capitalize())

        if min_price is not None:
            results = filter_by_price(results, min_price=min_price, max_price=max_price or float("inf"))
        if max_price is not None and min_price is None:
            results = filter_by_price(results, min_price=0, max_price=max_price)
        if min_volume is not None:
            results = filter_by_volume(results, min_volume=min_volume)
        if min_market_cap is not None:
            results = filter_by_market_cap(results, min_cap=min_market_cap)

        return {
            "count": len(results),
            "market": market,
            "filters": {
                "min_price": min_price,
                "max_price": max_price,
                "min_volume": min_volume,
                "min_market_cap": min_market_cap,
                "sector": sector,
            },
            "results": results[:500],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Full scan failed: {str(e)}")


@app.get("/scan/sectors")
def get_sectors_endpoint(user=Depends(get_current_user)):
    """Get available sectors."""
    try:
        from backend.enhanced_scanner import SECTORS
        return {
            "sectors": list(SECTORS.keys()),
            "details": {
                sector: len(symbols) for sector, symbols in SECTORS.items()
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get sectors: {str(e)}")


@app.get("/scan/patterns")
def scan_patterns_endpoint(
    pattern: str = Query("all", regex="^(breakout|oversold|overbought|high_volume|all)$"),
    user=Depends(get_current_user),
):
    """
    Scan for technical patterns.
    Params: pattern (breakout/oversold/overbought/high_volume/all)
    """
    try:
        from backend.enhanced_scanner import scan_technical_patterns
        results = scan_technical_patterns(pattern=pattern)
        return {
            "count": len(results),
            "pattern": pattern,
            "results": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pattern scan failed: {str(e)}")


@app.get("/scan/stocks/{symbol}")
def get_stock_detail_endpoint(
    symbol: str,
    user=Depends(get_current_user),
):
    """Get detailed information for a single stock."""
    import re

    if not isinstance(symbol, str) or not re.match(r"^[A-Z0-9.\-_]{1,15}$", symbol.upper()):
        raise HTTPException(status_code=400, detail="Invalid symbol format")

    try:
        from backend.enhanced_scanner import get_cached_data, get_rsi_for_symbol, calculate_technical_score, SECTORS

        data = get_cached_data([symbol.upper()], force_refresh=False)
        stock_data = data.get(symbol.upper())

        if not stock_data or stock_data.get("price", 0) == 0:
            raise HTTPException(status_code=404, detail=f"Stock {symbol} not found")

        rsi = get_rsi_for_symbol(symbol.upper())
        score = calculate_technical_score(stock_data, rsi)

        sector_stocks = SECTORS.get(stock_data.get("sector", "Unknown"), [])
        peers = [s for s in sector_stocks if s != symbol.upper()][:5]

        return {
            "symbol": stock_data["symbol"],
            "name": stock_data.get("name", ""),
            "price": stock_data.get("price", 0),
            "volume": stock_data.get("volume", 0),
            "change": stock_data.get("change", 0),
            "marketCap": stock_data.get("marketCap", 0),
            "sector": stock_data.get("sector", "Unknown"),
            "peRatio": stock_data.get("peRatio", 0),
            "rsi": rsi,
            "score": score,
            "peers": peers,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stock details: {str(e)}")


# --- Broker Mode Switcher Endpoints ---
@app.get("/mode")
def get_mode_info(user=Depends(get_current_user)):
    """Get current broker mode and available modes."""
    try:
        from backend.mode_switcher import get_mode_info

        return get_mode_info()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed: {str(e)}")


@app.get("/mode/validate/{mode}")
def validate_broker_mode(mode: str, user=Depends(get_current_user)):
    """Validate credentials for a specific broker mode."""
    try:
        from backend.mode_switcher import validate_broker

        return validate_broker(mode)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Validation failed: {str(e)}")


@app.post("/mode/switch/{new_mode}")
def switch_broker_mode(new_mode: str, user=Depends(get_current_user)):
    """
    Request switch to a different broker mode.

    Returns instructions for switching. Actual switch requires environment variable change.
    """
    try:
        from backend.mode_switcher import switch_mode

        return switch_mode(new_mode)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Switch failed: {str(e)}")


# --- Overlay and Marker API for Charting ---
@app.get("/chart/overlays/{symbol}")
def get_overlays(symbol: str, user=Depends(get_current_user)):
    # Input validation for symbol
    import re

    if not isinstance(symbol, str) or not re.match(r"^[A-Z0-9.\-_]{1,15}$", symbol):
        raise HTTPException(status_code=400, detail="Invalid symbol format")
    # Fetch historical OHLCV data for the symbol from trades table (or another source)
    # ...existing code...
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT timestamp, price, action FROM trades
            WHERE symbol = %s AND user_id = %s
            ORDER BY timestamp ASC LIMIT 200
        """,
            (symbol, user["user_id"]),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    # Build close price series (simulate OHLCV for overlays)
    closes = [float(r["price"]) for r in rows]
    times = [int(r["timestamp"].timestamp()) for r in rows]
    if len(closes) < 5:
        # Not enough data, fallback to demo
        now = int(time.time())
        sma = {
            "name": "SMA",
            "data": [[now - i * 60, 100 + i * 0.2] for i in range(30)],
            "type": "line",
        }
        ema = {
            "name": "EMA",
            "data": [[now - i * 60, 100 + i * 0.3] for i in range(30)],
            "type": "line",
        }
        return {"overlays": [sma, ema]}
    arr = np.array(closes)
    # Calculate SMA/EMA overlays
    sma_period = 10
    ema_period = 10
    sma_vals = [
        float(np.mean(arr[max(0, i - sma_period + 1) : i + 1])) for i in range(len(arr))
    ]
    ema_vals = []
    alpha = 2 / (ema_period + 1)
    ema = arr[0]
    for val in arr:
        ema = alpha * val + (1 - alpha) * ema
        ema_vals.append(float(ema))
    # Align overlays with timestamps
    sma_overlay = {"name": "SMA", "data": list(zip(times, sma_vals)), "type": "line"}
    ema_overlay = {"name": "EMA", "data": list(zip(times, ema_vals)), "type": "line"}
    return {"overlays": [sma_overlay, ema_overlay]}


@app.get("/chart/markers/{symbol}")
def get_markers(symbol: str, user=Depends(get_current_user)):
    # Input validation for symbol
    import re

    if not isinstance(symbol, str) or not re.match(r"^[A-Z0-9.\-_]{1,15}$", symbol):
        raise HTTPException(status_code=400, detail="Invalid symbol format")
    # Fetch real buy/sell trades for the symbol
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT timestamp, price, action FROM trades
            WHERE symbol = %s AND user_id = %s
            ORDER BY timestamp ASC LIMIT 200
        """,
            (symbol, user["user_id"]),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    markers = []
    for r in rows:
        label = r["action"].capitalize()
        color = "#0f0" if label == "Buy" else ("#f00" if label == "Sell" else "#00f")
        markers.append(
            {
                "x": int(r["timestamp"].timestamp()),
                "y": float(r["price"]),
                "label": label,
                "color": color,
            }
        )
    if not markers:
        # Fallback demo
        # ...existing code...
        now = int(time.time())
        markers = [
            {"x": now - 20 * 60, "y": 104, "label": "Buy", "color": "#0f0"},
            {"x": now - 10 * 60, "y": 108, "label": "Sell", "color": "#f00"},
        ]
    return {"markers": markers}


from fastapi import APIRouter

# ...existing code...
analytics_router = APIRouter()


# --- Advanced Analytics Endpoints (Demo Data) ---
@analytics_router.get("/analytics/pnl")
def get_pnl_curve(user=Depends(get_current_user)):
    # Input validation for user_id
    user_id = user["user_id"]
    if not isinstance(user_id, int) or user_id < 0:
        raise HTTPException(status_code=400, detail="Invalid user_id")
    conn = get_pg_connection(user_id)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user_id,),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    pnl_curve = []
    cum_pnl = 0.0
    for r in rows:
        try:
            qty = float(r["quantity"])
            price = float(r["price"])
        except Exception:
            continue
        if r["action"] == "buy":
            cum_pnl -= qty * price
        elif r["action"] == "sell":
            cum_pnl += qty * price
        pnl_curve.append({"timestamp": int(r["timestamp"].timestamp()), "pnl": cum_pnl})
    return {"pnl_curve": pnl_curve[-100:] if pnl_curve else []}


@analytics_router.get("/analytics/drawdown")
def get_drawdown_curve(user=Depends(get_current_user)):
    user_id = user["user_id"]
    if not isinstance(user_id, int) or user_id < 0:
        raise HTTPException(status_code=400, detail="Invalid user_id")
    conn = get_pg_connection(user_id)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user_id,),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    pnl = 0.0
    max_pnl = 0.0
    drawdown_curve = []
    for r in rows:
        try:
            qty = float(r["quantity"])
            price = float(r["price"])
        except Exception:
            continue
        if r["action"] == "buy":
            pnl -= qty * price
        elif r["action"] == "sell":
            pnl += qty * price
        max_pnl = max(max_pnl, pnl)
        drawdown = max_pnl - pnl
        drawdown_curve.append(
            {"timestamp": int(r["timestamp"].timestamp()), "drawdown": drawdown}
        )
    return {"drawdown_curve": drawdown_curve[-100:] if drawdown_curve else []}


@analytics_router.get("/analytics/riskreward")
def get_risk_reward(user=Depends(get_current_user)):
    # Calculate risk/reward for each closed trade (buy then sell)
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    rr = []
    open_trades = []
    for r in rows:
        if r["action"] == "buy":
            open_trades.append(r)
        elif r["action"] == "sell" and open_trades:
            buy = open_trades.pop(0)
            profit = (float(r["price"]) - float(buy["price"])) * float(r["quantity"])
            risk = abs(float(buy["price"])) * float(r["quantity"])
            ratio = profit / risk if risk else 0
            rr.append({"trade_id": r["id"], "ratio": ratio})
    return {"risk_reward": rr[-20:] if rr else []}


@analytics_router.get("/analytics/winloss")
def get_win_loss(user=Depends(get_current_user)):
    # Count win/loss trades
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    win = 0
    loss = 0
    open_trades = []
    for r in rows:
        if r["action"] == "buy":
            open_trades.append(r)
        elif r["action"] == "sell" and open_trades:
            buy = open_trades.pop(0)
            profit = (float(r["price"]) - float(buy["price"])) * float(r["quantity"])
            if profit > 0:
                win += 1
            else:
                loss += 1
    return {"win": win, "loss": loss}


@analytics_router.get("/analytics/volatility")
def get_volatility(user=Depends(get_current_user)):
    # Calculate rolling volatility (stddev of returns)
    # ...existing code...
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    prices = [float(r["price"]) for r in rows]
    times = [int(r["timestamp"].timestamp()) for r in rows]
    atr_curve = []
    window = 14
    if len(prices) > window:
        for i in range(window, len(prices)):
            returns = np.diff(prices[i - window : i + 1])
            atr = float(np.std(returns))
            atr_curve.append({"timestamp": times[i], "atr": atr})
    return {"atr_curve": atr_curve[-100:] if atr_curve else []}


@analytics_router.get("/analytics/heatmap")
def get_heatmap(user=Depends(get_current_user)):
    # Heatmap: show trade frequency by symbol and hour
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT symbol, timestamp FROM trades WHERE user_id = %s",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    # ...existing code...
    freq = defaultdict(lambda: defaultdict(int))
    for r in rows:
        symbol = r["symbol"]
        hour = r["timestamp"].hour if hasattr(r["timestamp"], "hour") else 0
        freq[symbol][hour] += 1
    heatmap = []
    for symbol, hours in freq.items():
        heatmap.append(
            {
                "name": symbol,
                "data": [{"x": f"H{h}", "y": c} for h, c in sorted(hours.items())],
            }
        )
    return {"heatmap": heatmap}


@analytics_router.get("/analytics/confidence")
def get_confidence(user=Depends(get_current_user)):
    return {"confidence": random.randint(50, 100)}


@analytics_router.get("/analytics/unrealized")
def get_unrealized_pnl(user=Depends(get_current_user)):
    now = int(time.time())
    return {
        "unrealized_curve": [
            {"timestamp": now - i * 60, "unrealized": random.uniform(-500, 500)}
            for i in range(100)
        ][::-1]
    }


@analytics_router.get("/analytics/capital")
def get_capital_usage(user=Depends(get_current_user)):
    # Capital curve: running account value (simulate from trades)
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    capital_curve = []
    capital = 10000.0  # Start with $10k demo, replace with real account if available
    for r in rows:
        qty = float(r["quantity"])
        price = float(r["price"])
        if r["action"] == "buy":
            capital -= qty * price
        elif r["action"] == "sell":
            capital += qty * price
        capital_curve.append(
            {"timestamp": int(r["timestamp"].timestamp()), "capital": capital}
        )
    return {"capital_curve": capital_curve[-100:] if capital_curve else []}


@analytics_router.get("/analytics/sector")
def get_sector_exposure(user=Depends(get_current_user)):
    sectors = ["Tech", "Finance", "Healthcare", "Energy", "Consumer"]
    return {
        "sector_exposure": [
            {"sector": s, "exposure": random.uniform(0, 1)} for s in sectors
        ]
    }


@analytics_router.get("/analytics/margin")
def get_margin_usage(user=Depends(get_current_user)):
    # Margin usage: estimate as 50% of open positions value (demo logic)
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, action, quantity, price FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    margin_curve = []
    position = 0.0
    for r in rows:
        qty = float(r["quantity"])
        price = float(r["price"])
        if r["action"] == "buy":
            position += qty * price
        elif r["action"] == "sell":
            position -= qty * price
        margin = abs(position) * 0.5  # Assume 2:1 leverage
        margin_curve.append(
            {"timestamp": int(r["timestamp"].timestamp()), "margin": margin}
        )
    return {"margin_curve": margin_curve[-100:] if margin_curve else []}


@analytics_router.get("/analytics/commission")
def get_commission_impact(user=Depends(get_current_user)):
    # Commission: sum fees from trades table if available, else demo $1/trade
    conn = get_pg_connection(user["user_id"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT timestamp, fees FROM trades WHERE user_id = %s ORDER BY timestamp ASC",
            (user["user_id"],),
        )
        rows = cur.fetchall()
    release_pg_connection(conn)
    commission_curve = []
    total_commission = 0.0
    for r in rows:
        fee = float(r["fees"]) if r["fees"] is not None else 1.0
        total_commission += fee
        commission_curve.append(
            {
                "timestamp": int(r["timestamp"].timestamp()),
                "commission": total_commission,
            }
        )
    return {"commission_curve": commission_curve[-100:] if commission_curve else []}


@analytics_router.get("/analytics/cashflow")
def get_cashflow_timeline(user=Depends(get_current_user)):
    now = int(time.time())
    return {
        "cashflow_curve": [
            {"timestamp": now - i * 60, "cashflow": random.uniform(-1000, 1000)}
            for i in range(100)
        ][::-1]
    }


@analytics_router.get("/analytics/correlation")
def get_correlation_matrix(user=Depends(get_current_user)):
    assets = ["AAPL", "GOOG", "TSLA", "MSFT", "AMZN"]
    return {
        "correlation_matrix": [
            {"name": a, "data": [{"x": b, "y": random.uniform(-1, 1)} for b in assets]}
            for a in assets
        ]
    }


app.include_router(analytics_router)
ml_predictions_router = APIRouter()


class TrainModelRequest(BaseModel):
    symbol: str
    period: Optional[str] = "2y"


class PredictPriceRequest(BaseModel):
    symbol: str
    days: int = 1


class GenerateSignalsRequest(BaseModel):
    symbol: str


@ml_predictions_router.post("/ml/train")
def ml_train_model(data: TrainModelRequest, user=Depends(get_current_user)):
    if train_model is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    result = train_model(data.symbol)
    return result


@ml_predictions_router.post("/ml/price")
def ml_predict_price(data: PredictPriceRequest, user=Depends(get_current_user)):
    if predict_price is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    result = predict_price(data.symbol, data.days)
    return {
        "symbol": result.symbol,
        "prediction_type": result.prediction_type,
        "value": result.value,
        "confidence": result.confidence,
        "timestamp": result.timestamp.isoformat(),
        "metadata": result.metadata,
    }


@ml_predictions_router.post("/ml/trend")
def ml_predict_trend(symbol: str, user=Depends(get_current_user)):
    if predict_trend is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    result = predict_trend(symbol)
    return {
        "symbol": result.symbol,
        "prediction_type": result.prediction_type,
        "value": result.value,
        "confidence": result.confidence,
        "timestamp": result.timestamp.isoformat(),
        "metadata": result.metadata,
    }


@ml_predictions_router.post("/ml/volatility")
def ml_predict_volatility(symbol: str, user=Depends(get_current_user)):
    if predict_volatility is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    result = predict_volatility(symbol)
    return {
        "symbol": result.symbol,
        "prediction_type": result.prediction_type,
        "value": result.value,
        "confidence": result.confidence,
        "timestamp": result.timestamp.isoformat(),
        "metadata": result.metadata,
    }


@ml_predictions_router.post("/ml/signals")
def ml_generate_signals(data: GenerateSignalsRequest, user=Depends(get_current_user)):
    if generate_signals is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    return generate_signals(data.symbol)


@ml_predictions_router.post("/ml/summary")
def ml_predictions_summary(symbol: str, user=Depends(get_current_user)):
    if get_predictions_summary is None:
        raise HTTPException(status_code=503, detail="ML predictions not available")
    return get_predictions_summary(symbol)


app.include_router(ml_predictions_router, prefix="/api", tags=["ml_predictions"])


@app.on_event("shutdown")
def shutdown_event():
    close_pg_db()


import asyncio

app.add_middleware(RequestValidationMiddleware)
app.include_router(health_router)
app.include_router(tick_data_router)
app.include_router(orderbook_router)

from backend.alpha_vantage_router import router as alpha_vantage_router
app.include_router(alpha_vantage_router)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict = {}

    async def connect(self, symbol: str, websocket: WebSocket):
        await websocket.accept()
        if symbol not in self.active_connections:
            self.active_connections[symbol] = []
        self.active_connections[symbol].append(websocket)

    def disconnect(self, symbol: str, websocket: WebSocket):
        if symbol in self.active_connections:
            self.active_connections[symbol].remove(websocket)
            if not self.active_connections[symbol]:
                del self.active_connections[symbol]

    async def broadcast(self, symbol: str, message: dict):
        if symbol in self.active_connections:
            for ws in self.active_connections[symbol]:
                try:
                    await ws.send_json(message)
                except Exception:
                    pass


manager = ConnectionManager()


# Demo: Simulate live price/volume for a symbol
async def price_streamer(symbol: str):
    import random, time

    while True:
        price = round(100 + random.uniform(-1, 1), 2)
        volume = random.randint(100, 1000)
        signal = random.choice(["buy", "sell", "hold"])
        await manager.broadcast(
            symbol,
            {
                "type": "price",
                "symbol": symbol,
                "price": price,
                "volume": volume,
                "signal": signal,
                "timestamp": int(time.time()),
            },
        )
        await asyncio.sleep(1)


@app.websocket("/ws/price/{symbol}")
async def websocket_price(websocket: WebSocket, symbol: str):
    await manager.connect(symbol, websocket)
    streamer_task = asyncio.create_task(price_streamer(symbol))
    try:
        while True:
            await websocket.receive_text()  # Keep connection alive
    except WebSocketDisconnect:
        manager.disconnect(symbol, websocket)
        streamer_task.cancel()
    except Exception:
        manager.disconnect(symbol, websocket)
        streamer_task.cancel()


# (Optional) WebSocket for signals only
@app.websocket("/ws/signals/{symbol}")
async def websocket_signals(websocket: WebSocket, symbol: str):
    await manager.connect(symbol, websocket)

    async def signal_streamer():
        import random, time

        while True:
            signal = random.choice(["buy", "sell", "hold"])
            await manager.broadcast(
                symbol,
                {
                    "type": "signal",
                    "symbol": symbol,
                    "signal": signal,
                    "timestamp": int(time.time()),
                },
            )
            await asyncio.sleep(2)

    streamer_task = asyncio.create_task(signal_streamer())
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(symbol, websocket)
        streamer_task.cancel()
    except Exception:
        manager.disconnect(symbol, websocket)
        streamer_task.cancel()


# ============================
# Enhanced WebSocket Manager
# ============================
class WSConnectionManager:
    def __init__(self):
        self.prices_connections: set = set()
        self.scanner_connections: set = set()
        self.analysis_connections: set = set()
        self.alerts_connections: set = set()
        self.watched_symbols: set = set()
        self.message_queues: dict = defaultdict(list)

    async def connect_prices(self, websocket: WebSocket):
        await websocket.accept()
        self.prices_connections.add(websocket)

    async def connect_scanner(self, websocket: WebSocket):
        await websocket.accept()
        self.scanner_connections.add(websocket)

    async def connect_analysis(self, websocket: WebSocket):
        await websocket.accept()
        self.analysis_connections.add(websocket)

    async def connect_alerts(self, websocket: WebSocket):
        await websocket.accept()
        self.alerts_connections.add(websocket)

    def disconnect_prices(self, websocket: WebSocket):
        self.prices_connections.discard(websocket)

    def disconnect_scanner(self, websocket: WebSocket):
        self.scanner_connections.discard(websocket)

    def disconnect_analysis(self, websocket: WebSocket):
        self.analysis_connections.discard(websocket)

    def disconnect_alerts(self, websocket: WebSocket):
        self.alerts_connections.discard(websocket)

    async def broadcast_prices(self, message: dict):
        disconnected = set()
        for ws in self.prices_connections:
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.add(ws)
        for ws in disconnected:
            self.prices_connections.discard(ws)

    async def broadcast_scanner(self, message: dict):
        disconnected = set()
        for ws in self.scanner_connections:
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.add(ws)
        for ws in disconnected:
            self.scanner_connections.discard(ws)

    async def broadcast_analysis(self, message: dict):
        disconnected = set()
        for ws in self.analysis_connections:
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.add(ws)
        for ws in disconnected:
            self.analysis_connections.discard(ws)

    async def broadcast_alerts(self, message: dict):
        disconnected = set()
        for ws in self.alerts_connections:
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.add(ws)
        for ws in disconnected:
            self.alerts_connections.discard(ws)

    def add_watched_symbol(self, symbol: str):
        self.watched_symbols.add(symbol.upper())

    def remove_watched_symbol(self, symbol: str):
        self.watched_symbols.discard(symbol.upper())

    def get_watched_symbols(self):
        return list(self.watched_symbols)


ws_manager = WSConnectionManager()


async def price_update_task(watched_symbols: list):
    import random

    while True:
        if not watched_symbols:
            await asyncio.sleep(5)
            continue
        for symbol in watched_symbols:
            price = round(100 + random.uniform(-5, 5), 2)
            change = round(random.uniform(-3, 3), 2)
            message = {
                "type": "price_update",
                "symbol": symbol,
                "price": price,
                "change": change,
                "timestamp": datetime.utcnow().isoformat(),
            }
            await ws_manager.broadcast_prices(message)
        await asyncio.sleep(5)


async def scanner_progress_task():
    import random

    while True:
        if ws_manager.scanner_connections:
            progress = random.randint(0, 100)
            message = {
                "type": "scanner_progress",
                "progress": progress,
                "status": "running" if progress < 100 else "completed",
                "timestamp": datetime.utcnow().isoformat(),
            }
            await ws_manager.broadcast_scanner(message)
        await asyncio.sleep(2)


async def analysis_progress_task():
    import random

    while True:
        if ws_manager.analysis_connections:
            for job_id, job in analysis_jobs.items():
                progress = job.get("progress", 0)
                status = job.get("status", "pending")
                message = {
                    "type": "analysis_progress",
                    "job_id": job_id,
                    "progress": progress,
                    "status": status,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                await ws_manager.broadcast_analysis(message)
        await asyncio.sleep(1)


async def send_periodic_alerts():
    import random

    alert_types = ["price_alert", "risk_warning", "trade_executed", "system_notification"]
    while True:
        if ws_manager.alerts_connections:
            alert_type = random.choice(alert_types)
            message = {
                "type": "alert",
                "alert_type": alert_type,
                "message": f"System alert: {alert_type}",
                "timestamp": datetime.utcnow().isoformat(),
            }
            await ws_manager.broadcast_alerts(message)
        await asyncio.sleep(10)


@app.on_event("startup")
async def start_ws_background_tasks():
    task1 = asyncio.create_task(price_update_task(ws_manager.get_watched_symbols()))
    task2 = asyncio.create_task(scanner_progress_task())
    task3 = asyncio.create_task(analysis_progress_task())
    task4 = asyncio.create_task(send_periodic_alerts())


@app.websocket("/ws/prices")
async def websocket_prices(websocket: WebSocket):
    await ws_manager.connect_prices(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "watch":
                    symbol = msg.get("symbol")
                    if symbol:
                        ws_manager.add_watched_symbol(symbol)
                    await websocket.send_json({"type": "ok", "message": "Watching symbol"})
                elif msg.get("type") == "unwatch":
                    symbol = msg.get("symbol")
                    if symbol:
                        ws_manager.remove_watched_symbol(symbol)
                    await websocket.send_json({"type": "ok", "message": "Unwatched symbol"})
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        ws_manager.disconnect_prices(websocket)
    except Exception:
        ws_manager.disconnect_prices(websocket)


@app.websocket("/ws/scanner")
async def websocket_scanner(websocket: WebSocket):
    await ws_manager.connect_scanner(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_scanner(websocket)
    except Exception:
        ws_manager.disconnect_scanner(websocket)


@app.websocket("/ws/analysis")
async def websocket_analysis(websocket: WebSocket):
    await ws_manager.connect_analysis(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_analysis(websocket)
    except Exception:
        ws_manager.disconnect_analysis(websocket)


@app.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket):
    await ws_manager.connect_alerts(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_alerts(websocket)
    except Exception:
        ws_manager.disconnect_alerts(websocket)


ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# List of all algorithm functions
ALGO_FUNCS = [
    support_resistance,
    pivot_points,
    fibonacci_retracement,
    fibonacci_extension,
    camarilla_pivot_points,
    woodie_pivot_points,
    demark_pivot_points,
    gann_fan,
    gann_square,
    andrews_pitchfork,
    market_profile,
    supply_demand_zones,
    order_blocks,
    fair_value_gap,
    volume_profile_vpvr,
    anchored_vwap,
    heikin_ashi,
    renko_charts,
    kagi_charts,
    point_figure,
    zig_zag_indicator,
    elder_impulse_system,
    darvas_box,
    ttm_squeeze,
    alligator_indicator,
    accelerator_oscillator,
    awesome_oscillator,
    fractals,
    mcclellan_oscillator,
    advance_decline_line,
    hurst_exponent,
    # ...add more as implemented
]

TESTDATA_DIR = os.path.join(os.path.dirname(__file__), "../testdata")


def load_testdata(filename):
    with open(os.path.join(TESTDATA_DIR, filename), "r") as f:
        # ...existing code...
        return json.load(f)


@app.on_event("startup")
def startup_event():
    if os.getenv("SKIP_DB_INIT", "").lower() in {"1", "true", "yes"}:
        return
    init_pg_db()


@app.get("/")
def read_root():
    return {"message": "Trading backend running"}


# --- Pydantic Models ---
class OHLCVData(BaseModel):
    open: List[float]
    high: List[float]
    low: List[float]
    close: List[float]
    volume: List[float]


class AlgoConfig(BaseModel):
    support_resistance_window: int = 10
    pivot_points_lookback: int = 2
    # Add more algorithm parameters as needed


class TradeRequest(BaseModel):
    symbol: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)
    side: str = Field(..., pattern="^(buy|sell)$")
    order_type: Optional[str] = Field("market")
    time_in_force: Optional[str] = Field("gtc")
    data: OHLCVData
    broker: Optional[str] = Field("paper")
    # Add more fields as needed


class TradeResponse(BaseModel):
    action: str
    consensus: float
    signals: List[str]
    buy_count: int
    sell_count: int
    hold_count: int
    order_result: Optional[dict]


class SettingsRequest(BaseModel):
    auto_rebalance: Optional[bool]
    notification_email: Optional[EmailStr]
    risk_limit: Optional[float]
    trade_size: Optional[float]
    max_order_size: Optional[float]
    daily_trade_limit: Optional[int]
    position_limit: Optional[int]
    max_profit: Optional[float]
    max_loss: Optional[float]
    algo_config: Optional[AlgoConfig]
    broker: Optional[str] = None  # paper, alpaca, binance, ib


class SettingsResponse(BaseModel):
    auto_rebalance: Optional[bool]
    notification_email: Optional[EmailStr]
    risk_limit: Optional[float]
    trade_size: Optional[float]
    max_order_size: Optional[float]
    daily_trade_limit: Optional[int]
    position_limit: Optional[int]
    max_profit: Optional[float]
    max_loss: Optional[float]
    algo_config: Optional[AlgoConfig]


class AccountInfo(BaseModel):
    alpaca: Optional[dict]
    binance: Optional[dict]
    ib: Optional[dict]
    aggregate: Optional[dict]


class PortfolioResponse(BaseModel):
    value: float
    positions: List[dict]


class NewsSignal(BaseModel):
    id: int
    sentiment: str
    score: float
    source: str
    raw_text: str


class AnalyticsResponse(BaseModel):
    pnl: float
    drawdown: float
    win_rate: float
    trade_count: int
    best_trade: dict
    worst_trade: dict


class AlertResponse(BaseModel):
    id: int
    type: str
    message: str


class RiskDashboard(BaseModel):
    exposure: float
    var: float
    max_drawdown: float
    leverage: float
    margin_level: float


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class NotifyLoginRequest(BaseModel):
    email: EmailStr


# Store settings in memory for demo (replace with DB in prod)
user_settings = {
    "max_order_size": 10000.0,
    "daily_trade_limit": 10,
    "position_limit": 5,
    "max_profit": 5000.0,
    "max_loss": 2000.0,
    "algo_config": AlgoConfig().dict(),
}


@app.post("/settings")
def update_settings(settings: SettingsRequest):
    warned = []

    # Broker selection validation
    if settings.broker:
        requested_broker = str(settings.broker).lower()
        valid_brokers = ["paper", "alpaca", "binance", "ib"]
        if requested_broker not in valid_brokers:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid broker. Must be one of: {', '.join(valid_brokers)}",
            )

        # Validate API credentials for real money brokers
        if requested_broker == "alpaca":
            if not os.getenv("ALPACA_API_KEY"):
                warned.append("⚠️ Alpaca: API_KEY not configured")
        elif requested_broker == "binance":
            if not os.getenv("BINANCE_API_KEY"):
                warned.append("⚠️ Binance: API_KEY not configured")
        elif requested_broker == "ib":
            if not os.getenv("IB_HOST"):
                warned.append("⚠️ IB: HOST not configured")

        # Log broker change request
        import logging

        logger = logging.getLogger("main")
        logger.warning(f"Broker switch requested to: {requested_broker}")
        if requested_broker != "paper":
            logger.warning(
                f"⚠️ LIVE TRADING MODE ACTIVATED ON {requested_broker.upper()}"
            )

    # Update settings
    for k, v in settings.dict(exclude_unset=True).items():
        if k == "broker":
            continue  # Skip broker field, it's for display only
        elif k == "algo_config" and v is not None:
            user_settings["algo_config"].update(v)
        elif v is not None:
            user_settings[k] = v

    # Return settings with broker info
    current_broker = os.getenv("BROKER", "paper").lower()
    response = dict(user_settings)
    response.update(
        {
            "current_broker": current_broker,
            "requested_broker": settings.broker or current_broker,
            "mode": "paper"
            if (settings.broker or current_broker) == "paper"
            else "live",
            "warnings": warned,
            "note": "Broker changes require setting BROKER env variable and restarting service",
        }
    )
    return response


@app.post("/trade")
def run_trade(data: TradeRequest, user=Depends(get_current_user)):
    import logging

    logger = logging.getLogger("trade_data")
    try:
        # --- Position Sizing Logic ---
        account_info = get_account_analytics()  # Default to Alpaca for sizing
        balance = (
            account_info["cash"] if account_info and "cash" in account_info else 10000.0
        )
        risk_limit = user_settings.get("risk_limit", 0.01)
        trade_size = user_settings.get("trade_size", None)
        stop_loss_pct = user_settings.get("stop_loss_pct", 0.01)
        take_profit_pct = user_settings.get("take_profit_pct", 0.02)

        # --- Robust OHLCV Data Validation ---
        ohlcv = data.data
        min_len = 2
        if not ohlcv:
            logger.error("Missing OHLCV data in trade request.")
            raise HTTPException(status_code=400, detail="Missing OHLCV data.")
        for field in ["open", "high", "low", "close", "volume"]:
            arr = getattr(ohlcv, field, None)
            if (
                not isinstance(arr, list)
                or len(arr) < min_len
                or not all(isinstance(x, (int, float)) for x in arr)
            ):
                logger.error(f"Invalid or insufficient OHLCV field: {field}")
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient or invalid OHLCV data for field: {field}",
                )

        # Calculate position size if not provided
        price = ohlcv.close[-1]
        if not trade_size:
            trade_size = balance * risk_limit
        quantity = data.quantity if data.quantity else round(trade_size / price, 4)

        # --- Stop-Loss and Take-Profit Logic ---
        stop_loss = None
        take_profit = None
        if data.side == "buy":
            stop_loss = round(price * (1 - stop_loss_pct), 2)
            take_profit = round(price * (1 + take_profit_pct), 2)
        elif data.side == "sell":
            stop_loss = round(price * (1 + stop_loss_pct), 2)
            take_profit = round(price * (1 - take_profit_pct), 2)

        # Enforce trade limits
        if quantity > user_settings.get("max_order_size", float("inf")):
            logger.error(
                f"Order size {quantity} exceeds max_order_size: {user_settings['max_order_size']}"
            )
            raise HTTPException(
                status_code=400,
                detail=f"Order size exceeds max_order_size: {user_settings['max_order_size']}",
            )

        # For demo, count trades today and positions (replace with real logic)
        conn = get_pg_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM trades WHERE DATE(timestamp) = CURRENT_DATE"
            )
            daily_trades = cur.fetchone()[0]
            cur.execute("""
                SELECT COUNT(*) FROM (
                    SELECT symbol, SUM(CASE WHEN action='buy' THEN quantity ELSE 0 END) - SUM(CASE WHEN action='sell' THEN quantity ELSE 0 END) AS net_qty
                    FROM trades
                    GROUP BY symbol
                    HAVING net_qty > 0
                ) AS open_pos
            """)
            open_positions = cur.fetchone()[0]
            cur.execute(
                "SELECT COALESCE(SUM(CASE WHEN action='sell' THEN quantity*price ELSE 0 END),0) - COALESCE(SUM(CASE WHEN action='buy' THEN quantity*price ELSE 0 END),0) FROM trades WHERE DATE(timestamp) = CURRENT_DATE"
            )
            pnl = cur.fetchone()[0]
            total_profit = pnl if pnl > 0 else 0
            total_loss = -pnl if pnl < 0 else 0
        release_pg_connection(conn)
        if daily_trades >= user_settings.get("daily_trade_limit", float("inf")):
            logger.error("Daily trade limit reached.")
            raise HTTPException(status_code=400, detail="Daily trade limit reached.")
        if open_positions >= user_settings.get("position_limit", float("inf")):
            logger.error("Position limit reached.")
            raise HTTPException(status_code=400, detail="Position limit reached.")
        if (
            user_settings.get("max_profit") is not None
            and total_profit >= user_settings["max_profit"]
        ):
            logger.error("Max profit target reached.")
            raise HTTPException(status_code=400, detail="Max profit target reached.")
        if (
            user_settings.get("max_loss") is not None
            and total_loss >= user_settings["max_loss"]
        ):
            logger.error("Max loss limit reached.")
            raise HTTPException(status_code=400, detail="Max loss limit reached.")

        algo_config = user_settings.get("algo_config", {})
        signals = []
        try:
            signals = [algo({**ohlcv.dict(), **algo_config}) for algo in ALGO_FUNCS]
        except Exception as e:
            logger.error(f"Error in signal generation: {str(e)}")
            raise HTTPException(
                status_code=422, detail=f"Error in signal generation: {str(e)}"
            )
        buy_count = signals.count("buy")
        sell_count = signals.count("sell")
        hold_count = signals.count("hold")
        total = len(signals)
        if total == 0:
            logger.error("No trading algorithms available.")
            raise HTTPException(
                status_code=400, detail="No trading algorithms available."
            )
        action = "hold"
        consensus = 0.0
        if buy_count / total >= 0.8:
            action = "buy"
            consensus = buy_count / total
        elif sell_count / total >= 0.8:
            action = "sell"
            consensus = sell_count / total

        order_result = None
        broker = getattr(data, "broker", "alpaca")
        if action in ["buy", "sell"]:
            order_result = submit_order(
                symbol=data.symbol,
                qty=quantity,
                side=action,
                order_type=data.order_type,
                time_in_force=data.time_in_force,
                stop_loss=stop_loss,
                take_profit=take_profit,
                broker=broker,
            )

        conn = get_pg_connection()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO trades (timestamp, symbol, action, quantity, price, order_type, consensus, signals) VALUES (NOW(), %s, %s, %s, %s, %s, %s, %s)",
                (
                    data.symbol,
                    action,
                    quantity,
                    price,
                    data.order_type,
                    consensus,
                    json.dumps(signals),
                ),
            )
            conn.commit()
        release_pg_connection(conn)
        return {
            "action": action,
            "consensus": consensus,
            "signals": signals,
            "buy_count": buy_count,
            "sell_count": sell_count,
            "hold_count": hold_count,
            "order_result": order_result,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Trade execution failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Trade execution failed: {str(e)}")


@app.get("/trades")
async def get_trades(
    user=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    try:
        r = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            db=0,
        )
        cache_key = f"trades:{user['user_id']}:{limit}:{offset}"
        cached = r.get(cache_key)
        if cached:
            return json.loads(cached)
        conn = get_pg_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM trades WHERE user_id = %s ORDER BY id DESC LIMIT %s OFFSET %s",
                (user["user_id"], limit, offset),
            )
            trades = cur.fetchall()
        release_pg_connection(conn)
        result = [dict(row) for row in trades]
        r.setex(cache_key, 60, json.dumps(result))  # Cache for 60 seconds
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch trades: {str(e)}")


@app.get("/portfolio")
def get_portfolio(user=Depends(get_current_user)):
    try:
        selected_broker = os.getenv("BROKER", "paper").lower()
        if selected_broker == "paper":
            portfolio = get_paper_account_analytics()
        else:
            portfolio = get_account_analytics()
        if not portfolio:
            raise HTTPException(
                status_code=502, detail="No broker portfolio available."
            )
        return {
            "value": portfolio.get("portfolio_value", 0),
            "positions": portfolio.get("positions", []),
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch portfolio: {str(e)}"
        )


@app.get("/account")
def get_account_details(user=Depends(get_current_user)):
    try:
        selected_broker = os.getenv("BROKER", "paper").lower()
        alpaca = (
            get_account_analytics() if selected_broker in {"alpaca", "all"} else None
        )
        binance = (
            get_binance_account_analytics()
            if selected_broker in {"binance", "all"}
            else None
        )
        ib = get_ib_account_analytics() if selected_broker in {"ib", "all"} else None
        paper = get_paper_account_analytics() if selected_broker == "paper" else None
        if not alpaca and not binance and not ib and not paper:
            raise HTTPException(
                status_code=502, detail="No broker analytics available."
            )
        result = {
            "alpaca": alpaca,
            "binance": binance,
            "ib": ib,
            "paper": paper,
            "aggregate": None,
        }
        if alpaca and binance and ib:

            def safe_add(*args):
                return sum(x for x in args if x is not None)

            aggregate = {
                "total_money": safe_add(
                    alpaca.get("total_money"),
                    binance.get("total_money"),
                    ib.get("total_money"),
                ),
                "total_profit": safe_add(
                    alpaca.get("total_profit"),
                    binance.get("total_profit"),
                    ib.get("total_profit"),
                ),
                "total_loss": safe_add(
                    alpaca.get("total_loss"),
                    binance.get("total_loss"),
                    ib.get("total_loss"),
                ),
                "net_difference": safe_add(
                    alpaca.get("net_difference"),
                    binance.get("net_difference"),
                    ib.get("net_difference"),
                ),
                "commission_paid": safe_add(
                    alpaca.get("commission_paid"),
                    binance.get("commission_paid"),
                    ib.get("commission_paid"),
                ),
            }
            result["aggregate"] = aggregate
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch account analytics: {str(e)}"
        )


@app.get("/news")
def get_news_signals():
    # Example static news signals, replace with real logic
    return [
        {
            "id": 1,
            "sentiment": "positive",
            "score": 0.8,
            "source": "Reuters",
            "raw_text": "AAPL beats earnings expectations.",
        },
        {
            "id": 2,
            "sentiment": "negative",
            "score": -0.6,
            "source": "YouTube",
            "raw_text": "TSLA faces regulatory scrutiny.",
        },
    ]


@app.get("/analytics")
def get_analytics(user=Depends(get_current_user)):
    try:
        conn = get_pg_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM trades")
            trade_count = cur.fetchone()[0]
            cur.execute(
                "SELECT symbol, MAX(quantity*price) as profit FROM trades WHERE action='sell' GROUP BY symbol ORDER BY profit DESC LIMIT 1"
            )
            best = cur.fetchone()
            cur.execute(
                "SELECT symbol, MIN(quantity*price) as loss FROM trades WHERE action='sell' GROUP BY symbol ORDER BY loss ASC LIMIT 1"
            )
            worst = cur.fetchone()
            cur.execute(
                "SELECT COALESCE(SUM(CASE WHEN action='sell' THEN quantity*price ELSE 0 END),0) - COALESCE(SUM(CASE WHEN action='buy' THEN quantity*price ELSE 0 END),0) FROM trades"
            )
            pnl = cur.fetchone()[0]
        release_pg_connection(conn)
        return {
            "pnl": pnl,
            "drawdown": None,  # Add real drawdown logic if needed
            "win_rate": None,  # Add win rate logic if needed
            "trade_count": trade_count,
            "best_trade": {"symbol": best[0], "profit": best[1]} if best else {},
            "worst_trade": {"symbol": worst[0], "loss": worst[1]} if worst else {},
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch analytics: {str(e)}"
        )


@app.get("/alerts")
def get_alerts():
    # Example alerts, replace with real alert logic
    return [
        {"id": 1, "type": "risk", "message": "Portfolio drawdown exceeds 5%"},
        {"id": 2, "type": "news", "message": "BTC volatility spike detected"},
    ]


@app.get("/risk")
def get_risk_dashboard(user=Depends(get_current_user)):
    # Example risk metrics, replace with real calculations
    return {
        "exposure": 0.65,
        "var": 2500,
        "max_drawdown": 0.12,
        "leverage": 1.5,
        "margin_level": 0.3,
    }


@app.get("/settings")
def get_settings(user=Depends(get_current_user)):
    current_broker = os.getenv("BROKER", "paper").lower()
    skip_db = os.getenv("SKIP_DB_INIT", "").lower() in {"1", "true", "yes"}
    return {
        "auto_rebalance": True,
        "notification_email": "user@example.com",
        "risk_limit": 0.1,
        "trade_size": 1000,
        "current_broker": current_broker,
        "available_brokers": ["paper", "alpaca", "binance", "ib"],
        "mode": "paper" if current_broker == "paper" else "live",
        "skip_db_init": skip_db,
    }


@app.get("/alerts/persisted")
def get_persisted_alerts(
    user=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM alerts WHERE user_id = %s ORDER BY timestamp DESC LIMIT %s OFFSET %s",
            (user["user_id"], limit, offset),
        )
        alerts = cur.fetchall()
    release_pg_connection(conn)
    return [dict(a) for a in alerts]


@app.post("/alerts")
def create_alert(type: str, message: str, user=Depends(get_current_user)):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO alerts (timestamp, type, message, user_id) VALUES (NOW(), %s, %s, %s)",
            (type, message, user["user_id"]),
        )
        conn.commit()
    release_pg_connection(conn)
    return {"status": "created"}


@app.get("/portfolio/snapshots")
def get_portfolio_snapshots(
    user=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM portfolio_snapshots WHERE user_id = %s ORDER BY timestamp DESC LIMIT %s OFFSET %s",
            (user["user_id"], limit, offset),
        )
        snaps = cur.fetchall()
    release_pg_connection(conn)
    return [dict(s) for s in snaps]


@app.post("/portfolio/snapshots")
def create_portfolio_snapshot(portfolio: dict, user=Depends(get_current_user)):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO portfolio_snapshots (timestamp, user_id, portfolio) VALUES (NOW(), %s, %s)",
            (user["user_id"], json.dumps(portfolio)),
        )
        conn.commit()
    release_pg_connection(conn)
    return {"status": "snapshot saved"}


@app.get("/settings/persisted")
def get_persisted_settings(user=Depends(get_current_user)):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT key, value FROM settings WHERE user_id = %s", (user["user_id"],)
        )
        settings = cur.fetchall()
    release_pg_connection(conn)
    return [dict(s) for s in settings]


@app.post("/settings/persisted")
def set_persisted_setting(key: str, value: str, user=Depends(get_current_user)):
    conn = get_pg_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO settings (user_id, key, value) VALUES (%s, %s, %s) ON CONFLICT (user_id, key) DO UPDATE SET value = EXCLUDED.value",
            (user["user_id"], key, value),
        )
        conn.commit()
    release_pg_connection(conn)
    return {"status": "setting saved"}


@app.post("/auth/login")
async def auth_login(data: LoginRequest):
    email = data.email.strip().lower()
    password = data.password
    user = get_user_by_email(email)
    if not user:
        # Prevent timing attacks
        bcrypt.hashpw(password.encode(), bcrypt.gensalt())
        raise HTTPException(status_code=401, detail="Invalid credentials")
    (
        user_id,
        user_email,
        password_hash,
        role,
        is_active,
        last_login,
        failed_attempts,
        locked_until,
    ) = user
    if not is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    if locked_until and locked_until > datetime.utcnow():
        raise HTTPException(
            status_code=403, detail=f"Account locked until {locked_until}"
        )
    if not bcrypt.checkpw(password.encode(), password_hash.encode()):
        failed_attempts = (failed_attempts or 0) + 1
        update_login_failure(user_id, failed_attempts)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    update_login_success(user_id)
    token = create_jwt_token(user_email, user_id, role)
    return {
        "token": token,
        "user": {
            "id": user_id,
            "email": user_email,
            "role": role,
            "last_login": last_login,
        },
    }


@app.post("/notify-login")
async def notify_login(
    data: NotifyLoginRequest, request: Request, user=Depends(get_current_user)
):
    email = data.email
    login_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    msg = f"🔐 Login Alert\nUser: {email}\nTime: {login_time}\nIP: {request.client.host if hasattr(request, 'client') else 'unknown'}"
    send_email(msg)
    send_telegram(msg)
    DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK")
    if DISCORD_WEBHOOK:
        # ...existing code...
        requests.post(DISCORD_WEBHOOK, json={"content": msg})
    import logging

    logger = logging.getLogger("main")
    logger.info(f"Login notification sent: {msg}")
    return {"status": "notified"}
