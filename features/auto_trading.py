"""
Fully Autonomous Trading System
Automatically fetches market data, runs algorithms, and executes trades
"""
import os
import sys
import asyncio

# Fix for ib_insync Python 3.14+ compatibility
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())

import time
import logging
import schedule
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("auto_trading")

# Import required modules
try:
    from backend.unified_broker import get_market_data, submit_order
    from backend.algorithms import (
        support_resistance, pivot_points, fibonacci_retracement,
        accelerator_oscillator, awesome_oscillator, ttm_squeeze,
        alligator_indicator, elder_impulse_system, darvas_box,
        fractals, mcclellan_oscillator, advance_decline_line,
        woodie_pivot_points, demark_pivot_points, camarilla_pivot_points,
        fibonacci_extension, gann_fan, gann_square, market_profile,
        supply_demand_zones, order_blocks, fair_value_gap,
        volume_profile_vpvr, anchored_vwap, heikin_ashi,
        renko_charts, kagi_charts, point_figure, zig_zag_indicator,
        hurst_exponent, andrews_pitchfork
    )
    logger.info("All modules imported successfully")
except ImportError as e:
    logger.error(f"Import error: {e}")
    sys.exit(1)


# ============== CONFIGURATION ==============

class TradingConfig:
    """Trading configuration - Modify these values"""
    
    # Symbols to trade (add your preferred symbols)
    TRADE_SYMBOLS = os.getenv("TRADE_SYMBOLS", "AAPL,TSLA,MSFT,GOOG").split(",")
    
    # Trading settings
    TIMEFRAME = os.getenv("TRADE_TIMEFRAME", "1H")  # 1Min, 5Min, 15Min, 1H, 1D
    CONSENSUS_THRESHOLD = float(os.getenv("CONSENSUS_THRESHOLD", "0.8"))  # 80% agreement
    
    # Position sizing
    DEFAULT_QTY = float(os.getenv("DEFAULT_QTY", "10"))  # Default shares per trade
    USE_DYNAMIC_POSITION_SIZING = os.getenv("USE_DYNAMIC_POSITION_SIZING", "true").lower() == "true"
    RISK_PERCENT = float(os.getenv("RISK_PERCENT", "0.02"))  # 2% risk per trade
    
    # Broker (alpaca, binance, ib)
    BROKER = os.getenv("BROKER", "alpaca")
    
    # Trading hours (24-hour format)
    MARKET_OPEN_HOUR = 9
    MARKET_CLOSE_HOUR = 16
    TRADING_DAYS = [0, 1, 2, 3, 4]  # Monday=0, Friday=4
    
    # Risk management
    MAX_DAILY_TRADES = int(os.getenv("MAX_DAILY_TRADES", "10"))
    MAX_POSITION_SIZE = float(os.getenv("MAX_POSITION_SIZE", "1000"))
    ENABLE_STOP_LOSS = os.getenv("ENABLE_STOP_LOSS", "true").lower() == "true"
    STOP_LOSS_PERCENT = float(os.getenv("STOP_LOSS_PERCENT", "0.02"))  # 2%
    TAKE_PROFIT_PERCENT = float(os.getenv("TAKE_PROFIT_PERCENT", "0.04"))  # 4%
    
    # Enable/disable features
    DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"  # Paper trading only
    ENABLE_LOGGING = os.getenv("ENABLE_LOGGING", "true").lower() == "true"


# ============== ALGORITHMS ==============

class AlgorithmManager:
    """Manages all trading algorithms"""
    
    def __init__(self):
        self.algorithms = [
            ("Support/Resistance", support_resistance),
            ("Pivot Points", pivot_points),
            ("Fibonacci Retracement", fibonacci_retracement),
            ("Accelerator Oscillator", accelerator_oscillator),
            ("Awesome Oscillator", awesome_oscillator),
            ("TTM Squeeze", ttm_squeeze),
            ("Alligator", alligator_indicator),
            ("Elder Impulse", elder_impulse_system),
            ("Darvas Box", darvas_box),
            ("Fractals", fractals),
            ("McClellan Oscillator", mcclellan_oscillator),
            ("Advance/Decline", advance_decline_line),
            ("Woodie Pivot", woodie_pivot_points),
            ("DeMark Pivot", demark_pivot_points),
            ("Camarilla Pivot", camarilla_pivot_points),
            ("Fibonacci Extension", fibonacci_extension),
            ("Gann Fan", gann_fan),
            ("Gann Square", gann_square),
            ("Market Profile", market_profile),
            ("Supply/Demand", supply_demand_zones),
            ("Order Blocks", order_blocks),
            ("Fair Value Gap", fair_value_gap),
            ("Volume Profile", volume_profile_vpvr),
            ("Anchored VWAP", anchored_vwap),
            ("Heikin Ashi", heikin_ashi),
            ("Renko Charts", renko_charts),
            ("Kagi Charts", kagi_charts),
            ("Point & Figure", point_figure),
            ("Zig Zag", zig_zag_indicator),
            ("Hurst Exponent", hurst_exponent),
            ("Andrews Pitchfork", andrews_pitchfork),
        ]
        logger.info(f"Initialized {len(self.algorithms)} algorithms")
    
    def run_all(self, data: dict) -> dict:
        """Run all algorithms and return results"""
        results = {
            "buy": [],
            "sell": [],
            "hold": []
        }
        
        for name, algo_func in self.algorithms:
            try:
                signal = algo_func(data)
                results[signal].append(name)
            except Exception as e:
                logger.warning(f"Algorithm {name} failed: {e}")
        
        return results
    
    def get_consensus(self, results: dict) -> tuple:
        """Calculate consensus from algorithm results"""
        total = sum(len(v) for v in results.values())
        if total == 0:
            return "hold", 0.0
        
        buy_pct = len(results["buy"]) / total
        sell_pct = len(results["sell"]) / total
        
        if buy_pct >= TradingConfig.CONSENSUS_THRESHOLD:
            return "buy", buy_pct
        elif sell_pct >= TradingConfig.CONSENSUS_THRESHOLD:
            return "sell", sell_pct
        else:
            return "hold", max(buy_pct, sell_pct)


# ============== TRADING ENGINE ==============

class AutonomousTrading:
    """Main autonomous trading engine"""
    
    def __init__(self):
        self.config = TradingConfig()
        self.algo_manager = AlgorithmManager()
        self.trades_today = 0
        self.last_reset_date = datetime.now().date()
        
        logger.info(f"Autonomous Trading initialized")
        logger.info(f"Broker: {self.config.BROKER}")
        logger.info(f"Symbols: {self.config.TRADE_SYMBOLS}")
        logger.info(f"Consensus threshold: {self.config.CONSENSUS_THRESHOLD * 100}%")
        logger.info(f"Dry run: {self.config.DRY_RUN}")
    
    def is_trading_hours(self) -> bool:
        """Check if current time is within trading hours"""
        now = datetime.now()
        
        # Check if it's a trading day
        if now.weekday() not in self.config.TRADING_DAYS:
            return False
        
        # Check if within market hours
        current_hour = now.hour
        if self.config.MARKET_OPEN_HOUR <= current_hour < self.config.MARKET_CLOSE_HOUR:
            return True
        
        return False
    
    def reset_daily_counters(self):
        """Reset daily trade counters"""
        today = datetime.now().date()
        if today > self.last_reset_date:
            self.trades_today = 0
            self.last_reset_date = today
            logger.info("Daily trade counters reset")
    
    def calculate_position_size(self, symbol: str, current_price: float) -> float:
        """Calculate position size based on risk management"""
        if not self.config.USE_DYNAMIC_POSITION_SIZING:
            return self.config.DEFAULT_QTY
        
        # Dynamic sizing based on risk percentage
        # This would typically fetch account balance from broker
        # For now, use default
        return self.config.DEFAULT_QTY
    
    def execute_trade(self, symbol: str, action: str, qty: float) -> dict:
        """Execute a trade"""
        self.reset_daily_counters()
        
        # Check daily limit
        if self.trades_today >= self.config.MAX_DAILY_TRADES:
            logger.warning(f"Daily trade limit reached: {self.config.MAX_DAILY_TRADES}")
            return {"status": "rejected", "reason": "daily_limit_reached"}
        
        # Calculate stop loss and take profit
        stop_loss = None
        take_profit = None
        
        if self.config.ENABLE_STOP_LOSS:
            if action == "buy":
                stop_loss = current_price * (1 - self.config.STOP_LOSS_PERCENT)
                take_profit = current_price * (1 + self.config.TAKE_PROFIT_PERCENT)
            else:
                stop_loss = current_price * (1 + self.config.STOP_LOSS_PERCENT)
                take_profit = current_price * (1 - self.config.TAKE_PROFIT_PERCENT)
        
        # Execute or simulate
        if self.config.DRY_RUN:
            logger.info(f"[DRY RUN] {action.upper()} {qty} {symbol} @ {current_price}")
            return {"status": "success", "action": action, "symbol": symbol, "qty": qty, "mode": "dry_run"}
        
        try:
            result = submit_order(
                symbol=symbol,
                qty=qty,
                side=action,
                order_type="market",
                stop_loss=stop_loss,
                take_profit=take_profit
            )
            self.trades_today += 1
            logger.info(f"Trade executed: {action.upper()} {qty} {symbol}")
            return {"status": "success", "result": result}
        except Exception as e:
            logger.error(f"Trade failed: {e}")
            return {"status": "error", "error": str(e)}
    
    def trade_symbol(self, symbol: str) -> dict:
        """Trade a single symbol"""
        logger.info(f"Analyzing {symbol}...")
        
        try:
            # Fetch market data
            data = get_market_data(
                symbol=symbol,
                timeframe=self.config.TIMEFRAME,
                limit=100
            )
            
            if not data or not data.get("close"):
                logger.warning(f"No data available for {symbol}")
                return {"status": "skipped", "reason": "no_data"}
            
            # Get current price
            current_price = data["close"][-1]
            
            # Run algorithms
            results = self.algo_manager.run_all(data)
            
            # Get consensus
            action, confidence = self.algo_manager.get_consensus(results)
            
            logger.info(f"{symbol}: {action.upper()} (confidence: {confidence*100:.1f}%)")
            logger.info(f"  Buy signals: {len(results['buy'])}")
            logger.info(f"  Sell signals: {len(results['sell'])}")
            logger.info(f"  Hold signals: {len(results['hold'])}")
            
            # Execute trade if consensus reached
            if action != "hold":
                qty = self.calculate_position_size(symbol, current_price)
                result = self.execute_trade(symbol, action, qty)
                return result
            else:
                return {"status": "skipped", "reason": "no_consensus"}
                
        except Exception as e:
            logger.error(f"Error trading {symbol}: {e}")
            return {"status": "error", "error": str(e)}
    
    def run_cycle(self):
        """Run one trading cycle for all symbols"""
        if not self.is_trading_hours():
            logger.debug("Outside trading hours, skipping cycle")
            return
        
        logger.info("=" * 50)
        logger.info(f"Starting trading cycle at {datetime.now()}")
        
        for symbol in self.config.TRADE_SYMBOLS:
            self.trade_symbol(symbol)
        
        logger.info(f"Trading cycle complete")
        logger.info("=" * 50)
    
    def run(self):
        """Start the autonomous trading loop"""
        # Schedule trading cycles
        schedule.every().hour.do(self.run_cycle)
        
        # Also run immediately on start
        time.sleep(5)  # Wait for other systems to initialize
        self.run_cycle()
        
        logger.info("Autonomous trading started")
        logger.info("Press Ctrl+C to stop")
        
        # Main loop
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
        except KeyboardInterrupt:
            logger.info("Autonomous trading stopped")


# ============== MAIN ==============

def main():
    """Entry point"""
    trading = AutonomousTrading()
    trading.run()


if __name__ == "__main__":
    main()
