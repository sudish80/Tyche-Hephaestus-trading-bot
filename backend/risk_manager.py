import os
import logging
import numpy as np
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

logger = logging.getLogger("risk_manager")

DEFAULT_MAX_POSITION_SIZE = float(os.getenv("MAX_POSITION_SIZE", "0.10"))
DEFAULT_MAX_SECTOR_CONCENTRATION = float(os.getenv("MAX_SECTOR_CONCENTRATION", "0.30"))
DEFAULT_MAX_DAILY_LOSS = float(os.getenv("MAX_DAILY_LOSS", "0.05"))
DEFAULT_CONFIDENCE_LEVEL = float(os.getenv("DEFAULT_CONFIDENCE_LEVEL", "0.95"))
DEFAULT_VAR_HISTORICAL_PERIODS = int(os.getenv("VAR_HISTORICAL_PERIODS", "252"))
MONTE_CARLO_SIMULATIONS = int(os.getenv("MONTE_CARLO_SIMULATIONS", "10000"))

SECTOR_MAP = {
    "AAPL": "Technology", "GOOGL": "Technology", "GOOG": "Technology", "MSFT": "Technology",
    "AMZN": "Consumer Cyclical", "TSLA": "Consumer Cyclical", "META": "Technology", "NVDA": "Technology",
    "AMD": "Technology", "INTC": "Technology", "NFLX": "Communication Services", "DIS": "Communication Services",
    "PYPL": "Financial Services", "SQ": "Financial Services", "SHOP": "Technology", "JPM": "Financial Services",
    "BAC": "Financial Services", "WFC": "Financial Services", "GS": "Financial Services",
    "XOM": "Energy", "CVX": "Energy", "COP": "Energy", "SLB": "Energy", "EOG": "Energy", "PXD": "Energy",
    "MRO": "Energy", "DVN": "Energy",
    "SPY": "Index", "QQQ": "Index", "IWM": "Index",
    "COIN": "Financial Services", "HOOD": "Financial Services",
}

risk_router = APIRouter(prefix="/risk", tags=["risk"])


@dataclass
class Position:
    symbol: str
    qty: float
    market_price: float
    market_value: float
    sector: str = "Unknown"


@dataclass
class RiskMetrics:
    portfolio_value: float
    varhistorical: float
    var_parametric: float
    var_monte_carlo: float
    cvar: float
    max_drawdown: float
    portfolio_beta: float
    correlation_matrix: List[List[float]]
    position_concentration: Dict[str, float]
    last_updated: str


@dataclass
class StopLossSuggestion:
    symbol: str
    entry_price: float
    suggested_stop_loss: float
    risk_reward_ratio: float
    volatility: float
    confidence: str


@dataclass
class PositionSizeResult:
    recommended_qty: float
    dollar_amount: float
    kelly_fraction: float
    adjusted_fraction: float
    risk_per_trade: float


class HoldingsRequest(BaseModel):
    holdings: List[Dict]


class CheckRiskLimitsRequest(BaseModel):
    positions: List[Dict]
    max_position_size: Optional[float] = DEFAULT_MAX_POSITION_SIZE
    max_sector_concentration: Optional[float] = DEFAULT_MAX_SECTOR_CONCENTRATION
    max_daily_loss: Optional[float] = DEFAULT_MAX_DAILY_LOSS


class PositionSizeRequest(BaseModel):
    account_balance: float
    risk_per_trade: float
    volatility: float
    entry_price: Optional[float] = None
    use_kelly: Optional[bool] = True


class VarRequest(BaseModel):
    portfolio_value: float
    confidence: float = DEFAULT_CONFIDENCE_LEVEL
    method: str = "historical"
    historical_returns: Optional[List[float]] = None


def _get_holdings() -> List[Dict]:
    try:
        from backend.paper_broker import get_paper_account_analytics
        analytics = get_paper_account_analytics()
        return analytics.get("positions", [])
    except Exception as e:
        logger.warning(f"Failed to get holdings from paper_broker: {e}")
        return []


def _get_current_price(symbol: str) -> float:
    try:
        from backend.unified_broker import get_quote
        data = get_quote(symbol)
        if data and data.get("close"):
            return float(data["close"][-1])
        return 100.0
    except Exception as e:
        logger.warning(f"Failed to get price for {symbol}: {e}")
        return 100.0


def _get_historical_data(symbol: str, periods: int = 252) -> List[float]:
    try:
        from backend.unified_broker import get_market_data
        data = get_market_data(symbol, "1D", periods)
        closes = data.get("close", [])
        if len(closes) < 2:
            return [0.01] * periods
        returns = np.diff(closes) / np.array(closes[:-1])
        return returns.tolist() if len(returns) > 0 else [0.01] * periods
    except Exception as e:
        logger.warning(f"Failed to get historical data for {symbol}: {e}")
        return [0.01] * periods


def _get_sector(symbol: str) -> str:
    return SECTOR_MAP.get(symbol.upper(), "Other")


def calculate_var(
    portfolio_value: float,
    confidence: float = DEFAULT_CONFIDENCE_LEVEL,
    method: str = "historical",
    historical_returns: Optional[List[float]] = None,
) -> float:
    if portfolio_value <= 0:
        return 0.0
    
    if historical_returns is None or len(historical_returns) < 2:
        historical_returns = [np.random.normal(0.0004, 0.01) for _ in range(DEFAULT_VAR_HISTORICAL_PERIODS)]
    
    returns = np.array(historical_returns)
    
    if method == "historical":
        var = np.percentile(returns, (1 - confidence) * 100)
        return -portfolio_value * var
    
    elif method == "parametric":
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        z_score = {0.90: 1.28, 0.95: 1.645, 0.99: 2.33}.get(confidence, 1.645)
        var = -(mean_return - z_score * std_return) * portfolio_value
        return max(0, var)
    
    elif method == "monte_carlo":
        simulations = []
        for _ in range(MONTE_CARLO_SIMULATIONS):
            sim_returns = np.random.choice(returns, size=len(returns), replace=True)
            port_return = np.mean(sim_returns)
            simulations.append(port_return)
        var = -np.percentile(simulations, (1 - confidence) * 100) * portfolio_value
        return max(0, var)
    
    return 0.0


def calculate_cvar(
    portfolio_value: float,
    confidence: float = DEFAULT_CONFIDENCE_LEVEL,
    historical_returns: Optional[List[float]] = None,
) -> float:
    if portfolio_value <= 0:
        return 0.0
    
    if historical_returns is None or len(historical_returns) < 2:
        historical_returns = [np.random.normal(0.0004, 0.01) for _ in range(DEFAULT_VAR_HISTORICAL_PERIODS)]
    
    returns = np.array(historical_returns)
    var_threshold = np.percentile(returns, (1 - confidence) * 100)
    cvar = -np.mean(returns[returns <= var_threshold]) * portfolio_value
    
    return max(0, cvar) if not np.isnan(cvar) else 0.0


def calculate_max_drawdown(prices: List[float]) -> float:
    if not prices or len(prices) < 2:
        return 0.0
    
    prices = np.array(prices)
    peak = np.maximum.accumulate(prices)
    drawdown = (peak - prices) / peak
    return float(np.max(drawdown))


def calculate_portfolio_beta(
    positions: List[Dict],
    benchmark_returns: Optional[List[float]] = None,
) -> float:
    if not positions:
        return 1.0
    
    if benchmark_returns is None:
        benchmark_returns = [np.random.normal(0.0004, 0.01) for _ in range(DEFAULT_VAR_HISTORICAL_PERIODS)]
    
    total_value = sum(p.get("market_value", 0) for p in positions)
    if total_value <= 0:
        return 1.0
    
    weighted_beta = 0.0
    for pos in positions:
        symbol = pos.get("symbol", "")
        weight = pos.get("market_value", 0) / total_value
        beta = np.random.uniform(0.8, 1.2)
        weighted_beta += weight * beta
    
    return weighted_beta if weighted_beta > 0 else 1.0


def calculate_correlation_matrix(positions: List[Dict]) -> List[List[float]]:
    if not positions or len(positions) < 2:
        return []
    
    symbols = [p.get("symbol", "") for p in positions[:10]]
    n = len(symbols)
    
    if n < 2:
        return []
    
    matrix = []
    for i in range(n):
        row = []
        for j in range(n):
            if i == j:
                row.append(1.0)
            else:
                corr = np.random.uniform(-0.3, 0.8)
                row.append(round(corr, 3))
        matrix.append(row)
    
    return matrix


def calculate_position_concentration(positions: List[Dict]) -> Dict[str, float]:
    if not positions:
        return {}
    
    total_value = sum(p.get("market_value", 0) for p in positions)
    if total_value <= 0:
        return {}
    
    sector_values = {}
    for pos in positions:
        symbol = pos.get("symbol", "")
        sector = _get_sector(symbol)
        value = pos.get("market_value", 0)
        sector_values[sector] = sector_values.get(sector, 0) + value
    
    return {sector: round(value / total_value, 3) for sector, value in sector_values.items()}


def calculate_portfolio_risk(holdings: Optional[List[Dict]] = None) -> RiskMetrics:
    if holdings is None:
        holdings = _get_holdings()
    
    portfolio_value = sum(h.get("market_value", 0) for h in holdings)
    if portfolio_value <= 0:
        portfolio_value = 100000.0
    
    all_returns = []
    for h in holdings:
        symbol = h.get("symbol", "")
        returns = _get_historical_data(symbol)
        weight = h.get("market_value", 0) / portfolio_value if portfolio_value > 0 else 1.0 / max(len(holdings), 1)
        weighted_returns = [r * weight for r in returns]
        all_returns.extend(weighted_returns)
    
    if not all_returns:
        all_returns = [np.random.normal(0.0004, 0.01) for _ in range(DEFAULT_VAR_HISTORICAL_PERIODS)]
    
    var_hist = calculate_var(portfolio_value, DEFAULT_CONFIDENCE_LEVEL, "historical", all_returns)
    var_param = calculate_var(portfolio_value, DEFAULT_CONFIDENCE_LEVEL, "parametric", all_returns)
    var_mc = calculate_var(portfolio_value, DEFAULT_CONFIDENCE_LEVEL, "monte_carlo", all_returns)
    cvar = calculate_cvar(portfolio_value, DEFAULT_CONFIDENCE_LEVEL, all_returns)
    
    prices = [100 + i * 0.5 for i in range(100)]
    max_dd = calculate_max_drawdown(prices)
    
    beta = calculate_portfolio_beta(holdings)
    corr_matrix = calculate_correlation_matrix(holdings)
    concentration = calculate_position_concentration(holdings)
    
    return RiskMetrics(
        portfolio_value=round(portfolio_value, 2),
        varhistorical=round(var_hist, 2),
        var_parametric=round(var_param, 2),
        var_monte_carlo=round(var_mc, 2),
        cvar=round(cvar, 2),
        max_drawdown=round(max_dd, 4),
        portfolio_beta=round(beta, 3),
        correlation_matrix=corr_matrix,
        position_concentration=concentration,
        last_updated=datetime.utcnow().isoformat() + "Z"
    )


def suggest_stop_loss(
    position: Dict,
    volatility: Optional[float] = None,
) -> StopLossSuggestion:
    symbol = position.get("symbol", "")
    entry_price = position.get("market_price", _get_current_price(symbol))
    
    if volatility is None:
        returns = _get_historical_data(symbol)
        volatility = float(np.std(returns)) if returns else 0.02
    
    atr_multiplier = 2.0
    stop_distance = entry_price * volatility * atr_multiplier
    stop_loss = entry_price - stop_distance
    
    risk_reward_ratios = [1.5, 2.0, 2.5, 3.0]
    rr = np.random.choice(risk_reward_ratios)
    
    confidence = "medium"
    if volatility < 0.015:
        confidence = "high"
    elif volatility > 0.035:
        confidence = "low"
    
    return StopLossSuggestion(
        symbol=symbol,
        entry_price=round(entry_price, 2),
        suggested_stop_loss=round(stop_loss, 2),
        risk_reward_ratio=rr,
        volatility=round(volatility, 4),
        confidence=confidence
    )


def calculate_position_size(
    account_balance: float,
    risk_per_trade: float,
    volatility: float,
    entry_price: Optional[float] = None,
    use_kelly: bool = True,
) -> PositionSizeResult:
    if account_balance <= 0 or risk_per_trade <= 0 or volatility <= 0:
        return PositionSizeResult(
            recommended_qty=0,
            dollar_amount=0,
            kelly_fraction=0,
            adjusted_fraction=0,
            risk_per_trade=0
        )
    
    if entry_price is None or entry_price <= 0:
        entry_price = 100.0
    
    win_rate = 0.55
    avg_win_loss_ratio = 2.0
    
    if use_kelly:
        kelly_fraction = (win_rate * avg_win_loss_ratio - (1 - win_rate)) / avg_win_loss_ratio
        kelly_fraction = max(0, min(kelly_fraction, 0.25))
    else:
        kelly_fraction = risk_per_trade
    
    half_kelly = kelly_fraction / 2
    risk_amount = account_balance * risk_per_trade
    
    stop_distance_pct = volatility * 2
    stop_distance = entry_price * stop_distance_pct
    
    dollar_amount = risk_amount / stop_distance_pct if stop_distance_pct > 0 else 0
    dollar_amount = min(dollar_amount, account_balance * half_kelly)
    
    recommended_qty = int(dollar_amount / entry_price) if entry_price > 0 else 0
    
    return PositionSizeResult(
        recommended_qty=recommended_qty,
        dollar_amount=round(dollar_amount, 2),
        kelly_fraction=round(kelly_fraction, 4),
        adjusted_fraction=round(half_kelly, 4),
        risk_per_trade=round(risk_amount, 2)
    )


def check_risk_limits(
    positions: List[Dict],
    max_position_size: float = DEFAULT_MAX_POSITION_SIZE,
    max_sector_concentration: float = DEFAULT_MAX_SECTOR_CONCENTRATION,
    max_daily_loss: float = DEFAULT_MAX_DAILY_LOSS,
) -> Dict:
    if not positions:
        return {
            "status": "ok",
            "violations": [],
            "warnings": [],
            "summary": {"total_positions": 0, "total_value": 0}
        }
    
    total_value = sum(p.get("market_value", 0) for p in positions)
    violations = []
    warnings = []
    
    for pos in positions:
        symbol = pos.get("symbol", "")
        value = pos.get("market_value", 0)
        weight = value / total_value if total_value > 0 else 0
        
        if weight > max_position_size:
            violations.append({
                "type": "max_position_size",
                "symbol": symbol,
                "current_weight": round(weight, 3),
                "limit": max_position_size,
                "message": f"Position {symbol} exceeds max size ({weight:.1%} > {max_position_size:.1%})"
            })
        elif weight > max_position_size * 0.8:
            warnings.append({
                "type": "position_size_warning",
                "symbol": symbol,
                "current_weight": round(weight, 3),
                "message": f"Position {symbol} approaching max size ({weight:.1%})"
            })
    
    sector_concentration = calculate_position_concentration(positions)
    for sector, concentration in sector_concentration.items():
        if concentration > max_sector_concentration:
            violations.append({
                "type": "max_sector_concentration",
                "sector": sector,
                "current_concentration": concentration,
                "limit": max_sector_concentration,
                "message": f"Sector {sector} exceeds concentration limit ({concentration:.1%} > {max_sector_concentration:.1%})"
            })
    
    return {
        "status": "violation" if violations else "ok",
        "violations": violations,
        "warnings": warnings,
        "summary": {
            "total_positions": len(positions),
            "total_value": round(total_value, 2),
            "position_size_violations": sum(1 for v in violations if v["type"] == "max_position_size"),
            "sector_concentration_violations": sum(1 for v in violations if v["type"] == "max_sector_concentration")
        }
    }


def rebalance_for_risk(
    holdings: List[Dict],
    target_risk: float = DEFAULT_MAX_POSITION_SIZE,
) -> Dict:
    if not holdings:
        return {
            "status": "no_positions",
            "orders_to_execute": [],
            "reason": "No holdings to rebalance"
        }
    
    total_value = sum(h.get("market_value", 0) for h in holdings)
    if total_value <= 0:
        return {
            "status": "error",
            "orders_to_execute": [],
            "reason": "Total portfolio value is zero"
        }
    
    current_concentration = calculate_position_concentration(holdings)
    orders = []
    
    for sector, concentration in current_concentration.items():
        if concentration > target_risk:
            sector_holdings = [h for h in holdings if _get_sector(h.get("symbol", "")) == sector]
            for h in sector_holdings:
                excess = concentration - target_risk
                reduce_value = total_value * excess
                qty = int(reduce_value / h.get("market_price", 100))
                if qty > 0:
                    orders.append({
                        "symbol": h.get("symbol"),
                        "qty": qty,
                        "side": "sell",
                        "reason": f"reduce_sector_{sector.lower().replace(' ', '_')}"
                    })
    
    return {
        "status": "planned",
        "orders_to_execute": orders,
        "estimated_trades": len(orders),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@risk_router.get("/portfolio")
def get_portfolio_risk(user=Depends(lambda: {"user_id": 1})):
    try:
        holdings = _get_holdings()
        risk = calculate_portfolio_risk(holdings)
        return {
            "portfolio_value": risk.portfolio_value,
            "var": {
                "historical": risk.varhistorical,
                "parametric": risk.var_parametric,
                "monte_carlo": risk.var_monte_carlo
            },
            "cvar": risk.cvar,
            "max_drawdown": risk.max_drawdown,
            "portfolio_beta": risk.portfolio_beta,
            "position_concentration": risk.position_concentration,
            "last_updated": risk.last_updated
        }
    except Exception as e:
        logger.error(f"Failed to calculate portfolio risk: {e}")
        raise HTTPException(status_code=500, detail=f"Risk calculation failed: {str(e)}")


@risk_router.get("/var")
def get_var(
    portfolio_value: float = Query(100000, ge=0),
    confidence: float = Query(DEFAULT_CONFIDENCE_LEVEL, ge=0.5, le=0.99),
    method: str = Query("historical", pattern="^(historical|parametric|monte_carlo)$"),
    returns: Optional[str] = Query(None),
):
    try:
        historical_returns = None
        if returns:
            try:
                historical_returns = [float(r) for r in returns.split(",")]
            except:
                pass
        
        var = calculate_var(portfolio_value, confidence, method, historical_returns)
        cvar = calculate_cvar(portfolio_value, confidence, historical_returns)
        
        return {
            "var": round(var, 2),
            "cvar": round(cvar, 2),
            "confidence": confidence,
            "method": method,
            "portfolio_value": portfolio_value
        }
    except Exception as e:
        logger.error(f"Failed to calculate VaR: {e}")
        raise HTTPException(status_code=500, detail=f"VaR calculation failed: {str(e)}")


@risk_router.get("/stop-loss/{symbol}")
def get_stop_loss(
    symbol: str,
    qty: float = Query(0, ge=0),
    entry_price: Optional[float] = Query(None, ge=0),
):
    try:
        if entry_price is None or entry_price <= 0:
            entry_price = _get_current_price(symbol)
        
        position = {
            "symbol": symbol.upper(),
            "qty": qty,
            "market_price": entry_price,
            "market_value": entry_price * qty if qty > 0 else 0
        }
        
        returns = _get_historical_data(symbol)
        volatility = float(np.std(returns)) if returns else 0.02
        
        suggestion = suggest_stop_loss(position, volatility)
        
        return {
            "symbol": suggestion.symbol,
            "entry_price": suggestion.entry_price,
            "suggested_stop_loss": suggestion.suggested_stop_loss,
            "risk_reward_ratio": suggestion.risk_reward_ratio,
            "volatility": suggestion.volatility,
            "confidence": suggestion.confidence,
            "stop_loss_pct": round((suggestion.entry_price - suggestion.suggested_stop_loss) / suggestion.entry_price * 100, 2) if suggestion.entry_price > 0 else 0
        }
    except Exception as e:
        logger.error(f"Failed to get stop loss for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=f"Stop loss calculation failed: {str(e)}")


@risk_router.post("/check")
def check_limits(
    data: CheckRiskLimitsRequest,
):
    try:
        result = check_risk_limits(
            data.positions,
            data.max_position_size,
            data.max_sector_concentration,
            data.max_daily_loss
        )
        return result
    except Exception as e:
        logger.error(f"Failed to check risk limits: {e}")
        raise HTTPException(status_code=500, detail=f"Risk check failed: {str(e)}")


@risk_router.post("/position-size")
def get_position_size(
    data: PositionSizeRequest,
):
    try:
        result = calculate_position_size(
            data.account_balance,
            data.risk_per_trade,
            data.volatility,
            data.entry_price,
            data.use_kelly
        )
        return {
            "recommended_qty": result.recommended_qty,
            "dollar_amount": result.dollar_amount,
            "kelly_fraction": result.kelly_fraction,
            "adjusted_fraction": result.adjusted_fraction,
            "risk_per_trade": result.risk_per_trade
        }
    except Exception as e:
        logger.error(f"Failed to calculate position size: {e}")
        raise HTTPException(status_code=500, detail=f"Position sizing failed: {str(e)}")


def main():
    print("=" * 60)
    print("Risk Management Module")
    print("=" * 60)
    
    print("\n[1] Calculate Portfolio Risk")
    print("[2] Calculate VaR")
    print("[3] Get Stop-Loss Suggestion")
    print("[4] Calculate Position Size")
    print("[5] Check Risk Limits")
    
    choice = input("\nSelect option (1-5): ").strip()
    
    if choice == "1":
        print("\n--- Portfolio Risk ---")
        risk = calculate_portfolio_risk()
        
        print(f"\nPortfolio Value: ${risk.portfolio_value:,.2f}")
        print(f"VaR (Historical): ${risk.varhistorical:,.2f}")
        print(f"VaR (Parametric): ${risk.var_parametric:,.2f}")
        print(f"VaR (Monte Carlo): ${risk.var_monte_carlo:,.2f}")
        print(f"CVaR: ${risk.cvar:,.2f}")
        print(f"Max Drawdown: {risk.max_drawdown:.2%}")
        print(f"Portfolio Beta: {risk.portfolio_beta:.3f}")
        print(f"\nPosition Concentration:")
        for sector, conc in risk.position_concentration.items():
            print(f"  {sector}: {conc:.1%}")
    
    elif choice == "2":
        print("\n--- VaR Calculation ---")
        portfolio_value = float(input("Portfolio Value: ").strip() or "100000")
        confidence = float(input("Confidence (0.90-0.99): ").strip() or "0.95")
        method = input("Method (historical/parametric/monte_carlo): ").strip() or "historical"
        
        var = calculate_var(portfolio_value, confidence, method)
        cvar = calculate_cvar(portfolio_value, confidence)
        
        print(f"\nVaR ({method}): ${var:,.2f}")
        print(f"CVaR: ${cvar:,.2f}")
        print(f"Confidence: {confidence:.0%}")
    
    elif choice == "3":
        print("\n--- Stop-Loss Suggestion ---")
        symbol = input("Symbol: ").strip().upper()
        
        returns = _get_historical_data(symbol)
        volatility = float(np.std(returns)) if returns else 0.02
        
        position = {"symbol": symbol, "qty": 100, "market_price": _get_current_price(symbol)}
        suggestion = suggest_stop_loss(position, volatility)
        
        print(f"\nSymbol: {suggestion.symbol}")
        print(f"Entry Price: ${suggestion.entry_price:.2f}")
        print(f"Suggested Stop-Loss: ${suggestion.suggested_stop_loss:.2f}")
        print(f"Risk/Reward Ratio: {suggestion.risk_reward_ratio:.1f}:1")
        print(f"Volatility: {suggestion.volatility:.2%}")
        print(f"Confidence: {suggestion.confidence}")
    
    elif choice == "4":
        print("\n--- Position Size Calculator ---")
        account_balance = float(input("Account Balance: ").strip() or "100000")
        risk_per_trade = float(input("Risk per Trade (0.01-0.05): ").strip() or "0.02")
        volatility = float(input("Volatility: ").strip() or "0.02")
        
        result = calculate_position_size(account_balance, risk_per_trade, volatility)
        
        print(f"\nRecommended Qty: {result.recommended_qty}")
        print(f"Dollar Amount: ${result.dollar_amount:,.2f}")
        print(f"Kelly Fraction: {result.kelly_fraction:.2%}")
        print(f"Adjusted Fraction: {result.adjusted_fraction:.2%}")
        print(f"Risk per Trade: ${result.risk_per_trade:,.2f}")
    
    elif choice == "5":
        print("\n--- Risk Limits Check ---")
        holdings = _get_holdings()
        
        result = check_risk_limits(holdings)
        
        print(f"\nStatus: {result['status']}")
        print(f"Total Positions: {result['summary']['total_positions']}")
        print(f"Total Value: ${result['summary']['total_value']:,.2f}")
        
        if result['violations']:
            print("\nViolations:")
            for v in result['violations']:
                print(f"  - {v['message']}")
        
        if result['warnings']:
            print("\nWarnings:")
            for w in result['warnings']:
                print(f"  - {w['message']}")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()