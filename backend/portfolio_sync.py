import os
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime

logger = logging.getLogger("portfolio_sync")

DEFAULT_MAX_PORTFOLIO_RISK = float(os.getenv("PORTFOLIO_MAX_RISK", "0.02"))
DEFAULT_MAX_POSITIONS = int(os.getenv("PORTFOLIO_MAX_POSITIONS", "10"))
MIN_SCORE_THRESHOLD = 20
HIGH_SCORE_THRESHOLD = 35


def sync_portfolio_with_scan(scan_results: List[Dict], portfolio: Optional[Dict] = None) -> Dict:
    """
    Match scan results to current portfolio and generate recommendations.
    
    Args:
        scan_results: List of stock dicts from scanner (with symbol, score, price, etc.)
        portfolio: Current portfolio holdings (from paper_broker or unified_broker)
    
    Returns:
        Dict with sync status, recommendations, and portfolio analysis
    """
    if portfolio is None:
        portfolio = _get_current_portfolio()
    
    portfolio_symbols = {p["symbol"] for p in portfolio.get("positions", [])}
    scan_symbols = {s["symbol"] for s in scan_results}
    
    recommendations = {
        "buy": [],
        "sell": [],
        "hold": [],
        "reduce": [],
    }
    
    total_capital = portfolio.get("total_money", portfolio.get("portfolio_value", 100000))
    
    for stock in scan_results[:DEFAULT_MAX_POSITIONS]:
        symbol = stock["symbol"]
        score = stock.get("score", 0)
        
        if symbol in portfolio_symbols:
            if score < MIN_SCORE_THRESHOLD:
                recommendations["reduce"].append({
                    "symbol": symbol,
                    "score": score,
                    "reason": "low_score",
                    "action": "reduce"
                })
            else:
                recommendations["hold"].append({
                    "symbol": symbol,
                    "score": score,
                    "reason": "maintain",
                    "action": "hold"
                })
        else:
            if score >= HIGH_SCORE_THRESHOLD:
                position_size = calculate_position_size(score, total_capital, len(portfolio.get("positions", [])))
                recommendations["buy"].append({
                    "symbol": symbol,
                    "score": score,
                    "price": stock.get("price", 0),
                    "position_size": position_size,
                    "reason": "high_score_entry",
                    "action": "buy"
                })
    
    for position in portfolio.get("positions", []):
        symbol = position["symbol"]
        if symbol not in scan_symbols:
            stock_in_scan = next((s for s in scan_results if s["symbol"] == symbol), None)
            if stock_in_scan and stock_in_scan.get("score", 0) < MIN_SCORE_THRESHOLD:
                recommendations["sell"].append({
                    "symbol": symbol,
                    "score": stock_in_scan.get("score", 0),
                    "qty": position.get("qty", 0),
                    "reason": "not_in_scan",
                    "action": "sell"
                })
    
    return {
        "sync_status": "completed",
        "scan_count": len(scan_results),
        "portfolio_count": len(portfolio.get("positions", [])),
        "recommendations": recommendations,
        "total_capital": total_capital,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


def calculate_position_size(score: float, total_capital: float, current_positions: int = 0) -> float:
    """
    Calculate position size based on scan score.
    Higher score = larger position, respecting max portfolio risk.
    
    Args:
        score: Scan score (0-100)
        total_capital: Total portfolio capital
        current_positions: Current number of positions
    
    Returns:
        Dollar amount to allocate to this position
    """
    max_capital_per_position = (total_capital * DEFAULT_MAX_PORTFOLIO_RISK) / max(current_positions, 1)
    
    if score >= HIGH_SCORE_THRESHOLD:
        allocation_pct = 0.15
    elif score >= 25:
        allocation_pct = 0.10
    elif score >= 15:
        allocation_pct = 0.06
    else:
        allocation_pct = 0.03
    
    allocation = total_capital * allocation_pct
    return min(allocation, max_capital_per_position)


def rebalance_portfolio(holdings: List[Dict], new_signals: List[Dict]) -> Dict:
    """
    Rebalance portfolio based on new scan signals.
    
    Args:
        holdings: Current position holdings
        new_signals: New scan signals from scanner
    
    Returns:
        Dict with rebalance plan and orders to execute
    """
    if not holdings:
        holdings = []
    if not new_signals:
        new_signals = []
    
    current_symbols = {h["symbol"] for h in holdings}
    new_symbols = {s["symbol"] for s in new_signals}
    
    orders_to_execute = []
    total_capital = sum(h.get("market_value", 0) for h in holdings)
    
    symbols_to_remove = current_symbols - new_symbols
    for holding in holdings:
        if holding["symbol"] in symbols_to_remove:
            orders_to_execute.append({
                "symbol": holding["symbol"],
                "qty": holding.get("qty", 0),
                "side": "sell",
                "reason": "exit_position"
            })
    
    top_new_signals = [s for s in new_signals if s["symbol"] not in current_symbols][:DEFAULT_MAX_POSITIONS - len(holdings)]
    for signal in top_new_signals:
        if signal.get("score", 0) >= MIN_SCORE_THRESHOLD:
            position_size = calculate_position_size(signal["score"], total_capital, len(holdings))
            price = signal.get("price", 100)
            qty = int(position_size / price) if price > 0 else 0
            
            if qty > 0:
                orders_to_execute.append({
                    "symbol": signal["symbol"],
                    "qty": qty,
                    "side": "buy",
                    "price": price,
                    "score": signal.get("score", 0),
                    "reason": "enter_position"
                })
    
    return {
        "rebalance_status": "planned",
        "current_positions": len(holdings),
        "new_signals": len(new_signals),
        "orders_to_execute": orders_to_execute,
        "estimated_trades": len(orders_to_execute),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


def get_portfolio_recommendations(market: str = "US", force_refresh: bool = False) -> Dict:
    """
    Get buy/sell/hold recommendations by integrating scanner with portfolio.
    
    Args:
        market: Market to scan (US, India, Crypto, etc.)
        force_refresh: Force refresh of cached scan data
    
    Returns:
        Dict with recommendations and portfolio status
    """
    from backend.enhanced_scanner import scan_quick, scan_full
    
    try:
        scan_results = scan_quick(market, force_refresh)
    except Exception as e:
        logger.warning(f"scan_quick failed, using scan_full: {e}")
        scan_results = scan_full(market, force_refresh)
    
    portfolio = _get_current_portfolio()
    
    sync_result = sync_portfolio_with_scan(scan_results, portfolio)
    
    return {
        "market": market,
        "scan_timestamp": datetime.utcnow().isoformat() + "Z",
        "portfolio_value": portfolio.get("portfolio_value", 0),
        "cash": portfolio.get("cash", 0),
        "positions": portfolio.get("positions", []),
        "top_scan_stocks": scan_results[:10],
        "recommendations": sync_result["recommendations"],
        "sync_status": sync_result["sync_status"]
    }


def _get_current_portfolio() -> Dict:
    """Get current portfolio from paper_broker."""
    try:
        from backend.paper_broker import get_paper_account_analytics
        return get_paper_account_analytics()
    except ImportError:
        logger.warning("paper_broker not available, using empty portfolio")
        return {
            "total_money": 100000,
            "cash": 100000,
            "portfolio_value": 100000,
            "positions": []
        }


def execute_orders(orders: List[Dict], broker: str = "paper") -> Dict:
    """
    Execute orders via unified_broker.
    
    Args:
        orders: List of order dicts with symbol, qty, side
        broker: Broker to use (paper, alpaca, binance, ib)
    
    Returns:
        Dict with execution results
    """
    results = []
    
    for order in orders:
        try:
            from backend.unified_broker import submit_order
            
            result = submit_order(
                symbol=order["symbol"],
                qty=order.get("qty", 0),
                side=order.get("side", "buy"),
                order_type=order.get("type", "market")
            )
            
            results.append({
                "symbol": order["symbol"],
                "status": "executed",
                "order_id": result.order_id if result else None
            })
        except Exception as e:
            logger.error(f"Order execution failed for {order.get('symbol')}: {e}")
            results.append({
                "symbol": order.get("symbol"),
                "status": "failed",
                "error": str(e)
            })
    
    return {
        "execution_status": "completed",
        "total_orders": len(orders),
        "results": results,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


def main():
    print("=" * 60)
    print("Portfolio Sync Module")
    print("=" * 60)
    
    print("\n[1] Get Portfolio Recommendations")
    print("[2] Sync Portfolio with Scan")
    print("[3] View Current Portfolio")
    print("[4] Run Rebalance Analysis")
    
    choice = input("\nSelect option (1-4): ").strip()
    
    if choice == "1":
        print("\n--- Portfolio Recommendations ---")
        result = get_portfolio_recommendations("US")
        
        print(f"\nPortfolio Value: ${result.get('portfolio_value', 0):,.2f}")
        print(f"Cash: ${result.get('cash', 0):,.2f}")
        
        recs = result.get("recommendations", {})
        
        print("\n--- BUY Recommendations ---")
        for r in recs.get("buy", [])[:5]:
            print(f"  {r['symbol']}: Score {r['score']} | Size: ${r.get('position_size', 0):,.0f}")
        
        print("\n--- HOLD Recommendations ---")
        for r in recs.get("hold", [])[:5]:
            print(f"  {r['symbol']}: Score {r['score']}")
        
        print("\n--- SELL Recommendations ---")
        for r in recs.get("sell", [])[:5]:
            print(f"  {r['symbol']}: Score {r.get('score', 0)}")
        
        print("\n--- REDUCE Recommendations ---")
        for r in recs.get("reduce", [])[:5]:
            print(f"  {r['symbol']}: Score {r['score']}")
        
        print("\n--- Top Scan Stocks ---")
        for stock in result.get("top_scan_stocks", [])[:5]:
            print(f"  {stock['symbol']}: ${stock.get('price', 0):.2f} | Score: {stock.get('score', 0)}")
    
    elif choice == "2":
        print("\n--- Sync Portfolio with Scan ---")
        from backend.enhanced_scanner import scan_quick
        
        scan_results = scan_quick("US")
        portfolio = _get_current_portfolio()
        
        result = sync_portfolio_with_scan(scan_results, portfolio)
        
        print(f"\nSync Status: {result.get('sync_status')}")
        print(f"Scan Count: {result.get('scan_count')}")
        print(f"Portfolio Count: {result.get('portfolio_count')}")
        print(f"Total Capital: ${result.get('total_capital', 0):,.2f}")
        
        recs = result.get("recommendations", {})
        print(f"\nBuy Signals: {len(recs.get('buy', []))}")
        print(f"Sell Signals: {len(recs.get('sell', []))}")
        print(f"Hold Signals: {len(recs.get('hold', []))}")
    
    elif choice == "3":
        print("\n--- Current Portfolio ---")
        portfolio = _get_current_portfolio()
        
        print(f"\nTotal Money: ${portfolio.get('total_money', 0):,.2f}")
        print(f"Cash: ${portfolio.get('cash', 0):,.2f}")
        print(f"Portfolio Value: ${portfolio.get('portfolio_value', 0):,.2f}")
        
        print("\nPositions:")
        for pos in portfolio.get("positions", []):
            print(f"  {pos['symbol']}: {pos.get('qty', 0)} shares @ ${pos.get('market_price', 0):.2f}")
    
    elif choice == "4":
        print("\n--- Rebalance Analysis ---")
        from backend.enhanced_scanner import scan_quick
        
        scan_results = scan_quick("US")
        portfolio = _get_current_portfolio()
        
        holdings = portfolio.get("positions", [])
        rebalance = rebalance_portfolio(holdings, scan_results)
        
        print(f"\nRebalance Status: {rebalance.get('rebalance_status')}")
        print(f"Current Positions: {rebalance.get('current_positions')}")
        print(f"New Signals: {rebalance.get('new_signals')}")
        print(f"Estimated Trades: {rebalance.get('estimated_trades')}")
        
        print("\nOrders to Execute:")
        for order in rebalance.get("orders_to_execute", [])[:10]:
            print(f"  {order['side'].upper()} {order['symbol']}: {order.get('qty', 0)} - {order.get('reason')}")
    
    print("\n" + "=" * 60)
    print("Portfolio sync complete!")


if __name__ == "__main__":
    main()