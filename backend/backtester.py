"""
Backtesting Module for Trading Strategies
Allows testing trading strategies on historical data with comprehensive metrics.
"""

import os
import sys
import json
import logging
import sqlite3
import hashlib
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Callable, Union
from dataclasses import dataclass, field, asdict
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import warnings

warnings.filterwarnings("ignore")

import yfinance as yf

try:
    from backend.algorithms import (
        support_resistance, pivot_points, fibonacci_retracement,
        Camarilla_pivot_points, woodie_pivot_points, demark_pivot_points,
        ttm_squeeze, alligator_indicator, accelerator_oscillator,
        awesome_oscillator, fractals
    )
    ALGORITHMS_AVAILABLE = True
except ImportError:
    ALGORITHMS_AVAILABLE = False
    logging.warning("algorithms.py not available, technical signals disabled")

try:
    from backend.ml_predictions import MLPredictionEngine
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    MLPredictionEngine = None
    logging.warning("ml_predictions.py not available, ML signals disabled")

logger = logging.getLogger("backtester")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

BASE_DIR = Path(os.path.dirname(__file__))
RESULTS_DIR = BASE_DIR / "backtest_results"
RESULTS_DIR.mkdir(exist_ok=True)

DB_PATH = RESULTS_DIR / "backtest_results.db"

DEFAULT_CONFIG = {
    "transaction_cost_pct": 0.001,
    "transaction_cost_fixed": 0.0,
    "slippage_pct": 0.0005,
    "initial_capital": 100000.0,
    "max_position_pct": 1.0,
    "commission_per_share": 0.0,
}


@dataclass
class Trade:
    symbol: str
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    quantity: int
    position_type: str
    pnl: float
    pnl_pct: float
    strategy: str
    signal_at_entry: str
    signal_at_exit: str

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class BacktestResult:
    strategy_name: str
    symbol: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float
    total_return: float
    total_return_pct: float
    annualized_return: float
    sharpe_ratio: float
    max_drawdown: float
    max_drawdown_pct: float
    win_rate: float
    profit_factor: float
    avg_trade_duration: float
    num_trades: int
    num_winning_trades: int
    num_losing_trades: int
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    avg_position_size: float
    total_commission: float
    trades: List[Dict]
    equity_curve: List[Dict]
    config: Dict

    def to_dict(self) -> Dict:
        data = asdict(self)
        data["trades"] = self.trades
        data["equity_curve"] = self.equity_curve
        return data


class BacktestEngine:
    def __init__(self, config: Optional[Dict] = None):
        self.config = {**DEFAULT_CONFIG, **(config or {})}
        self.trades: List[Trade] = []
        self.equity_curve: List[Dict] = []
        self.position: Optional[Dict] = None
        self.current_capital: float = self.config["initial_capital"]
        self.peak_capital: float = self.config["initial_capital"]
        self.max_drawdown: float = 0.0

    def _apply_slippage(self, price: float, side: str) -> float:
        slippage = self.config["slippage_pct"]
        if side == "buy":
            return price * (1 + slippage)
        return price * (1 - slippage)

    def _calculate_commission(self, price: float, quantity: int) -> float:
        pct_cost = price * quantity * self.config["transaction_cost_pct"]
        fixed_cost = self.config["transaction_cost_fixed"]
        share_cost = quantity * self.config["commission_per_share"]
        return pct_cost + fixed_cost + share_cost

    def _calculate_position_size(self, price: float) -> int:
        max_pct = self.config["max_position_pct"]
        available_capital = self.current_capital
        max_investment = available_capital * max_pct
        shares = int(max_investment / price)
        return max(1, shares)

    def enter_position(
        self,
        symbol: str,
        date: str,
        price: float,
        signal: str,
        strategy: str,
        position_type: str = "long"
    ) -> bool:
        if self.position is not None:
            return False
        
        slippage_price = self._apply_slippage(price, "buy")
        quantity = self._calculate_position_size(slippage_price)
        
        if quantity <= 0:
            return False
        
        cost = slippage_price * quantity
        commission = self._calculate_commission(slippage_price, quantity)
        total_cost = cost + commission
        
        if total_cost > self.current_capital:
            quantity = int(self.current_capital / slippage_price)
            if quantity <= 0:
                return False
            total_cost = slippage_price * quantity + self._calculate_commission(slippage_price, quantity)
        
        self.position = {
            "symbol": symbol,
            "entry_date": date,
            "entry_price": slippage_price,
            "quantity": quantity,
            "strategy": strategy,
            "signal_at_entry": signal,
            "position_type": position_type,
            "cost": total_cost,
            "commission": self._calculate_commission(slippage_price, quantity)
        }
        
        self.current_capital -= total_cost
        return True

    def exit_position(self, date: str, price: float, signal: str) -> Optional[Trade]:
        if self.position is None:
            return None
        
        slippage_price = self._apply_slippage(price, "sell")
        pos = self.position
        
        proceeds = slippage_price * pos["quantity"]
        commission = self._calculate_commission(slippage_price, pos["quantity"])
        total_proceeds = proceeds - commission
        
        exit_cost = slippage_price * pos["quantity"]
        pnl = total_proceeds - pos["cost"]
        pnl_pct = (pnl / pos["cost"]) * 100 if pos["cost"] > 0 else 0
        
        trade = Trade(
            symbol=pos["symbol"],
            entry_date=pos["entry_date"],
            entry_price=pos["entry_price"],
            exit_date=date,
            exit_price=slippage_price,
            quantity=pos["quantity"],
            position_type=pos["position_type"],
            pnl=pnl,
            pnl_pct=pnl_pct,
            strategy=pos["strategy"],
            signal_at_entry=pos["signal_at_entry"],
            signal_at_exit=signal
        )
        
        self.trades.append(trade)
        self.current_capital += total_proceeds
        
        self.position = None
        return trade

    def update_equity(self, date: str, price: float):
        equity = self.current_capital
        if self.position is not None:
            equity += self.position["quantity"] * price
        
        self.equity_curve.append({
            "date": date,
            "equity": equity,
            "capital": self.current_capital,
            "position_value": self.position["quantity"] * price if self.position else 0
        })
        
        if equity > self.peak_capital:
            self.peak_capital = equity
        
        drawdown = (self.peak_capital - equity) / self.peak_capital if self.peak_capital > 0 else 0
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown

    def get_equity(self, date: str, price: float) -> float:
        equity = self.current_capital
        if self.position is not None:
            equity += self.position["quantity"] * price
        return equity


def sma_crossover_strategy(
    data: pd.DataFrame,
    short_period: int = 20,
    long_period: int = 50
) -> str:
    """Simple Moving Average Crossover Strategy"""
    if len(data) < long_period + 1:
        return "hold"
    
    closes = data["Close"].values
    
    short_sma = np.mean(closes[-short_period:])
    long_sma = np.mean(closes[-long_period:])
    
    prev_short_sma = np.mean(closes[-(short_period + 1):-1])
    prev_long_sma = np.mean(closes[-(long_period + 1):-1])
    
    prev_cross = prev_short_sma - prev_long_sma
    curr_cross = short_sma - long_sma
    
    if prev_cross <= 0 and curr_cross > 0:
        return "buy"
    elif prev_cross >= 0 and curr_cross < 0:
        return "sell"
    
    return "hold"


def technical_strategy_wrapper(
    data: pd.DataFrame,
    strategy_func: Callable,
    lookback: int = 50
) -> str:
    """Wrapper for technical strategies from algorithms.py"""
    if len(data) < lookback:
        return "hold"
    
    dataSlice = data.tail(lookback)
    
    ohlc_data = {
        "open": dataSlice["Open"].values.tolist(),
        "high": dataSlice["High"].values.tolist(),
        "low": dataSlice["Low"].values.tolist(),
        "close": dataSlice["Close"].values.tolist(),
        "volume": dataSlice["Volume"].values.tolist()
    }
    
    try:
        return strategy_func(ohlc_data)
    except Exception as e:
        logger.warning(f"Strategy error: {e}")
        return "hold"


def ml_strategy_wrapper(
    data: pd.DataFrame,
    symbol: str,
    engine: Any,
    threshold: float = 0.6
) -> str:
    """Wrapper for ML-based strategies"""
    if not ML_AVAILABLE or engine is None:
        return "hold"
    
    try:
        close = data["Close"].values[-1]
        
        features = {
            "returns_1d": data["Close"].pct_change().iloc[-1] if len(data) > 1 else 0,
            "returns_5d": data["Close"].pct_change(5).iloc[-1] if len(data) > 5 else 0,
            "returns_10d": data["Close"].pct_change(10).iloc[-1] if len(data) > 10 else 0,
            "rsi": 50.0,
            "macd": 0.0,
            "macd_signal": 0.0,
            "macd_hist": 0.0,
            "bb_position": 0.5,
            "volume_ratio": 1.0,
            "momentum": 0.0,
            "price_change": 0.0,
            "high_low_ratio": 0.02
        }
        
        if hasattr(engine, "predict_signal"):
            result = engine.predict_signal(symbol, features)
            if result and hasattr(result, "confidence"):
                if result.confidence >= threshold:
                    return result.value
                return "hold"
        
    except Exception as e:
        logger.warning(f"ML strategy error: {e}")
    
    return "hold"


class MultiAgentStrategy:
    """Multi-agent recommendation strategy"""
    
    def __init__(self):
        self.algorithms = []
        if ALGORITHMS_AVAILABLE:
            self.algorithms = [
                support_resistance, pivot_points, ttm_squeeze,
                alligator_indicator, awesome_oscillator, fractals
            ]
    
    def generate_signal(self, data: pd.DataFrame) -> str:
        if not self.algorithms:
            return "hold"
        
        votes = {"buy": 0, "sell": 0, "hold": 0}
        
        for algo in self.algorithms:
            signal = technical_strategy_wrapper(data, algo)
            if signal in votes:
                votes[signal] += 1
        
        return max(votes, key=votes.get)


def _fetch_historical_data(
    symbol: str,
    start_date: str,
    end_date: str,
    interval: str = "1d"
) -> pd.DataFrame:
    """Fetch historical data using yfinance"""
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start_date, end=end_date, interval=interval)
        
        if df.empty:
            raise ValueError(f"No data fetched for {symbol}")
        
        df = df.reset_index()
        df.columns = [col.capitalize() if col != "Date" else "Date" for col in df.columns]
        
        return df
    except Exception as e:
        logger.error(f"Failed to fetch data for {symbol}: {e}")
        raise


def _calculate_metrics(
    trades: List[Trade],
    equity_curve: List[Dict],
    initial_capital: float,
    final_capital: float,
    start_date: str,
    end_date: str
) -> Dict:
    """Calculate comprehensive backtest metrics"""
    if not trades:
        return {
            "total_return": 0.0,
            "total_return_pct": 0.0,
            "annualized_return": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
            "max_drawdown_pct": 0.0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "avg_trade_duration": 0.0,
            "num_trades": 0,
            "num_winning_trades": 0,
            "num_losing_trades": 0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "largest_win": 0.0,
            "largest_loss": 0.0,
            "avg_position_size": 0.0,
            "total_commission": 0.0
        }
    
    pnls = [t.pnl for t in trades]
    winning_trades = [t for t in trades if t.pnl > 0]
    losing_trades = [t for t in trades if t.pnl < 0]
    
    total_return = final_capital - initial_capital
    total_return_pct = (total_return / initial_capital) * 100 if initial_capital > 0 else 0
    
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    years = max((end_dt - start_dt).days / 365.0, 1/365)
    annualized_return = ((final_capital / initial_capital) ** (1 / years) - 1) * 100 if initial_capital > 0 else 0
    
    if len(equity_curve) > 1:
        returns = []
        for i in range(1, len(equity_curve)):
            prev_equity = equity_curve[i - 1]["equity"]
            curr_equity = equity_curve[i]["equity"]
            if prev_equity > 0:
                returns.append((curr_equity - prev_equity) / prev_equity)
        
        returns = np.array(returns)
        if len(returns) > 0 and returns.std() > 0:
            sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252)
        else:
            sharpe_ratio = 0.0
    else:
        sharpe_ratio = 0.0
    
    peak_equity = 0.0
    max_dd = 0.0
    for eq in equity_curve:
        if eq["equity"] > peak_equity:
            peak_equity = eq["equity"]
        dd = (peak_equity - eq["equity"]) / peak_equity if peak_equity > 0 else 0
        if dd > max_dd:
            max_dd = dd
    
    win_rate = len(winning_trades) / len(trades) * 100 if trades else 0
    
    total_wins = sum(t.pnl for t in winning_trades) if winning_trades else 0
    total_losses = abs(sum(t.pnl for t in losing_trades)) if losing_trades else 0
    profit_factor = total_wins / total_losses if total_losses > 0 else 0
    
    durations = []
    for t in trades:
        entry = pd.to_datetime(t.entry_date)
        exit = pd.to_datetime(t.exit_date)
        durations.append((exit - entry).days)
    avg_duration = np.mean(durations) if durations else 0
    
    num_trades = len(trades)
    num_winning = len(winning_trades)
    num_losing = len(losing_trades)
    
    avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
    avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
    
    largest_win = max([t.pnl for t in trades]) if trades else 0
    largest_loss = min([t.pnl for t in trades]) if trades else 0
    
    avg_size = np.mean([t.quantity * t.entry_price for t in trades]) if trades else 0
    
    total_commission = sum(t.pnl * 0.001 for t in trades)
    
    return {
        "total_return": total_return,
        "total_return_pct": total_return_pct,
        "annualized_return": annualized_return,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_dd,
        "max_drawdown_pct": max_dd * 100,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "avg_trade_duration": avg_duration,
        "num_trades": num_trades,
        "num_winning_trades": num_winning,
        "num_losing_trades": num_losing,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "largest_win": largest_win,
        "largest_loss": largest_loss,
        "avg_position_size": avg_size,
        "total_commission": total_commission
    }


def backtest_strategy(
    symbol: str,
    strategy: Union[str, Callable, Dict],
    start_date: str,
    end_date: str,
    config: Optional[Dict] = None
) -> BacktestResult:
    """
    Run backtest for a single strategy.
    
    Parameters:
    -----------
    symbol : str
        Stock symbol to backtest
    strategy : str, callable, or dict
        Strategy to use. Can be:
        - 'sma_crossover': Simple moving average crossover
        - 'technical': Technical indicators from algorithms.py
        - 'ml': Machine learning predictions
        - 'multi_agent': Multi-agent recommendations
        - callable: Custom strategy function
        - dict: Strategy config with 'type' and parameters
    start_date : str
        Start date in 'YYYY-MM-DD' format
    end_date : str
        End date in 'YYYY-MM-DD' format
    config : dict, optional
        Backtest configuration
    
    Returns:
    --------
    BacktestResult
        Comprehensive backtest results
    """
    logger.info(f"Starting backtest for {symbol} from {start_date} to {end_date}")
    
    df = _fetch_historical_data(symbol, start_date, end_date)
    
    engine = BacktestEngine(config)
    
    strategy_name = "unknown"
    strategy_func = None
    ml_engine = None
    
    if isinstance(strategy, str):
        strategy_name = strategy
        if strategy == "sma_crossover":
            strategy_func = lambda data: sma_crossover_strategy(data)
        elif strategy == "technical" and ALGORITHMS_AVAILABLE:
            strategy_func = lambda data: technical_strategy_wrapper(data, support_resistance)
        elif strategy == "ml" and ML_AVAILABLE:
            ml_engine = MLPredictionEngine()
            strategy_func = lambda data: ml_strategy_wrapper(data, symbol, ml_engine)
        elif strategy == "multi_agent":
            ma_strategy = MultiAgentStrategy()
            strategy_func = lambda data: ma_strategy.generate_signal(data)
    elif callable(strategy):
        strategy_name = strategy.__name__
        strategy_func = strategy
    elif isinstance(strategy, dict):
        strategy_name = strategy.get("name", "custom")
        strategy_type = strategy.get("type", "sma_crossover")
        
        if strategy_type == "sma_crossover":
            short_p = strategy.get("short_period", 20)
            long_p = strategy.get("long_period", 50)
            strategy_func = lambda data: sma_crossover_strategy(data, short_p, long_p)
        elif strategy_type == "technical" and ALGORITHMS_AVAILABLE:
            algo_name = strategy.get("algorithm", "support_resistance")
            algo_func = globals().get(algo_name)
            if algo_func:
                strategy_func = lambda data: technical_strategy_wrapper(data, algo_func)
        elif strategy_type == "ml" and ML_AVAILABLE:
            ml_engine = MLPredictionEngine()
            strategy_func = lambda data: ml_strategy_wrapper(data, symbol, ml_engine)
    
    if strategy_func is None:
        strategy_func = lambda data: sma_crossover_strategy(data)
    
    for i in range(50, len(df)):
        date = df.iloc[i]["Date"].strftime("%Y-%m-%d") if isinstance(df.iloc[i]["Date"], pd.Timestamp) else str(df.iloc[i]["Date"])
        price = float(df.iloc[i]["Close"])
        
        data_slice = df.iloc[:i+1].copy()
        
        try:
            signal = strategy_func(data_slice)
        except Exception as e:
            logger.warning(f"Strategy error at {date}: {e}")
            signal = "hold"
        
        if engine.position is None:
            if signal == "buy":
                engine.enter_position(symbol, date, price, signal, strategy_name)
        else:
            if signal == "sell":
                engine.exit_position(date, price, signal)
        
        engine.update_equity(date, price)
    
    if engine.position is not None:
        last_date = df.iloc[-1]["Date"].strftime("%Y-%m-%d") if isinstance(df.iloc[-1]["Date"], pd.Timestamp) else str(df.iloc[-1]["Date"])
        last_price = float(df.iloc[-1]["Close"])
        engine.exit_position(last_date, last_price, "exit")
    
    final_capital = engine.current_capital
    metrics = _calculate_metrics(
        engine.trades,
        engine.equity_curve,
        engine.config["initial_capital"],
        final_capital,
        start_date,
        end_date
    )
    
    result = BacktestResult(
        strategy_name=strategy_name,
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        initial_capital=engine.config["initial_capital"],
        final_capital=final_capital,
        total_return=metrics["total_return"],
        total_return_pct=metrics["total_return_pct"],
        annualized_return=metrics["annualized_return"],
        sharpe_ratio=metrics["sharpe_ratio"],
        max_drawdown=metrics["max_drawdown"],
        max_drawdown_pct=metrics["max_drawdown_pct"],
        win_rate=metrics["win_rate"],
        profit_factor=metrics["profit_factor"],
        avg_trade_duration=metrics["avg_trade_duration"],
        num_trades=metrics["num_trades"],
        num_winning_trades=metrics["num_winning_trades"],
        num_losing_trades=metrics["num_losing_trades"],
        avg_win=metrics["avg_win"],
        avg_loss=metrics["avg_loss"],
        largest_win=metrics["largest_win"],
        largest_loss=metrics["largest_loss"],
        avg_position_size=metrics["avg_position_size"],
        total_commission=metrics["total_commission"],
        trades=[t.to_dict() for t in engine.trades],
        equity_curve=engine.equity_curve,
        config=engine.config
    )
    
    _save_result(result)
    
    logger.info(f"Backtest completed: {metrics['total_return_pct']:.2f}% return, {metrics['num_trades']} trades")
    
    return result


def compare_strategies(
    symbol: str,
    strategies: List[Union[str, Callable, Dict]],
    start_date: str,
    end_date: str,
    config: Optional[Dict] = None
) -> List[BacktestResult]:
    """
    Compare multiple strategies on the same data.
    
    Parameters:
    -----------
    symbol : str
        Stock symbol
    strategies : list
        List of strategies to compare
    start_date : str
        Start date
    end_date : str
        End date
    config : dict, optional
        Backtest configuration
    
    Returns:
    --------
    list
        List of BacktestResult for each strategy
    """
    logger.info(f"Comparing {len(strategies)} strategies for {symbol}")
    
    results = []
    
    for strategy in strategies:
        try:
            result = backtest_strategy(symbol, strategy, start_date, end_date, config)
            results.append(result)
        except Exception as e:
            logger.error(f"Error backtesting strategy {strategy}: {e}")
    
    return results


def optimize_parameters(
    symbol: str,
    strategy: str,
    param_grid: Dict[str, List[Any]],
    start_date: str,
    end_date: str,
    metric: str = "sharpe_ratio"
) -> Dict[str, Any]:
    """
    Optimize strategy parameters using grid search.
    
    Parameters:
    -----------
    symbol : str
        Stock symbol
    strategy : str
        Strategy type ('sma_crossover', etc.)
    param_grid : dict
        Parameter grid for optimization
    start_date : str
        Start date
    end_date : str
        End date
    metric : str
        Metric to optimize
    
    Returns:
    --------
    dict
        Best parameters and results
    """
    logger.info(f"Optimizing parameters for {strategy}")
    
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())
    
    best_result = None
    best_params = None
    best_metric_value = float('-inf')
    
    from itertools import product
    param_combinations = list(product(*param_values))
    
    for params in param_combinations:
        param_dict = dict(zip(param_names, params))
        
        strategy_config = {"type": strategy, **param_dict}
        
        try:
            result = backtest_strategy(symbol, strategy_config, start_date, end_date)
            
            metric_value = getattr(result, metric, 0)
            
            if metric_value > best_metric_value:
                best_metric_value = metric_value
                best_result = result
                best_params = param_dict
                
        except Exception as e:
            logger.warning(f"Error with params {param_dict}: {e}")
    
    return {
        "best_params": best_params,
        "best_result": best_result.to_dict() if best_result else None,
        "best_metric_value": best_metric_value,
        "metric": metric
    }


def walk_forward_validation(
    symbol: str,
    strategy: Union[str, Dict],
    train_periods: List[Tuple[str, str]],
    test_periods: List[Tuple[str, str]],
    config: Optional[Dict] = None
) -> List[BacktestResult]:
    """
    Perform walk-forward validation.
    
    Parameters:
    -----------
    symbol : str
        Stock symbol
    strategy : str or dict
        Strategy to validate
    train_periods : list
        Training periods [(start, end), ...]
    test_periods : list
        Testing periods [(start, end), ...]
    config : dict, optional
        Backtest configuration
    
    Returns:
    --------
    list
        List of test period results
    """
    logger.info(f"Starting walk-forward validation for {symbol}")
    
    results = []
    
    for i, (train_start, train_end) in enumerate(train_periods):
        test_start, test_end = test_periods[i]
        
        try:
            result = backtest_strategy(symbol, strategy, test_start, test_end, config)
            results.append(result)
            
            logger.info(f"Period {i+1}: {test_start} to {test_end} - {result.total_return_pct:.2f}%")
            
        except Exception as e:
            logger.error(f"Error in walk-forward period {i+1}: {e}")
    
    return results


def _init_db():
    """Initialize SQLite database for results"""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS backtest_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            strategy_name TEXT,
            symbol TEXT,
            start_date TEXT,
            end_date TEXT,
            total_return_pct REAL,
            sharpe_ratio REAL,
            max_drawdown_pct REAL,
            win_rate REAL,
            num_trades INTEGER,
            result_hash TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()


def _save_result(result: BacktestResult):
    """Save result to database and JSON"""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    result_hash = hashlib.md5(
        f"{result.strategy_name}_{result.symbol}_{result.start_date}_{result.end_date}".encode()
    ).hexdigest()
    
    try:
        cursor.execute("""
            INSERT OR REPLACE INTO backtest_results 
            (strategy_name, symbol, start_date, end_date, total_return_pct, 
             sharpe_ratio, max_drawdown_pct, win_rate, num_trades, result_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            result.strategy_name, result.symbol, result.start_date, result.end_date,
            result.total_return_pct, result.sharpe_ratio, result.max_drawdown_pct,
            result.win_rate, result.num_trades, result_hash
        ))
        
        conn.commit()
        
    except Exception as e:
        logger.warning(f"Failed to save to database: {e}")
    
    conn.close()
    
    json_path = RESULTS_DIR / f"{result_hash}.json"
    try:
        with open(json_path, "w") as f:
            json.dump(result.to_dict(), f, indent=2, default=str)
    except Exception as e:
        logger.warning(f"Failed to save JSON: {e}")


def get_backtest_results(strategy_name: Optional[str] = None) -> List[Dict]:
    """
    Retrieve past backtest results.
    
    Parameters:
    -----------
    strategy_name : str, optional
        Filter by strategy name
    
    Returns:
    --------
    list
        List of saved results
    """
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    if strategy_name:
        cursor.execute("""
            SELECT * FROM backtest_results 
            WHERE strategy_name = ?
            ORDER BY created_at DESC
        """, (strategy_name,))
    else:
        cursor.execute("""
            SELECT * FROM backtest_results 
            ORDER BY created_at DESC
        """)
    
    columns = [desc[0] for desc in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    
    return results


_init_db()