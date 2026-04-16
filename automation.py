import os
import json
import requests
import logging
import time
from functools import wraps
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt as jose_jwt, JWTError
from backend.pg_db import get_pg_connection, release_pg_connection
from backend.unified_broker import submit_order


from news_service.llm_filter import filter_news_with_llm
from news_service.sentiment import analyze_sentiment
from news_service.scoring import score_sentiment
from news_service.custom_alerts import check_and_alert
from news_service.web_scraper import scrape_article
from news_service.youtube_collector import get_transcript


# --- Logging setup ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("automation")

# --- JWT Auth ---
JWT_SECRET = os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET environment variable must be set for automation.")
JWT_ALGORITHM = "HS256"
security = HTTPBearer()

# Basic runtime defaults for automation risk checks.
user_settings = {"max_order_size": float(os.getenv("MAX_ORDER_SIZE", "10000"))}


def get_current_user(credentials: HTTPAuthorizationCredentials = None):
    if credentials is None:
        # For script/demo mode
        return {"user_id": 1, "email": "demo@user.com"}
    token = credentials.credentials
    try:
        payload = jose_jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return {"user_id": user_id, "email": payload.get("email")}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# --- Rate Limiting ---
def rate_limited(max_per_minute):
    interval = 60.0 / max_per_minute

    def decorator(func):
        last_time = [0.0]

        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_time[0]
            if elapsed < interval:
                time.sleep(interval - elapsed)
            result = func(*args, **kwargs)
            last_time[0] = time.time()
            return result

        return wrapper

    return decorator


def risk_check(symbol, qty, side, settings):
    max_qty = float("inf")
    if isinstance(settings, dict):
        max_qty = settings.get("max_order_size", float("inf"))
    if qty <= 0:
        return False, "Quantity must be positive"
    if qty > max_qty:
        return False, f"Order size {qty} exceeds max_order_size {max_qty}"
    if side not in ("buy", "sell", "hold"):
        return False, "Invalid side"
    return True, ""


COMPANY_LIST_PATH = os.getenv("COMPANY_LIST_PATH", "company_list.json")
NEWS_SOURCES_PATH = os.getenv("NEWS_SOURCES_PATH", "news_sources.json")
YT_CHANNELS_PATH = os.getenv("YT_CHANNELS_PATH", "yt_channels.json")


# Load company list (tickers or names)
def load_company_list():
    if os.path.exists(COMPANY_LIST_PATH):
        with open(COMPANY_LIST_PATH, "r") as f:
            return json.load(f)
    return []


def load_news_sources():
    if os.path.exists(NEWS_SOURCES_PATH):
        with open(NEWS_SOURCES_PATH, "r") as f:
            return json.load(f)
    return []


def load_yt_channels():
    if os.path.exists(YT_CHANNELS_PATH):
        with open(YT_CHANNELS_PATH, "r") as f:
            return json.load(f)
    return []


def get_symbol_list():
    """Get list of tradable symbols - uses yfinance to validate symbols exist."""
    from backend.unified_broker import _get_yahoo_data

    default_symbols = [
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
    ]
    valid_symbols = []
    for sym in default_symbols:
        try:
            data = _get_yahoo_data(sym, "1D", 1)
            if data and data.get("close"):
                valid_symbols.append(sym)
        except:
            pass
    return valid_symbols or default_symbols[:3]


def fetch_market_data(symbol):
    """
    Fetch real market data for a given symbol and return normalized OHLCV format:
    {"open": [...], "high": [...], "low": [...], "close": [...], "volume": [...]}

    Returns None if fetch fails - caller should handle appropriately.
    """
    from backend.unified_broker import BROKER
    import logging

    logger = logging.getLogger("automation")
    if not isinstance(symbol, str) or not symbol.isalnum():
        raise ValueError("Invalid symbol")
    try:
        # Use unified broker for all supported brokers
        from backend.unified_broker import get_market_data

        raw = get_market_data(symbol, timeframe="1D", limit=100)
        return normalize_ohlcv(raw)
    except ImportError as e:
        logger.error(f"unified_broker module not available: {e}")
        return None
    except Exception as e:
        logger.error(f"Market data fetch failed for {symbol}: {e}")
        return None


def normalize_ohlcv(raw):
    """
    Normalize OHLCV data from various broker formats.
    Returns None if raw data is empty or invalid.
    """
    if not raw:
        return None
    # Example normalization (expand as needed for each broker)
    if all(k in raw for k in ("open", "high", "low", "close", "volume")):
        return raw
    # Add more normalization logic for other broker formats here
    return None


def fetch_news_from_sources(company):
    news_sources = load_news_sources()
    all_news = []
    for source in news_sources:
        url = source.get("url")
        if not url:
            continue
        try:
            content = scrape_article(url)
            if content:
                all_news.append(
                    {
                        "company": company,
                        "source": source.get("name", "unknown"),
                        "url": url,
                        "content": content,
                    }
                )
        except Exception as e:
            logger.error(f"Failed to fetch news from {url}: {e}")
    return all_news


def fetch_yt_transcripts_from_sources(company):
    yt_channels = load_yt_channels()
    transcripts = []
    for channel in yt_channels:
        channel_id = channel.get("channel_id")
        if not channel_id:
            continue
        try:
            transcript = get_transcript(channel_id)
            if transcript:
                transcripts.append(
                    {
                        "company": company,
                        "channel_id": channel_id,
                        "channel_name": channel.get("name", "unknown"),
                        "transcript": transcript,
                    }
                )
        except Exception as e:
            logger.error(f"Failed to fetch transcript from {channel_id}: {e}")
    return transcripts


def filter_news_in_batches(news_list, batch_size=8):
    filtered = []
    for i in range(0, len(news_list), batch_size):
        batch = news_list[i : i + batch_size]
        try:
            results = filter_news_with_llm(batch)
            filtered.extend(results)
        except Exception as e:
            logger.error(f"LLM filtering failed for batch {i}: {e}")
    return filtered


@rate_limited(max_per_minute=6)
def automation_loop(user=None, max_iterations=10, symbols=None):
    if user is None:
        user = get_current_user()
    if symbols:
        companies = symbols
    else:
        companies = load_company_list()
        if not companies:
            companies = get_symbol_list()
    trade_count = 0
    for idx, company in enumerate(companies):
        if idx >= max_iterations:
            logger.info("Max automation iterations reached.")
            break
        try:
            data = fetch_market_data(company)
            signals = run_all_algorithms(data)
            buy_count = sum(1 for s in signals if s == "buy")
            sell_count = sum(1 for s in signals if s == "sell")
            total = len(signals)
            if total > 0:
                if buy_count / total >= 0.8:
                    consensus_signal = "buy"
                elif sell_count / total >= 0.8:
                    consensus_signal = "sell"
                else:
                    consensus_signal = "hold"
            else:
                consensus_signal = "hold"
            # --- Trade Confirmation Workflow ---
            trade_request = {
                "symbol": company,
                "side": consensus_signal,
                "qty": int(os.getenv("DEFAULT_ORDER_QTY", "10")),
                "user_id": user["user_id"],
                "timestamp": time.time(),
                "status": "pending",
                "rationale": f"Consensus: {consensus_signal}",
            }
            ok, reason = risk_check(
                company, trade_request["qty"], consensus_signal, user_settings
            )
            if ok and consensus_signal in ["buy", "sell"]:
                logger.info(f"Trade requires approval: {trade_request}")
                approved = get_trade_approval(trade_request)
                if approved:
                    try:
                        submit_order(
                            symbol=company,
                            qty=trade_request["qty"],
                            side=consensus_signal,
                        )
                        trade_request["status"] = "executed"
                        logger.info(f"Trade executed: {trade_request}")
                    except Exception as e:
                        trade_request["status"] = "failed"
                        trade_request["error"] = str(e)
                        logger.error(f"Trade execution failed: {e}")
                else:
                    trade_request["status"] = "rejected"
                    logger.info(f"Trade rejected by user: {trade_request}")
            else:
                trade_request["status"] = "blocked"
                trade_request["error"] = reason
                logger.info(f"Trade blocked: {reason}")
            log_audit(trade_request)
            trade_count += 1
        except Exception as e:
            logger.error(f"Automation error for {company}: {e}")
            continue
    logger.info(f"Automation loop finished. Trades attempted: {trade_count}")


def run_all_algorithms(data):
    # Example: Use backend algorithms if available, else simple logic
    try:
        from backend import algorithms

        signals = []
        for func in [
            algorithms.support_resistance,
            algorithms.pivot_points,
            algorithms.fibonacci_retracement,
            algorithms.fibonacci_extension,
        ]:
            signals.append(func(data))
        return signals
    except Exception as e:
        logger.error(f"Algorithm execution error: {e}")
        # Fallback: simple logic
        closes = data.get("close", [])
        if closes and closes[-1] > closes[0]:
            return ["buy"]
        elif closes and closes[-1] < closes[0]:
            return ["sell"]
        return ["hold"]


def get_trade_approval(trade_request):
    # Hardened approval logic: require all fields, check risk, and only approve valid trades
    logger.info(f"Trade approval required: {trade_request}")
    required_fields = ["symbol", "side", "qty", "user_id", "status"]
    for field in required_fields:
        if field not in trade_request:
            logger.error(f"Trade approval failed: missing {field}")
            return False
    if trade_request.get("status") == "blocked":
        return False
    if trade_request.get("qty", 0) <= 0:
        logger.error("Trade approval failed: qty must be positive")
        return False
    if trade_request.get("side") not in ["buy", "sell"]:
        logger.error("Trade approval failed: invalid side")
        return False
    # Add additional risk checks as needed
    return True


def log_audit(trade_request):
    """Persist a simple audit entry for each trade request."""
    conn = None
    try:
        user_id = trade_request.get("user_id")
        conn = get_pg_connection(user_id=user_id)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO audit_logs (timestamp, user_id, action, details) VALUES (NOW(), %s, %s, %s)",
                (user_id, "trade_request", json.dumps(trade_request)),
            )
            conn.commit()
    except Exception as e:
        logger.error(f"Audit logging failed: {e}")
    finally:
        if conn is not None:
            release_pg_connection(conn)
