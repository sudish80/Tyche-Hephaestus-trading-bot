"""
Multi-Agent Stock Analysis System
5-Phase comprehensive stock analysis with parallel agents
"""

import os
import sys
import logging
import json
import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from abc import ABC, abstractmethod
import warnings

warnings.filterwarnings("ignore")

import yfinance as yf
from tqdm import tqdm

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("multi_agent_stock_system.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("multi_agent_stock_system")


# ============ CONFIGURATION ============


@dataclass
class SystemConfig:
    """Main configuration for the multi-agent system"""

    # Phase 1: Universe Selection Filters
    min_market_cap: float = 150_000_000  # $150M
    min_volume: int = 150_000  # 150k
    min_price: float = 3.0  # $3

    # Phase 3: Supervisor thresholds
    min_score: float = 82.0
    min_upside: float = 12.0  # 12%
    max_risk: float = 45.0  # 45%

    # Phase 4: Portfolio
    max_positions: int = 10
    max_correlation: float = 0.7

    # Phase weights (must sum to 100)
    weight_technical: float = 32.0
    weight_fundamental: float = 25.0
    weight_sentiment: float = 18.0
    weight_graph: float = 15.0
    weight_risk: float = 10.0

    # Agent require
    min_agents_positive: int = 4
    max_parallel_workers: int = 6

    # Risk
    var_confidence: float = 0.95
    monte_carlo_simulations: int = 10000

    # Execution
    use_paper_trading: bool = True

    def __post_init__(self):
        total = (
            self.weight_technical
            + self.weight_fundamental
            + self.weight_sentiment
            + self.weight_graph
            + self.weight_risk
        )
        if total != 100.0:
            raise ValueError(f"Weights must sum to 100, got {total}")


# ============ DATA CLASSES ============


@dataclass
class StockData:
    """Complete stock data container"""

    symbol: str
    name: str
    sector: str
    industry: str

    # Market data
    price: float
    volume: int
    market_cap: float
    avg_volume: float
    beta: float

    # Price history
    history: pd.DataFrame

    # Financial data
    income_stmt: Dict = field(default_factory=dict)
    balance_sheet: Dict = field(default_factory=dict)
    cash_flow: Dict = field(default_factory=dict)

    # Analyst data
    target_price: float = 0.0
    recommendations: Dict = field(default_factory=dict)

    # News/Sentiment
    news: List[Dict] = field(default_factory=list)
    sentiment_score: float = 0.0

    # Derived
    upside: float = 0.0

    @property
    def is_valid(self) -> bool:
        return self.market_cap > 0 and self.volume > 0 and self.price >= 3.0


@dataclass
class AgentResult:
    """Result from a single agent analysis"""

    agent_name: str
    symbol: str
    score: float  # 0-100
    signal: str  # buy/hold/sell
    positive: bool

    # Details
    details: Dict = field(default_factory=dict)
    confidence: float = 0.0
    reasoning: str = ""

    error: Optional[str] = None


@dataclass
class SupervisorResult:
    """Result from supervisor agent"""

    symbol: str
    final_score: float

    # Breakdown
    technical_score: float = 0.0
    fundamental_score: float = 0.0
    sentiment_score: float = 0.0
    graph_score: float = 0.0
    risk_score: float = 0.0

    # Decision
    recommendation: str = "hold"
    upside_pct: float = 0.0
    riskRating: str = "unknown"

    # Agent results
    agent_results: List[AgentResult] = field(default_factory=list)

    # Filters passed
    passed_score: bool = False
    passed_upside: bool = False
    passed_risk: bool = False
    passed_agents: bool = False


@dataclass
class PortfolioPosition:
    """Portfolio position recommendation"""

    symbol: str
    weight: float  # percentage
    score: float
    upside_pct: float
    riskRating: str
    allocation_shares: int = 0


@dataclass
class Portfolio:
    """Complete portfolio recommendation"""

    timestamp: datetime
    positions: List[PortfolioPosition]
    total_score: float
    expected_return: float
    portfolio_risk: float
    correlation_matrix: pd.DataFrame = None


# ============ PHASE 1: UNIVERSE SELECTION ============


class UniverseSelector:
    """Phase 1: Filter and select stock universe"""

    def __init__(self, config: SystemConfig):
        self.config = config
        self._sector_cache = {}

    def get_active_tickers(self) -> List[str]:
        """Get all actively traded US tickers"""
        try:
            tickers = []

            # Major US exchanges
            exchanges = {"S&P 500": "^GSPC", "NASDAQ": "^IXIC", "DOW": "^DJI"}

            for name, idx in exchanges.items():
                try:
                    idx_data = yf.Ticker(idx)
                    idx_info = idx_data.info
                    if "components" in idx_info:
                        tickers.extend(idx_info["components"][:100])
                    else:
                        # Fallback to market summary
                        tickers.extend(self._get_sp500_tickers())
                except Exception as e:
                    logger.warning(f"Failed to get {name} components: {e}")

            return list(set(tickers)) if tickers else self._get_default_tickers()

        except Exception as e:
            logger.error(f"Error getting active tickers: {e}")
            return self._get_default_tickers()

    def _get_sp500_tickers(self) -> List[str]:
        """Get list of S&P 500 tickers"""
        return [
            "AAPL",
            "MSFT",
            "GOOGL",
            "AMZN",
            "NVDA",
            "META",
            "TSLA",
            "BRK-B",
            "UNH",
            "JNJ",
            "V",
            "XOM",
            "JPM",
            "WMT",
            "MA",
            "PG",
            "CVX",
            "HD",
            "LLY",
            "ABBV",
            "MRK",
            "PFE",
            "KO",
            "PEP",
            "COST",
            "TMO",
            "AVGO",
            "MCD",
            "CSCO",
            "ACN",
            "ABT",
            "DHR",
            "NEE",
            "TXN",
            "NKE",
            "WFC",
            "DIS",
            "PM",
            "UNP",
            "BMY",
            "RTX",
            "ORCL",
            "HON",
            "AMGN",
            "QCOM",
            "IBM",
            "INTC",
            "AMD",
            "GS",
            "CAT",
            "LOW",
            "BA",
            "DE",
            "GE",
            "SBUX",
            "AMAT",
            "INTU",
            "BLK",
            "AXP",
            "C",
            "MDLZ",
            "ADP",
            "GILD",
            "BKNG",
            "ISRG",
            "MMM",
            "SPGI",
            "ZTS",
            "SYK",
            "MMC",
            "TJX",
            "CVS",
            "PLD",
            "BDX",
            "CB",
            "CI",
            "COF",
            "ITW",
            "MO",
            "NSC",
            "APD",
        ]

    def _get_default_tickers(self) -> List[str]:
        """Fallback default tickers"""
        return self._get_sp500_tickers()

    def fetch_data_batch(
        self, symbols: List[str], period: str = "1y"
    ) -> Dict[str, StockData]:
        """Fetch data for multiple symbols in batch"""
        results = {}

        logger.info(f"Fetching data for {len(symbols)} symbols...")

        for symbol in tqdm(symbols, desc="Fetching stock data"):
            try:
                data = self._fetch_single_stock(symbol, period)
                if data and data.is_valid:
                    results[symbol] = data
            except Exception as e:
                logger.debug(f"Error fetching {symbol}: {e}")
                continue

        logger.info(f"Successfully fetched {len(results)} valid stocks")
        return results

    def _fetch_single_stock(
        self, symbol: str, period: str = "1y"
    ) -> Optional[StockData]:
        """Fetch data for a single stock"""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # Basic filters
            market_cap = info.get("marketCap", 0)
            volume = info.get("volume", 0)
            price = info.get("currentPrice", info.get("regularMarketPrice", 0))

            if price < self.config.min_price:
                return None

            # Fetch history
            hist = ticker.history(period=period, auto_adjust=False)
            if hist.empty or len(hist) < 30:
                return None

            # Calculate avg volume
            avg_volume = hist["Volume"].tail(30).mean() if len(hist) >= 30 else 0

            # Apply filters
            if market_cap < self.config.min_market_cap:
                return None
            if avg_volume < self.config.min_volume:
                return None

            # Get more data
            target = info.get("targetMeanPrice", 0)
            beta = info.get("beta", 1.0)
            sector = info.get("sector", "Unknown")
            industry = info.get("industry", "Unknown")
            company = info.get("longName", symbol)

            # Calculate upside
            upside = 0.0
            if target > 0:
                upside = ((target - price) / price) * 100

            # Fetch financials
            income = {}
            balance = {}
            cashflow = {}

            try:
                inc = ticker.income_stmt
                if inc is not None and not inc.empty:
                    income = inc.to_dict()
            except:
                pass

            try:
                bs = ticker.balance_sheet
                if bs is not None and not bs.empty:
                    balance = bs.to_dict()
            except:
                pass

            try:
                cf = ticker.cashflow
                if cf is not None and not cf.empty:
                    cashflow = cf.to_dict()
            except:
                pass

            # Get news
            news = []
            try:
                news = ticker.news
            except:
                pass

            return StockData(
                symbol=symbol,
                name=company,
                sector=sector,
                industry=industry,
                price=price,
                volume=int(avg_volume),
                market_cap=market_cap,
                avg_volume=avg_volume,
                beta=beta,
                history=hist,
                income_stmt=income,
                balance_sheet=balance,
                cash_flow=cashflow,
                target_price=target,
                news=news,
                upside=upside,
            )

        except Exception as e:
            logger.debug(f"Error fetching {symbol}: {e}")
            return None

    def apply_hard_filters(self, stocks: Dict[str, StockData]) -> Dict[str, StockData]:
        """Apply hard filters to stock universe"""
        filtered = {}

        for symbol, data in stocks.items():
            # Apply hard filters
            if data.market_cap < self.config.min_market_cap:
                continue
            if data.volume < self.config.min_volume:
                continue
            if data.price < self.config.min_price:
                continue
            if not data.history.empty:
                filtered[symbol] = data

        logger.info(f"After hard filters: {len(filtered)} stocks")
        return filtered


# ============ PHASE 2: MULTI-AGENT ANALYSIS ============


class BaseAgent(ABC):
    """Base class for all analysis agents"""

    def __init__(self, name: str, config: SystemConfig):
        self.name = name
        self.config = config

    @abstractmethod
    def analyze(self, stock: StockData) -> AgentResult:
        pass

    def _safe_div(self, a: float, b: float, default: float = 0.0) -> float:
        return default if b == 0 else a / b


class TechnicalAgent(BaseAgent):
    """Agent 1: Technical Analysis"""

    def __init__(self, config: SystemConfig):
        super().__init__("Technical Agent", config)

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            hist = stock.history
            if hist.empty:
                return AgentResult(
                    agent_name=self.name,
                    symbol=stock.symbol,
                    score=50,
                    signal="hold",
                    positive=False,
                    error="No history data",
                )

            # Prepare data for algorithms
            data = {
                "open": hist["Open"].tolist(),
                "high": hist["High"].tolist(),
                "low": hist["Low"].tolist(),
                "close": hist["Close"].tolist(),
                "volume": hist["Volume"].tolist(),
            }

            # Run multiple technical indicators
            signals = self._run_technical_analysis(data)

            # Calculate score
            score = self._calculate_technical_score(signals)
            signal = self._determine_signal(score, signals)
            positive = signal == "buy"

            details = {
                "signals": signals,
                "trend": self._analyze_trend(data),
                "momentum": self._analyze_momentum(data),
                "patterns": self._analyze_patterns(data),
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=self._calculate_confidence(signals),
                reasoning=self._generate_reasoning(signals, score),
            )

        except Exception as e:
            logger.error(f"Technical agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _run_technical_analysis(self, data: Dict) -> Dict[str, str]:
        """Run all technical indicators"""
        from backend.algorithms import (
            support_resistance,
            pivot_points,
            fibonacci_retracement,
            woodie_pivot_points,
            Camarilla_pivot_points,
            market_profile,
            supply_demand_zones,
            ttm_squeeze,
            awesome_oscillator,
        )

        signals = {}

        try:
            signals["sr"] = support_resistance(data)
        except:
            pass

        try:
            signals["pivot"] = pivot_points(data)
        except:
            pass

        try:
            signals["fibo"] = fibonacci_retracement(data)
        except:
            pass

        try:
            signals["woodie"] = woodie_pivot_points(data)
        except:
            pass

        try:
            signals["market_profile"] = market_profile(data)
        except:
            pass

        try:
            signals["sd_zones"] = supply_demand_zones(data)
        except:
            pass

        try:
            signals["squeeze"] = ttm_squeeze(data)
        except:
            pass

        try:
            signals["ao"] = awesome_oscillator(data)
        except:
            pass

        return signals

    def _analyze_trend(self, data: Dict) -> str:
        """Analyze price trend"""
        close = np.array(data["close"])
        if len(close) < 20:
            return "unknown"

        sma_20 = np.mean(close[-20:])
        sma_50 = np.mean(close[-50:]) if len(close) >= 50 else sma_20

        if close[-1] > sma_20 > sma_50:
            return "strong_uptrend"
        elif close[-1] > sma_20:
            return "uptrend"
        elif close[-1] < sma_20 < sma_50:
            return "strong_downtrend"
        elif close[-1] < sma_20:
            return "downtrend"
        return "neutral"

    def _analyze_momentum(self, data: Dict) -> float:
        """Analyze momentum (RSI-like)"""
        close = np.array(data["close"])
        if len(close) < 14:
            return 50.0

        delta = np.diff(close[-15:])
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)

        avg_gain = np.mean(gain)
        avg_loss = np.mean(loss)

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return float(rsi)

    def _analyze_patterns(self, data: Dict) -> Dict:
        """Identify chart patterns"""
        close = np.array(data["close"])

        return {
            "higher_highs": close[-1] > np.max(close[-5:-1])
            if len(close) >= 5
            else False,
            "higher_lows": np.max(close[-4:]) > np.max(close[-10:-5])
            if len(close) >= 10
            else False,
            "lower_highs": close[-1] < np.min(close[-5:-1])
            if len(close) >= 5
            else False,
        }

    def _calculate_technical_score(self, signals: Dict[str, str]) -> float:
        """Calculate technical score from signals"""
        buy_count = sum(1 for s in signals.values() if s == "buy")
        sell_count = sum(1 for s in signals.values() if s == "sell")
        hold_count = sum(1 for s in signals.values() if s == "hold")
        total = len(signals) if signals else 1

        if total == 0:
            return 50.0

        score = 50 + (buy_count - sell_count) * (50 / total)
        return min(100, max(0, score))

    def _determine_signal(self, score: float, signals: Dict) -> str:
        if score >= 65:
            return "buy"
        elif score <= 35:
            return "sell"
        return "hold"

    def _calculate_confidence(self, signals: Dict) -> float:
        if not signals:
            return 0.0

        buy_sell_count = sum(1 for s in signals.values() if s in ["buy", "sell"])
        return min(1.0, buy_sell_count / len(signals))

    def _generate_reasoning(self, signals: Dict, score: float) -> str:
        buys = sum(1 for s in signals.values() if s == "buy")
        sells = sum(1 for s in signals.values() if s == "sell")
        return f"Technical: {buys} buy signals, {sells} sell signals, score {score:.1f}"


class FundamentalAgent(BaseAgent):
    """Agent 2: Fundamental Analysis"""

    def __init__(self, config: SystemConfig):
        super().__init__("Fundamental Agent", config)

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            from backend.algorithms import _safe_divide

            ratios = self._calculate_financial_ratios(stock)

            # Score based on fundamentals
            score = self._calculate_fundamental_score(ratios)
            signal = self._determine_signal(score)
            positive = signal == "buy"

            details = {
                "ratios": ratios,
                "dcf_value": self._calculate_dcf(stock),
                "quality_score": self._calculate_quality_score(stock),
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=ratios.get("confidence", 0.5),
                reasoning=self._generate_reasoning(ratios, score),
            )

        except Exception as e:
            logger.error(f"Fundamental agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _calculate_financial_ratios(self, stock: StockData) -> Dict[str, float]:
        """Calculate key financial ratios"""
        info = {
            "pe_ratio": 0.0,
            "forward_pe": 0.0,
            "peg_ratio": 0.0,
            "price_to_book": 0.0,
            "price_to_sales": 0.0,
            "profit_margin": 0.0,
            "roe": 0.0,
            "debt_to_equity": 0.0,
            "current_ratio": 0.0,
            "quick_ratio": 0.0,
            "revenue_growth": 0.0,
            "earnings_growth": 0.0,
            "free_cash_flow": 0.0,
            "operating_margin": 0.0,
            "confidence": 0.0,
        }

        try:
            ticker = yf.Ticker(stock.symbol)
            info_data = ticker.info

            info["pe_ratio"] = info_data.get("trailingPE", 0) or 0
            info["forward_pe"] = info_data.get("forwardPE", 0) or 0
            info["peg_ratio"] = info_data.get("pegRatio", 0) or 0
            info["price_to_book"] = info_data.get("priceToBook", 0) or 0
            info["price_to_sales"] = info_data.get("priceToSales", 0) or 0
            info["profit_margin"] = info_data.get("profitMargins", 0) or 0
            info["roe"] = info_data.get("returnOnEquity", 0) or 0
            info["debt_to_equity"] = info_data.get("debtToEquity", 0) or 0
            info["current_ratio"] = info_data.get("currentRatio", 0) or 0
            info["quick_ratio"] = info_data.get("quickRatio", 0) or 0
            info["revenue_growth"] = info_data.get("revenueGrowth", 0) or 0
            info["earnings_growth"] = info_data.get("earningsGrowth", 0) or 0
            info["free_cash_flow"] = info_data.get("freeCashflow", 0) or 0
            info["operating_margin"] = info_data.get("operatingMargins", 0) or 0

            # Confidence based on data availability
            non_zero = sum(1 for v in info.values() if v != 0 and v != 0.0)
            info["confidence"] = min(1.0, non_zero / 10)

        except Exception as e:
            logger.debug(f"Error calculating ratios for {stock.symbol}: {e}")

        return info

    def _calculate_dcf(self, stock: StockData) -> float:
        """Simplified DCF valuation"""
        try:
            ticker = yf.Ticker(stock.symbol)
            info_data = ticker.info

            # Get key metrics
            free_cash_flow = info_data.get("freeCashflow", 0) or 0
            if free_cash_flow <= 0:
                return 0.0

            # Growth rate
            growth = info_data.get("earningsGrowth", 0.05) or 0.05

            # Terminal growth
            terminal_growth = 0.02

            # Discount rate (WACC approximation)
            wacc = 0.10

            # Simple 5-year DCF
            cash_flows = []
            for year in range(1, 6):
                cf = free_cash_flow * (1 + growth) ** year
                pv = cf / (1 + wacc) ** year
                cash_flows.append(pv)

            # Terminal value
            terminal_value = (cash_flows[-1] * (1 + terminal_growth)) / (
                wacc - terminal_growth
            )
            terminal_pv = terminal_value / (1 + wacc) ** 5

            # Enterprise value
            enterprise_value = sum(cash_flows) + terminal_pv

            # Equity value (rough)
            equity_value = enterprise_value

            return equity_value

        except:
            return 0.0

    def _calculate_quality_score(self, stock: StockData) -> float:
        """Calculate quality score based on various metrics"""
        score = 50.0  # Base score

        try:
            ticker = yf.Ticker(stock.symbol)
            info = ticker.info

            # Profitability (up to 20 points)
            profit_margin = info.get("profitMargins", 0) or 0
            roe = info.get("returnOnEquity", 0) or 0
            operating_margin = info.get("operatingMargins", 0) or 0

            if profit_margin > 0.2:
                score += 7
            elif profit_margin > 0.1:
                score += 4

            if roe > 0.2:
                score += 7
            elif roe > 0.1:
                score += 4

            if operating_margin > 0.2:
                score += 6
            elif operating_margin > 0.1:
                score += 3

            # Financial health (up to 15 points)
            debt_to_eq = info.get("debtToEquity", 100) or 100
            if debt_to_eq < 0.5:
                score += 8
            elif debt_to_eq < 1.0:
                score += 4

            current_ratio = info.get("currentRatio", 0) or 0
            if current_ratio > 2:
                score += 7
            elif current_ratio > 1:
                score += 4

            # Growth (up to 15 points)
            revenue_growth = info.get("revenueGrowth", 0) or 0
            earnings_growth = info.get("earningsGrowth", 0) or 0

            if revenue_growth > 0.2:
                score += 8
            elif revenue_growth > 0.1:
                score += 4

            if earnings_growth > 0.2:
                score += 7
            elif earnings_growth > 0.1:
                score += 4

        except Exception as e:
            logger.debug(f"Error calculating quality for {stock.symbol}: {e}")

        return min(100, max(0, score))

    def _calculate_fundamental_score(self, ratios: Dict[str, float]) -> float:
        """Calculate overall fundamental score"""
        score = 50.0

        # P/E ratio score (lower is better up to a point)
        pe = ratios.get("pe_ratio", 0)
        if 0 < pe < 15:
            score += 15
        elif 0 < pe < 25:
            score += 8
        elif pe > 40:
            score -= 10

        # PEG ratio (lower is better)
        peg = ratios.get("peg_ratio", 0)
        if 0 < peg < 1:
            score += 10
        elif 0 < peg < 2:
            score += 5
        elif peg > 3:
            score -= 10

        # Profitability
        pm = ratios.get("profit_margin", 0)
        if pm > 0.2:
            score += 10
        elif pm > 0.1:
            score += 5

        # ROE
        roe = ratios.get("roe", 0)
        if roe > 0.2:
            score += 10
        elif roe > 0.1:
            score += 5

        # Growth
        rev_growth = ratios.get("revenue_growth", 0)
        if rev_growth > 0.2:
            score += 10
        elif rev_growth > 0.1:
            score += 5
        elif rev_growth < 0:
            score -= 10

        return min(100, max(0, score))

    def _determine_signal(self, score: float) -> str:
        if score >= 65:
            return "buy"
        elif score <= 35:
            return "sell"
        return "hold"

    def _generate_reasoning(self, ratios: Dict, score: float) -> str:
        pe = ratios.get("pe_ratio", 0)
        roe = ratios.get("roe", 0)
        return f"Fundamental: P/E {pe:.1f}, ROE {roe:.1%}, score {score:.1f}"


class SentimentAgent(BaseAgent):
    """Agent 3: Sentiment Analysis"""

    def __init__(self, config: SystemConfig):
        super().__init__("Sentiment Agent", config)

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            # Get news sentiment
            news_sentiment = self._analyze_news(stock)

            # Get analyst sentiment
            analyst_sentiment = self._analyze_analyst_recommendations(stock)

            # Get social sentiment
            social_sentiment = self._analyze_social(stock)

            # Combine sentiments
            score = (
                news_sentiment["score"] * 0.4
                + analyst_sentiment["score"] * 0.4
                + social_sentiment["score"] * 0.2
            )

            signal = self._determine_signal(score)
            positive = signal == "buy"

            details = {
                "news": news_sentiment,
                "analyst": analyst_sentiment,
                "social": social_sentiment,
                "catalysts": self._detect_catalysts(stock),
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=news_sentiment["confidence"],
                reasoning=self._generate_reasoning(
                    news_sentiment, analyst_sentiment, score
                ),
            )

        except Exception as e:
            logger.error(f"Sentiment agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _analyze_news(self, stock: StockData) -> Dict:
        """Analyze news sentiment"""
        result = {
            "score": 50.0,
            "sentiment": "neutral",
            "articles": 0,
            "confidence": 0.3,
        }

        if self.config.use_paper_trading:
            result["sentiment"] = "skipped"
            result["confidence"] = 0.0
            return result

        try:
            # Try to get news
            ticker = yf.Ticker(stock.symbol)
            news = ticker.news if hasattr(ticker, "news") else []

            if not news:
                return result

            # Try to use sentiment model if available
            try:
                from news_service.sentiment import analyze_sentiment

                sentiments = []
                for article in news[:5]:
                    text = article.get("title", "") + " " + article.get("summary", "")
                    if text.strip():
                        try:
                            label, conf = analyze_sentiment(text[:512])
                            if label == "positive":
                                sentiments.append(0.5 + conf * 0.5)
                            elif label == "negative":
                                sentiments.append(0.5 - conf * 0.5)
                            else:
                                sentiments.append(0.5)
                        except:
                            pass

                if sentiments:
                    result["score"] = np.mean(sentiments) * 100
                    result["sentiment"] = (
                        "positive"
                        if result["score"] > 55
                        else "negative"
                        if result["score"] < 45
                        else "neutral"
                    )
                    result["articles"] = len(sentiments)
                    result["confidence"] = min(1.0, len(sentiments) / 5)

            except ImportError:
                # Fallback: simple keyword analysis
                keywords_positive = [
                    "beat",
                    "growth",
                    "upgrade",
                    "strong",
                    "bullish",
                    "rally",
                ]
                keywords_negative = [
                    "miss",
                    "downgrade",
                    "weak",
                    "bearish",
                    "warning",
                    "lawsuit",
                ]

                for article in news[:5]:
                    text = (
                        article.get("title", "") + " " + article.get("summary", "")
                    ).lower()

                    pos_count = sum(1 for kw in keywords_positive if kw in text)
                    neg_count = sum(1 for kw in keywords_negative if kw in text)

                    if pos_count > neg_count:
                        result["score"] += 5
                    elif neg_count > pos_count:
                        result["score"] -= 5

                result["articles"] = len(news)

        except Exception as e:
            logger.debug(f"News analysis error for {stock.symbol}: {e}")

        return result

    def _analyze_analyst_recommendations(self, stock: StockData) -> Dict:
        """Analyze analyst recommendations"""
        result = {
            "score": 50.0,
            "strong_buy": 0,
            "buy": 0,
            "hold": 0,
            "sell": 0,
            "strong_sell": 0,
        }

        try:
            ticker = yf.Ticker(stock.symbol)
            recommendations = ticker.recommendations

            if recommendations is not None and not recommendations.empty:
                recent = recommendations.head(30)

                for firm, row in recent.iterrows():
                    grade = str(row.get("toGrade", "")).lower()

                    if "strong buy" in grade:
                        result["strong_buy"] += 1
                    elif "buy" in grade:
                        result["buy"] += 1
                    elif "hold" in grade:
                        result["hold"] += 1
                    elif "sell" in grade:
                        result["sell"] += 1
                    elif "strong sell" in grade:
                        result["strong_sell"] += 1

                total = (
                    result["strong_buy"]
                    + result["buy"]
                    + result["hold"]
                    + result["sell"]
                    + result["strong_sell"]
                )
                if total > 0:
                    result["score"] = (
                        50
                        + (
                            result["strong_buy"] * 3
                            + result["buy"] * 2
                            + result["hold"] * 0
                            - result["sell"] * 2
                            - result["strong_sell"] * 3
                        )
                        / total
                        * 25
                    )

        except Exception as e:
            logger.debug(f"Analyst recommendation error for {stock.symbol}: {e}")

        return result

    def _analyze_social(self, stock: StockData) -> Dict:
        """Analyze social sentiment (placeholder)"""
        # In production, integrate with social media APIs
        return {"score": 50.0, "mentions": 0, "confidence": 0.0}

    def _detect_catalysts(self, stock: StockData) -> List[str]:
        """Detect potential catalysts"""
        catalysts = []

        try:
            ticker = yf.Ticker(stock.symbol)
            info = ticker.info

            # Upcoming earnings
            # catalysts.append("upcoming_earnings")

            # FDA decisions (for pharma)
            if "pharma" in stock.industry.lower():
                catalysts.append("FDA catalysts possible")

            # Product launches
            # catalysts.append("new product launch")

            # Insider buying
            if info.get("totalCashInsides", 0) > 0:
                catalysts.append("insider buying detected")

            # Short interest
            if info.get("shortRatio", 0) > 0.1:
                catalysts.append("high short interest")

        except:
            pass

        return catalysts

    def _determine_signal(self, score: float) -> str:
        if score >= 60:
            return "buy"
        elif score <= 40:
            return "sell"
        return "hold"

    def _generate_reasoning(self, news: Dict, analyst: Dict, score: float) -> str:
        articles = news.get("articles", 0)
        total_recs = (
            analyst.get("strong_buy", 0)
            + analyst.get("buy", 0)
            + analyst.get("hold", 0)
            + analyst.get("sell", 0)
            + analyst.get("strong_sell", 0)
        )
        return f"Sentiment: {articles} articles, {total_recs} analyst ratings, score {score:.1f}"


class GraphAgent(BaseAgent):
    """Agent 4: Sector/Graph Correlation Analysis"""

    def __init__(self, config: SystemConfig):
        super().__init__("Graph Agent", config)
        self._sector_data = {}

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            # Find sector peers
            peers = self._find_sector_peers(stock)

            # Get sector performance
            sector_perf = self._analyze_sector_performance(stock.sector)

            # Correlation analysis
            correlation = self._analyze_correlation(stock, peers)

            # Relative strength
            relative_strength = self._calculate_relative_strength(stock, peers)

            # Calculate score
            score = self._calculate_graph_score(
                sector_perf, correlation, relative_strength
            )

            signal = self._determine_signal(score)
            positive = signal == "buy"

            details = {
                "peers": peers,
                "sector_performance": sector_perf,
                "correlation": correlation,
                "relative_strength": relative_strength,
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=0.7,
                reasoning=self._generate_reasoning(sector_perf, correlation, score),
            )

        except Exception as e:
            logger.error(f"Graph agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _find_sector_peers(self, stock: StockData) -> List[str]:
        """Find sector peer stocks"""
        # In production, use more sophisticated peer detection
        sector_peers = {
            "Technology": [
                "AAPL",
                "MSFT",
                "GOOGL",
                "NVDA",
                "META",
                "AVGO",
                "ORCL",
                "IBM",
                "INTC",
                "AMD",
            ],
            "Healthcare": [
                "JNJ",
                "UNH",
                "PFE",
                "MRK",
                "ABBV",
                "LLY",
                "TMO",
                "ABT",
                "BMY",
                "AMGN",
            ],
            "Financials": [
                "JPM",
                "BAC",
                "WFC",
                "GS",
                "MS",
                "C",
                "BLK",
                "AXP",
                "COF",
                "USB",
            ],
            "Consumer Discretionary": [
                "AMZN",
                "TSLA",
                "HD",
                "MCD",
                "NKE",
                "SBUX",
                "TJX",
                "LOW",
                "BKNG",
                "DIS",
            ],
            "Energy": [
                "XOM",
                "CVX",
                "COP",
                "SLB",
                "EOG",
                "MPC",
                "VLO",
                "PSX",
                "OXY",
                "HAL",
            ],
            "Consumer Staples": [
                "PG",
                "KO",
                "PEP",
                "COST",
                "WMT",
                "CL",
                "MDLZ",
                "GIS",
                "KMB",
                "STZ",
            ],
            "Industrials": [
                "CAT",
                "DE",
                "GE",
                "UNP",
                "UPS",
                "FDX",
                "BA",
                "HON",
                "MMM",
                "RTX",
            ],
            "Materials": [
                "APD",
                "LIN",
                "SHW",
                "FCX",
                "NEM",
                "DOW",
                "ECL",
                "NUE",
                "VMC",
                "MLM",
            ],
            "Real Estate": [
                "PLD",
                "AMT",
                "CCI",
                "EQIX",
                "SPG",
                "O",
                "PSA",
                "well",
                "AVB",
                "EQR",
            ],
            "Utilities": [
                "NEE",
                "DUK",
                "SO",
                "D",
                "AEP",
                "SRE",
                "XEL",
                "EXC",
                "ED",
                "PCG",
            ],
            "Communication Services": [
                "META",
                "GOOGL",
                "NFLX",
                "DIS",
                "CMCSA",
                "VZ",
                "T",
                "TMUS",
                "PARA",
                "EA",
            ],
        }

        peers = sector_peers.get(stock.sector, [])
        # Remove self
        if stock.symbol in peers:
            peers.remove(stock.symbol)

        return peers[:5]  # Top 5 peers

    def _analyze_sector_performance(self, sector: str) -> Dict:
        """Analyze sector performance"""
        if sector in self._sector_data:
            return self._sector_data[sector]

        result = {
            "return_1m": 0.0,
            "return_3m": 0.0,
            "return_1y": 0.0,
            "strength": "neutral",
        }

        # Simplified: sector ETFs and indices would be used here
        sector_performance = {
            "Technology": 0.15,
            "Healthcare": 0.08,
            "Financials": 0.10,
            "Consumer Discretionary": 0.12,
            "Energy": 0.05,
            "Consumer Staples": 0.03,
            "Industrials": 0.09,
            "Materials": 0.06,
            "Real Estate": 0.04,
            "Utilities": 0.02,
            "Communication Services": 0.11,
        }

        perf = sector_performance.get(sector, 0.05)
        result["return_1y"] = perf * 100
        result["strength"] = (
            "strong" if perf > 0.1 else "weak" if perf < 0.02 else "neutral"
        )

        self._sector_data[sector] = result
        return result

    def _analyze_correlation(self, stock: StockData, peers: List[str]) -> Dict:
        """Analyze correlation with peers"""
        result = {"correlation": 0.0, "avg_correlation": 0.5}

        if not peers:
            return result

        correlations = []

        for peer in peers[:3]:
            try:
                ticker1 = yf.Ticker(stock.symbol)
                ticker2 = yf.Ticker(peer)

                hist1 = ticker1.history(period="6mo")
                hist2 = ticker2.history(period="6mo")

                if not hist1.empty and not hist2.empty:
                    # Align dates
                    merged = pd.merge(
                        hist1["Close"],
                        hist2["Close"],
                        left_index=True,
                        right_index=True,
                        suffixes=("", "_peer"),
                    )

                    if len(merged) > 30:
                        corr = merged["Close"].corr(merged[f"Close_{peer}"])
                        correlations.append(corr)

            except:
                continue

        if correlations:
            result["avg_correlation"] = np.mean(correlations)
            result["correlation"] = result["avg_correlation"]

        return result

    def _calculate_relative_strength(self, stock: StockData, peers: List[str]) -> float:
        """Calculate relative strength vs peers"""
        if not peers:
            return 50.0

        try:
            ticker = yf.Ticker(stock.symbol)
            stock_hist = ticker.history(period="3mo")

            if stock_hist.empty:
                return 50.0

            stock_return = (
                stock_hist["Close"].iloc[-1] / stock_hist["Close"].iloc[0] - 1
            ) * 100

            peer_returns = []
            for peer in peers[:3]:
                try:
                    peer_ticker = yf.Ticker(peer)
                    peer_hist = peer_ticker.history(period="3mo")

                    if not peer_hist.empty:
                        ret = (
                            peer_hist["Close"].iloc[-1] / peer_hist["Close"].iloc[0] - 1
                        ) * 100
                        peer_returns.append(ret)
                except:
                    continue

            if peer_returns:
                avg_peer_return = np.mean(peer_returns)
                relative = stock_return - avg_peer_return

                # Score: 50 + (relative * some factor)
                return min(100, max(0, 50 + relative * 5))

        except Exception as e:
            logger.debug(f"Error calculating relative strength for {stock.symbol}: {e}")

        return 50.0

    def _calculate_graph_score(
        self, sector_perf: Dict, correlation: Dict, relative_strength: float
    ) -> float:
        """Calculate graph/sector score"""
        score = 50.0

        # Sector performance
        sector_return = sector_perf.get("return_1y", 0)
        if sector_return > 10:
            score += 15
        elif sector_return > 5:
            score += 8
        elif sector_return < 0:
            score -= 10

        # Relative strength
        if relative_strength > 60:
            score += 15
        elif relative_strength > 55:
            score += 8
        elif relative_strength < 40:
            score -= 10
        elif relative_strength < 45:
            score -= 5

        # Correlation (lower is better for diversification)
        corr = correlation.get("avg_correlation", 0.5)
        if corr < 0.4:
            score += 10
        elif corr > 0.7:
            score -= 10

        return min(100, max(0, score))

    def _determine_signal(self, score: float) -> str:
        if score >= 60:
            return "buy"
        elif score <= 40:
            return "sell"
        return "hold"

    def _generate_reasoning(
        self, sector_perf: Dict, correlation: Dict, score: float
    ) -> str:
        sector_ret = sector_perf.get("return_1y", 0)
        corr = correlation.get("avg_correlation", 0)
        return f"Graph: Sector {sector_ret:.1f}% return, {corr:.2f} correlation, score {score:.1f}"


class RiskAgent(BaseAgent):
    """Agent 5: Risk Analysis"""

    def __init__(self, config: SystemConfig):
        super().__init__("Risk Agent", config)

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            # Calculate risk metrics
            volatility = self._calculate_volatility(stock)
            var = self._calculate_var(stock)
            monte_carlo = self._run_monte_carlo(stock)
            downside = self._calculate_downside_risk(stock)

            # Combine into risk score (inverted - lower is better)
            risk_score = self._calculate_risk_score(
                volatility, var, monte_carlo, downside
            )

            # Convert to agent score (higher is better for buying)
            # Lower risk = higher score
            score = 100 - risk_score

            signal = self._determine_signal(score)
            positive = signal == "buy"

            details = {
                "volatility": volatility,
                "var": var,
                "monte_carlo": monte_carlo,
                "downside": downside,
                "risk_score": risk_score,
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=0.8,
                reasoning=self._generate_reasoning(details, score),
            )

        except Exception as e:
            logger.error(f"Risk agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _calculate_volatility(self, stock: StockData) -> Dict:
        """Calculate volatility metrics"""
        result = {"daily_vol": 0.0, "annual_vol": 0.0, "beta": stock.beta}

        try:
            hist = stock.history
            if hist.empty or len(hist) < 30:
                return result

            returns = np.log(hist["Close"] / hist["Close"].shift(1)).dropna()

            # Daily volatility
            daily_vol = np.std(returns) * 100
            result["daily_vol"] = daily_vol

            # Annual volatility (assuming 252 trading days)
            annual_vol = daily_vol * np.sqrt(252)
            result["annual_vol"] = annual_vol

        except Exception as e:
            logger.debug(f"Error calculating volatility for {stock.symbol}: {e}")

        return result

    def _calculate_var(self, stock: StockData) -> Dict:
        """Calculate Value at Risk"""
        result = {"var_95": 0.0, "var_99": 0.0}

        try:
            hist = stock.history
            if hist.empty or len(hist) < 30:
                return result

            returns = np.log(hist["Close"] / hist["Close"].shift(1)).dropna()

            # Historical VaR
            result["var_95"] = np.percentile(returns, 5) * 100
            result["var_99"] = np.percentile(returns, 1) * 100

        except Exception as e:
            logger.debug(f"Error calculating VaR for {stock.symbol}: {e}")

        return result

    def _run_monte_carlo(self, stock: StockData) -> Dict:
        """Run Monte Carlo simulation"""
        result = {"mean_return": 0.0, "std_return": 0.0, "prob_loss": 0.0}

        try:
            hist = stock.history
            if hist.empty or len(hist) < 60:
                return result

            returns = np.log(hist["Close"] / hist["Close"].shift(1)).dropna()

            mu = np.mean(returns)
            sigma = np.std(returns)

            # Simulation
            n_sim = self.config.monte_carlo_simulations
            n_days = 21  # 1 month

            # Generate random returns
            simulated = np.random.normal(mu, sigma, (n_sim, n_days))

            # Calculate cumulative returns
            cumulative = np.sum(simulated, axis=1)

            # Mean and std
            result["mean_return"] = np.mean(cumulative) * 100
            result["std_return"] = np.std(cumulative) * 100

            # Probability of loss
            result["prob_loss"] = np.mean(cumulative < 0) * 100

        except Exception as e:
            logger.debug(f"Monte Carlo error for {stock.symbol}: {e}")

        return result

    def _calculate_downside_risk(self, stock: StockData) -> Dict:
        """Calculate downside risk metrics"""
        result = {"max_drawdown": 0.0, "ulcer_index": 0.0, "skewness": 0.0}

        try:
            hist = stock.history
            if hist.empty or len(hist) < 30:
                return result

            prices = hist["Close"]

            # Max drawdown
            running_max = prices.cummax()
            drawdown = (prices - running_max) / running_max
            result["max_drawdown"] = drawdown.min() * 100

            # Ulcer Index (simplified)
            result["ulcer_index"] = np.sqrt(np.mean(drawdown**2)) * 100

            # Skewness
            returns = np.log(prices / prices.shift(1)).dropna()
            result["skewness"] = float(
                np.mean(((returns - np.mean(returns)) / np.std(returns)) ** 3)
            )

        except Exception as e:
            logger.debug(f"Error calculating downside risk for {stock.symbol}: {e}")

        return result

    def _calculate_risk_score(
        self, volatility: Dict, var: Dict, monte_carlo: Dict, downside: Dict
    ) -> float:
        """Calculate overall risk score"""
        score = 30.0  # Base risk score

        # Volatility contribution
        annual_vol = volatility.get("annual_vol", 20)
        if annual_vol > 40:
            score += 25
        elif annual_vol > 30:
            score += 15
        elif annual_vol > 20:
            score += 8
        else:
            score -= 5

        # VaR contribution
        var_95 = var.get("var_95", -3)
        if var_95 < -5:
            score += 20
        elif var_95 < -3:
            score += 10
        elif var_95 > -1:
            score -= 5

        # Monte Carlo probability of loss
        prob_loss = monte_carlo.get("prob_loss", 50)
        if prob_loss > 40:
            score += 15
        elif prob_loss > 30:
            score += 8
        elif prob_loss < 20:
            score -= 5

        # Max drawdown
        max_dd = downside.get("max_drawdown", -10)
        if max_dd < -20:
            score += 15
        elif max_dd < -10:
            score += 8
        elif max_dd > -5:
            score -= 5

        return min(100, max(0, score))

    def _determine_signal(self, score: float) -> str:
        # Risk agent: higher score = lower risk
        if score >= 70:
            return "buy"
        elif score <= 40:
            return "sell"
        return "hold"

    def _generate_reasoning(self, details: Dict, score: float) -> str:
        vol = details.get("volatility", {}).get("annual_vol", 0)
        var = details.get("var", {}).get("var_95", 0)
        mc = details.get("monte_carlo", {}).get("prob_loss", 0)
        return f"Risk: Vol {vol:.1f}%, VaR {var:.2f}%, Prob Loss {mc:.1f}%, score {score:.1f}"


class RLPortfolioAgent(BaseAgent):
    """Agent 6: RL-Based Portfolio Allocation"""

    def __init__(self, config: SystemConfig):
        super().__init__("RL Portfolio Agent", config)

    def analyze(self, stock: StockData) -> AgentResult:
        try:
            # Calculate allocation suggestion
            allocation = self._calculate_allocation(stock)

            # Score is based on allocation quality
            score = allocation.get("score", 50)

            signal = "hold" if allocation.get("weight", 0) == 0 else "buy"
            positive = allocation.get("positive", False)

            details = {
                "weight": allocation.get("weight", 0),
                "allocation": allocation,
                "position_size": allocation.get("position_size", 0),
            }

            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=score,
                signal=signal,
                positive=positive,
                details=details,
                confidence=allocation.get("confidence", 0.5),
                reasoning=self._generate_reasoning(allocation, score),
            )

        except Exception as e:
            logger.error(f"RL Portfolio agent error for {stock.symbol}: {e}")
            return AgentResult(
                agent_name=self.name,
                symbol=stock.symbol,
                score=50,
                signal="hold",
                positive=False,
                error=str(e),
            )

    def _calculate_allocation(self, stock: StockData) -> Dict:
        """Calculate allocation suggestion"""
        result = {
            "weight": 0.0,
            "score": 50,
            "position_size": 0,
            "positive": False,
            "confidence": 0.5,
        }

        try:
            # Factors for allocation
            # 1. Upside potential
            upside = stock.upside

            # 2. Risk (inverse of beta)
            risk_factor = 1.0 / max(stock.beta, 0.5)

            # 3. Liquidity
            liquidity_factor = min(1.0, stock.volume / 1_000_000)

            # 4. Market cap (larger = more stable)
            cap_factor = min(1.0, stock.market_cap / 500_000_000_000)

            # Calculate allocation score
            allocation_score = (
                upside * 0.4
                + risk_factor * 30
                + liquidity_factor * 15
                + cap_factor * 15
            )

            # Weight based on allocation score
            if allocation_score > 50:
                weight = min(15, (allocation_score - 50) / 10)
                result["weight"] = weight
                result["positive"] = True
                result["position_size"] = int(weight * 100)  # Shares per $10000
                result["score"] = allocation_score

            result["confidence"] = min(1.0, liquidity_factor)

        except Exception as e:
            logger.debug(f"Error calculating allocation for {stock.symbol}: {e}")

        return result

    def _determine_signal(self, score: float) -> str:
        if score >= 60 and score <= 90:
            return "buy"
        elif score < 40:
            return "sell"
        return "hold"

    def _generate_reasoning(self, allocation: Dict, score: float) -> str:
        weight = allocation.get("weight", 0)
        return f"RL Portfolio: Suggested weight {weight:.1f}%, score {score:.1f}"


# ============ AGENT ORCHESTRATOR ============


class AgentOrchestrator:
    """Orchestrates parallel execution of all agents"""

    def __init__(self, config: SystemConfig):
        self.config = config
        self.agents = self._create_agents()

    def _create_agents(self) -> List[BaseAgent]:
        """Create all analysis agents"""
        return [
            TechnicalAgent(self.config),
            FundamentalAgent(self.config),
            SentimentAgent(self.config),
            GraphAgent(self.config),
            RiskAgent(self.config),
            RLPortfolioAgent(self.config),
        ]

    def analyze_stock(self, stock: StockData) -> List[AgentResult]:
        """Run all agents on a single stock"""
        results = []

        # Execute agents in parallel
        with ThreadPoolExecutor(
            max_workers=self.config.max_parallel_workers
        ) as executor:
            futures = {
                executor.submit(agent.analyze, stock): agent for agent in self.agents
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    agent = futures[future]
                    logger.error(f"Agent {agent.name} failed for {stock.symbol}: {e}")
                    results.append(
                        AgentResult(
                            agent_name=agent.name,
                            symbol=stock.symbol,
                            score=50,
                            signal="hold",
                            positive=False,
                            error=str(e),
                        )
                    )

        return results

    def analyze_universe(
        self, stocks: Dict[str, StockData], max_stocks: int = 50
    ) -> Dict[str, List[AgentResult]]:
        """Analyze entire stock universe"""
        results = {}

        # Limit to top stocks by market cap
        sorted_stocks = sorted(
            stocks.items(), key=lambda x: x[1].market_cap, reverse=True
        )[:max_stocks]

        logger.info(
            f"Analyzing {len(sorted_stocks)} stocks with {len(self.agents)} agents..."
        )

        for symbol, stock in tqdm(sorted_stocks, desc="Analyzing stocks"):
            try:
                agent_results = self.analyze_stock(stock)
                results[symbol] = agent_results
            except Exception as e:
                logger.error(f"Error analyzing {symbol}: {e}")

        return results


# ============ PHASE 3: SUPERVISOR AGENT ============


class SupervisorAgent:
    """Phase 3: Supervises and combines agent results"""

    def __init__(self, config: SystemConfig):
        self.config = config

    def evaluate(
        self, symbol: str, agent_results: List[AgentResult]
    ) -> SupervisorResult:
        """Evaluate a stock based on agent results"""

        result = SupervisorResult(
            symbol=symbol, final_score=0.0, agent_results=agent_results
        )

        # Extract individual scores
        scores = {}
        for ar in agent_results:
            if ar.error:
                continue

            name = ar.agent_name
            if "Technical" in name:
                scores["technical"] = ar.score
                result.technical_score = ar.score
            elif "Fundamental" in name:
                scores["fundamental"] = ar.score
                result.fundamental_score = ar.score
            elif "Sentiment" in name:
                scores["sentiment"] = ar.score
                result.sentiment_score = ar.score
            elif "Graph" in name:
                scores["graph"] = ar.score
                result.graph_score = ar.score
            elif "Risk" in name:
                scores["risk"] = ar.score
                result.risk_score = ar.score

        # Calculate weighted final score
        weights = {
            "technical": self.config.weight_technical / 100,
            "fundamental": self.config.weight_fundamental / 100,
            "sentiment": self.config.weight_sentiment / 100,
            "graph": self.config.weight_graph / 100,
            "risk": self.config.weight_risk / 100,
        }

        final_score = 0.0
        for key, weight in weights.items():
            if key in scores:
                final_score += scores[key] * weight

        result.final_score = final_score

        # Count positive agents
        positive_agents = sum(1 for ar in agent_results if ar.positive and not ar.error)
        result.passed_agents = positive_agents >= self.config.min_agents_positive

        # Check filters
        result.passed_score = final_score >= self.config.min_score

        # Get upside from stock data (we'd need to pass this in)
        result.passed_upside = True  # Would be calculated from target price
        result.passed_risk = result.risk_score >= (100 - self.config.max_risk)

        # Make recommendation
        if (
            result.passed_score
            and result.passed_upside
            and result.passed_risk
            and result.passed_agents
        ):
            result.recommendation = "buy"
            result.riskRating = "low" if result.risk_score >= 70 else "medium"
        elif final_score < 40:
            result.recommendation = "sell"
            result.riskRating = "high"
        else:
            result.recommendation = "hold"
            result.riskRating = "medium"

        return result

    def evaluate_batch(
        self, results: Dict[str, List[AgentResult]], stocks: Dict[str, StockData]
    ) -> Dict[str, SupervisorResult]:
        """Evaluate batch of stocks"""
        evaluations = {}

        for symbol, agent_results in results.items():
            try:
                stock = stocks.get(symbol)
                if not stock:
                    continue

                evaluation = self.evaluate(symbol, agent_results)
                evaluation.upside_pct = stock.upside

                evaluations[symbol] = evaluation

            except Exception as e:
                logger.error(f"Error evaluating {symbol}: {e}")

        return evaluations


# ============ PHASE 4: RANKING & PORTFOLIO ============


class PortfolioBuilder:
    """Phase 4: Build portfolio from recommendations"""

    def __init__(self, config: SystemConfig):
        self.config = config

    def build_portfolio(
        self, evaluations: Dict[str, SupervisorResult], stocks: Dict[str, StockData]
    ) -> Portfolio:
        """Build optimized portfolio"""

        # Filter to buy recommendations
        buy_candidates = []

        for symbol, eval in evaluations.items():
            if (
                eval.recommendation == "buy"
                and eval.final_score >= self.config.min_score
            ):
                stock = stocks.get(symbol)
                if stock:
                    buy_candidates.append((symbol, eval, stock))

        # Sort by score
        buy_candidates.sort(key=lambda x: x[1].final_score, reverse=True)

        # Select top positions
        positions = []
        selected_symbols = []

        for symbol, eval, stock in buy_candidates:
            if len(positions) >= self.config.max_positions:
                break

            # Check correlation
            if self._check_correlation(symbol, selected_symbols, stocks):
                pos = PortfolioPosition(
                    symbol=symbol,
                    weight=0.0,  # Will calculate
                    score=eval.final_score,
                    upside_pct=stock.upside,
                    riskRating=eval.riskRating,
                )
                positions.append(pos)
                selected_symbols.append(symbol)

        # Calculate weights
        positions = self._calculate_weights(positions)

        # Calculate portfolio metrics
        portfolio = self._calculate_portfolio_metrics(positions)

        return portfolio

    def _check_correlation(
        self, symbol: str, selected: List[str], stocks: Dict[str, StockData]
    ) -> bool:
        """Check if stock is too correlated with existing positions"""
        if not selected:
            return True

        # Simplified correlation check
        # In production, calculate actual correlation matrix
        return True

    def _calculate_weights(
        self, positions: List[PortfolioPosition]
    ) -> List[PortfolioPosition]:
        """Calculate position weights"""
        if not positions:
            return positions

        # Score-based weighting
        total_score = sum(p.score for p in positions)
        if total_score == 0:
            total_score = len(positions)

        for pos in positions:
            base_weight = (pos.score / total_score) * 100

            # Adjust for risk
            if pos.riskRating == "high":
                base_weight *= 0.7
            elif pos.riskRating == "medium":
                base_weight *= 0.85

            pos.weight = min(25, base_weight)  # Max 25% per position

        # Normalize to 100%
        total_weight = sum(p.weight for p in positions)
        if total_weight > 0:
            for pos in positions:
                pos.weight = (pos.weight / total_weight) * 100

        return positions

    def _calculate_portfolio_metrics(
        self, positions: List[PortfolioPosition]
    ) -> Portfolio:
        """Calculate portfolio metrics"""
        total_score = np.mean([p.score for p in positions]) if positions else 0
        expected_return = np.mean([p.upside_pct for p in positions]) if positions else 0
        portfolio_risk = np.std([100 - p.score for p in positions]) if positions else 50

        return Portfolio(
            timestamp=datetime.now(),
            positions=positions,
            total_score=total_score,
            expected_return=expected_return,
            portfolio_risk=portfolio_risk,
        )


# ============ PHASE 5: EXECUTION & MONITORING ============


class ExecutionEngine:
    """Phase 5: Execute trades and monitor"""

    def __init__(self, config: SystemConfig):
        self.config = config
        self._setup_alerting()

    def _setup_alerting(self):
        """Setup alerting"""
        try:
            from news_service.alerting import send_telegram, send_email

            self.send_telegram = send_telegram
            self.send_email = send_email
            self.alerting_available = True
        except ImportError:
            logger.warning("Alerting not available")
            self.alerting_available = False

    def execute_portfolio(self, portfolio: Optional[Portfolio]) -> Dict:
        """Execute portfolio trades"""
        if portfolio is None:
            return {"timestamp": None, "positions": [], "orders_placed": 0, "errors": ["No portfolio"]}

        results = {
            "timestamp": portfolio.timestamp.isoformat(),
            "positions": [],
            "orders_placed": 0,
            "errors": [],
        }

        if self.config.use_paper_trading:
            logger.info("Paper trading mode - no real orders placed")
            results["mode"] = "paper"

        for pos in portfolio.positions:
            try:
                # Create order
                order = {
                    "symbol": pos.symbol,
                    "shares": pos.allocation_shares,
                    "weight": pos.weight,
                    "score": pos.score,
                }

                # In production, integrate with broker API
                # For now, just log
                logger.info(f"Would execute: {order}")

                results["positions"].append(order)
                results["orders_placed"] += 1

            except Exception as e:
                logger.error(f"Error executing order for {pos.symbol}: {e}")
                results["errors"].append(str(e))

        # Send alerts
        if self.alerting_available and results["orders_placed"] > 0:
            self._send_alerts(portfolio, results)

        return results

    def generate_report(
        self, portfolio: Optional[Portfolio], evaluations: Dict[str, SupervisorResult]
    ) -> str:
        """Generate portfolio report"""
        if portfolio is None:
            return "No portfolio generated."

        lines = []
        lines.append("=" * 60)
        lines.append("MULTI-AGENT STOCK ANALYSIS REPORT")
        lines.append("=" * 60)
        lines.append(f"Timestamp: {portfolio.timestamp}")
        lines.append("")

        lines.append("PORTFOLIO SUMMARY")
        lines.append("-" * 40)
        lines.append(f"Total Positions: {len(portfolio.positions)}")
        lines.append(f"Expected Return: {portfolio.expected_return:.1f}%")
        lines.append(f"Portfolio Risk: {portfolio.portfolio_risk:.1f}")
        lines.append(f"Average Score: {portfolio.total_score:.1f}")
        lines.append("")

        lines.append("POSITIONS")
        lines.append("-" * 40)
        lines.append(
            f"{'Symbol':<10} {'Weight':>8} {'Score':>8} {'Upside':>8} {'Risk':<8}"
        )

        for pos in portfolio.positions:
            lines.append(
                f"{pos.symbol:<10} {pos.weight:>7.1f}% {pos.score:>7.1f} "
                f"{pos.upside_pct:>7.1f}% {pos.riskRating:<8}"
            )

        lines.append("")
        lines.append("DETAILED ANALYSIS")
        lines.append("-" * 40)

        for symbol, eval in evaluations.items():
            if eval.recommendation == "buy":
                lines.append(f"\n{symbol}:")
                lines.append(f"  Final Score: {eval.final_score:.1f}")
                lines.append(f"  Recommendation: {eval.recommendation}")
                lines.append(f"  Upside: {eval.upside_pct:.1f}%")
                lines.append(f"  Risk: {eval.riskRating}")
                lines.append(f"  Technical: {eval.technical_score:.1f}")
                lines.append(f"  Fundamental: {eval.fundamental_score:.1f}")
                lines.append(f"  Sentiment: {eval.sentiment_score:.1f}")
                lines.append(f"  Graph: {eval.graph_score:.1f}")
                lines.append(f"  Risk: {eval.risk_score:.1f}")

        return "\n".join(lines)

    def save_report(self, report: str, filename: Optional[str] = None) -> str:
        """Save report to file"""
        if filename is None:
            filename = (
                f"portfolio_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )

        with open(filename, "w") as f:
            f.write(report)

        logger.info(f"Report saved to {filename}")
        return filename

    def _send_alerts(self, portfolio: Optional[Portfolio], results: Dict):
        """Send alerts about portfolio"""
        if portfolio is None:
            return

        if not self.alerting_available:
            return

        msg = f"Portfolio Update: {len(portfolio.positions)} positions, "
        msg += f"{results['orders_placed']} orders placed"

        try:
            self.send_telegram(msg)
        except Exception as e:
            logger.error(f"Telegram alert failed: {e}")

        try:
            self.send_email(msg)
        except Exception as e:
            logger.error(f"Email alert failed: {e}")


# ============ MAIN ORCHESTRATOR ============


class MultiAgentStockSystem:
    """Main orchestrator for the 5-phase stock analysis system"""

    def __init__(self, config: Optional[SystemConfig] = None):
        self.config = config if config is not None else SystemConfig()

        # Initialize phases
        self.universe_selector = UniverseSelector(self.config)
        self.orchestrator = AgentOrchestrator(self.config)
        self.supervisor = SupervisorAgent(self.config)
        self.portfolio_builder = PortfolioBuilder(self.config)
        self.execution = ExecutionEngine(self.config)

        # State
        self.stocks = {}
        self.agent_results = {}
        self.evaluations = {}
        self.portfolio = None

    def run(self, max_stocks: int = 50) -> Optional[Portfolio]:
        """Run the complete analysis system"""
        logger.info("Starting Multi-Agent Stock Analysis System")

        # Phase 1: Universe Selection
        logger.info("=" * 60)
        logger.info("PHASE 1: Universe Selection")
        logger.info("=" * 60)
        self._run_phase1(max_stocks)

        # Phase 2: Multi-Agent Analysis
        logger.info("=" * 60)
        logger.info("PHASE 2: Multi-Agent Parallel Analysis")
        logger.info("=" * 60)
        self._run_phase2()

        # Phase 3: Supervisor
        logger.info("=" * 60)
        logger.info("PHASE 3: Supervisor Agent")
        logger.info("=" * 60)
        self._run_phase3()

        # Phase 4: Portfolio
        logger.info("=" * 60)
        logger.info("PHASE 4: Ranking & Portfolio")
        logger.info("=" * 60)
        self._run_phase4()

        # Phase 5: Execution
        logger.info("=" * 60)
        logger.info("PHASE 5: Execution & Monitoring")
        logger.info("=" * 60)
        self._run_phase5()

        logger.info("=" * 60)
        logger.info("Analysis Complete!")
        logger.info("=" * 60)

        return self.portfolio

    def _run_phase1(self, max_stocks: int):
        """Phase 1: Universe Selection"""
        tickers = self.universe_selector.get_active_tickers()
        logger.info(f"Found {len(tickers)} potential tickers")

        self.stocks = self.universe_selector.fetch_data_batch(tickers)
        self.stocks = self.universe_selector.apply_hard_filters(self.stocks)

        logger.info(f"Phase 1 complete: {len(self.stocks)} qualified stocks")

    def _run_phase2(self):
        """Phase 2: Multi-Agent Analysis"""
        self.agent_results = self.orchestrator.analyze_universe(
            self.stocks, max_stocks=len(self.stocks)
        )

        count = sum(len(r) for r in self.agent_results.values())
        logger.info(f"Phase 2 complete: {count} agent evaluations")

    def _run_phase3(self):
        """Phase 3: Supervisor Agent"""
        self.evaluations = self.supervisor.evaluate_batch(
            self.agent_results, self.stocks
        )

        buy_count = sum(
            1 for e in self.evaluations.values() if e.recommendation == "buy"
        )
        logger.info(f"Phase 3 complete: {buy_count} buy recommendations")

    def _run_phase4(self):
        """Phase 4: Ranking & Portfolio"""
        self.portfolio = self.portfolio_builder.build_portfolio(
            self.evaluations, self.stocks
        )

        logger.info(f"Phase 4 complete: {len(self.portfolio.positions)} positions")

    def _run_phase5(self):
        """Phase 5: Execution & Monitoring"""
        # Generate report
        report = self.execution.generate_report(self.portfolio, self.evaluations)
        self.execution.save_report(report)

        # Execute (paper trading)
        execution_results = self.execution.execute_portfolio(self.portfolio)

        logger.info(f"Phase 5 complete: {execution_results['orders_placed']} orders")

    def get_top_picks(self, n: int = 10) -> List[Tuple[str, SupervisorResult]]:
        """Get top N stock picks"""
        if not self.evaluations:
            return []

        sorted_evals = sorted(
            self.evaluations.items(), key=lambda x: x[1].final_score, reverse=True
        )[:n]

        return sorted_evals


# ============ CLI INTERFACE ============


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Multi-Agent Stock Analysis System")
    parser.add_argument(
        "--max-stocks", type=int, default=50, help="Max stocks to analyze"
    )
    parser.add_argument("--min-score", type=float, default=82, help="Minimum score")
    parser.add_argument("--min-upside", type=float, default=12, help="Minimum upside %")
    parser.add_argument("--max-risk", type=float, default=45, help="Maximum risk %")
    parser.add_argument(
        "--paper", action="store_true", default=True, help="Paper trading"
    )
    parser.add_argument("--output", type=str, default=None, help="Output file")

    args = parser.parse_args()

    config = SystemConfig(
        min_score=args.min_score,
        min_upside=args.min_upside,
        max_risk=args.max_risk,
        use_paper_trading=args.paper,
    )

    system = MultiAgentStockSystem(config)
    portfolio = system.run(max_stocks=args.max_stocks)

    # Print top picks
    print("\n" + "=" * 60)
    print("TOP STOCK PICKS")
    print("=" * 60)

    top_picks = system.get_top_picks(10)
    for symbol, eval in top_picks:
        stock = system.stocks.get(symbol)
        if stock:
            print(
                f"{symbol}: Score {eval.final_score:.1f}, "
                f"Upside {stock.upside:.1f}%, "
                f"Risk {eval.riskRating}"
            )


if __name__ == "__main__":
    main()
