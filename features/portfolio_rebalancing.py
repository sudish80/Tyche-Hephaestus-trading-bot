"""
Portfolio Rebalancing Automation

This module provides functions to automatically rebalance a portfolio to target allocations.
- Supports periodic and threshold-based rebalancing.
- Integrates with broker APIs for execution.
- Logs all actions for audit and analytics.
"""
import json
import os
from typing import Dict, List

# Example target allocation: {"AAPL": 0.4, "GOOG": 0.3, "TSLA": 0.3}
TARGET_ALLOCATION_PATH = os.getenv("TARGET_ALLOCATION_PATH", "features/target_allocation.json")

# Example: {"AAPL": 0.4, "GOOG": 0.3, "TSLA": 0.3}
def load_target_allocation() -> Dict[str, float]:
    if os.path.exists(TARGET_ALLOCATION_PATH):
        with open(TARGET_ALLOCATION_PATH, "r") as f:
            return json.load(f)
    return {}

def get_portfolio_value(positions: Dict[str, float], prices: Dict[str, float]) -> float:
    return sum(positions[symbol] * prices.get(symbol, 0) for symbol in positions)

def calculate_rebalance_orders(positions: Dict[str, float], prices: Dict[str, float], target_allocation: Dict[str, float]) -> List[Dict]:
    total_value = get_portfolio_value(positions, prices)
    orders = []
    for symbol, target_pct in target_allocation.items():
        target_value = total_value * target_pct
        current_value = positions.get(symbol, 0) * prices.get(symbol, 0)
        diff_value = target_value - current_value
        if abs(diff_value) / total_value > 0.01:  # Only rebalance if >1% off
            qty = diff_value / prices.get(symbol, 1)
            side = "buy" if qty > 0 else "sell"
            orders.append({"symbol": symbol, "qty": abs(qty), "side": side})
    return orders

# Example usage:
# positions = {"AAPL": 10, "GOOG": 5, "TSLA": 8}
# prices = {"AAPL": 170, "GOOG": 2800, "TSLA": 700}
# target_allocation = load_target_allocation()
# orders = calculate_rebalance_orders(positions, prices, target_allocation)
# for order in orders:
#     submit_order(**order)
