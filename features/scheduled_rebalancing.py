"""
Scheduled Portfolio Rebalancing

This module schedules periodic rebalancing and connects to live portfolio data via broker API.
"""
import time
import schedule
from features.portfolio_rebalancing import load_target_allocation, calculate_rebalance_orders
from backend.unified_broker import submit_order
# Example: from backend.broker_api import get_live_positions, get_live_prices

def get_live_positions():
    # Use Alpaca API to fetch live positions
    from backend.broker_api import _get_alpaca_api
    api = _get_alpaca_api()
    positions = api.list_positions()
    return {pos.symbol: float(pos.qty) for pos in positions}

def get_live_prices():
    # Use Alpaca API to fetch latest prices for each position
    from backend.broker_api import _get_alpaca_api
    api = _get_alpaca_api()
    positions = api.list_positions()
    prices = {}
    for pos in positions:
        symbol = pos.symbol
        try:
            trade = api.get_latest_trade(symbol)
            prices[symbol] = float(trade.price)
        except Exception:
            prices[symbol] = 0.0
    return prices

def rebalance_job():
    positions = get_live_positions()
    prices = get_live_prices()
    target_allocation = load_target_allocation()
    orders = calculate_rebalance_orders(positions, prices, target_allocation)
    for order in orders:
        submit_order(order["symbol"], order["qty"], order["side"])
        import logging
        logger = logging.getLogger("scheduled_rebalancing")
        logger.info(f"Rebalance order submitted: {order}")

# Schedule rebalancing every day at 16:00 (market close)
schedule.every().day.at("16:00").do(rebalance_job)


# Use shared scheduler loop utility from news_service.scheduler
def run_scheduler_loop():
    import time
    import schedule
    import logging
    logger = logging.getLogger("scheduled_rebalancing")
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            logger.error(f"Scheduler run_pending error: {e}")
        time.sleep(60)

if __name__ == "__main__":
    run_scheduler_loop()
