import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import time
import threading

SP500_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA", "BRK-B", "UNH", "JNJ", 
                 "XOM", "JPM", "V", "PG", "MA", "HD", "CVX", "LLY", "ABBV", "MRK", "PEP", "KO", 
                 "COST", "AVGO", "TMO", "MCD", "WMT", "CSCO", "ACN", "ABT", "DHR", "NKE", "ADBE",
                 "CRM", "TXN", "PM", "NEE", "UPS", "MS", "RTX", "BMY", "ORCL", "HON", "INTC", 
                 "QCOM", "UNP", "IBM", "AMD", "SBUX", "T", "BA", "GE", "CAT", "AMGN", "GS", "LOW",
                 "DE", "BLK", "MMM", "CVS", "SPGI", "AXP", "BKNG", "MO", "GILD", "ISRG", "MDLZ",
                 "CHTR", "C", "ADP", "CI", "FIS", "MDT", "REGN", "ZTS", "TJX", "SYK", "PLD", "USB",
                 "BDX", "CB", "MOH", "SCHW", "SO", "DUK", "NSC", "TMUS", "CME", "ITW", "ETN", "BSX",
                 "PNC", "CL", "CSX", "EMR", "EOG", "FISV", "GD", "MU", "SHW", "APD", "MCK", "AIG",
                 "MMC", "NOC", "EQIX", "KLAC", "TGT", "PSA", "WM", "SPG", "HUM", "ELV", "DG", "AON",
                 "SLB", "HCA", "AMAT", "MSI", "SYY", "ORLY", "PH", "MCO", "EW", "GM", "TFC", "NEM"]

NASDAQ100_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA", "BRK-B", "AVGO", "COST",
                     "PEP", "MCD", "CSCO", "ADBE", "CRM", "TXN", "ACN", "ABT", "DHR", "NKE", "NFLX",
                     "INTC", "AMD", "QCOM", "TXN", "AMGN", "INTU", "AMAT", "BKNG", "ISRG", "MDLZ",
                     "ADP", "NOW", "GILD", "SYK", "REGN", "ZTS", "EQIX", "LRCX", "MU", "KLAC",
                     "SNPS", "PANW", "ORLY", "CDNS", "MCHP", "APD", "AZO", "TEL", "CTAS", "PCAR",
                     "FTNT", "PAYX", "ODFL", "CPRT", "FAST", "ROST", "IDXX", "DLTR", "CTSH", "CMCSA"]

INDIAN_STOCKS = {
    "NIFTY50": ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", "ITC.NS", "SBIN.NS", "HINDUNILVR.NS", 
                "KOTAKBANK.NS", "HDFC.NS", "AXISBANK.NS", "LT.NS", "SUNPHARMA.NS", "BAJFINANCE.NS", "ASIANPAINT.NS",
                "MARUTI.NS", "TITAN.NS", "WIPRO.NS", "ULTRACEMCO.NS", "TATASTEEL.NS", "NESTLEIND.NS", "POWERGRID.NS",
                "COALINDIA.NS", "NTPC.NS", "ONGC.NS", "IOC.NS", "SBILIFE.NS", "BHARTIARTL.NS", "GRASIM.NS", "DIVISLAB.NS",
                "HCLTECH.NS", "TECHM.NS", "TATAMOTORS.NS", "ADANIPORTS.NS", "CIPLA.NS", "DRREDDY.NS", "EIDPARRY.NS",
                "ADANIENT.NS", "TATACONSUM.NS", "BAJAJFINSV.NS", "JINDALSTEL.NS", "JSWSTEEL.NS", "ADANIGREEN.NS",
                "M&M.NS", "INDUSINDBK.NS", "BPCL.NS", "VEDL.NS", "HINDPETRO.NS", "ICICIPRUL.NS", "KVA.NS", "RECLTD.NS"],
    "NIFTY100": ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", "ITC.NS", "SBIN.NS", "HINDUNILVR.NS",
                "KOTAKBANK.NS", "HDFC.NS", "AXISBANK.NS", "LT.NS", "SUNPHARMA.NS", "BAJFINANCE.NS", "ASIANPAINT.NS",
                "MARUTI.NS", "TITAN.NS", "WIPRO.NS", "ULTRACEMCO.NS", "TATASTEEL.NS", "NESTLEIND.NS", "POWERGRID.NS",
                "COALINDIA.NS", "NTPC.NS", "ONGC.NS", "IOC.NS", "SBILIFE.NS", "BHARTIARTL.NS", "GRASIM.NS", "DIVISLAB.NS",
                "HCLTECH.NS", "TECHM.NS", "TATAMOTORS.NS", "ADANIPORTS.NS", "CIPLA.NS", "DRREDDY.NS", "ADANIENT.NS",
                "TATACONSUM.NS", "BAJAJFINSV.NS", "JINDALSTEL.NS", "JSWSTEEL.NS", "M&M.NS", "INDUSINDBK.NS", "BPCL.NS",
                "VEDL.NS", "HINDPETRO.NS", "KVA.NS", "AUROPHARMA.NS", "PIDILITIND.NS", "CONCOR.NS", "GICRE.NS", "HAL.NS",
                "LIC.NS", "MUTHOOTFIN.NS", "SHREECEM.NS", "SIEMENS.NS", "TATAELXSI.NS", "VEDA.NS", "VOLTAS.NS", "ZEEL.NS"],
    "NIFTY200": []
}

CRYPTO_SYMBOLS = ["BTC-USD", "ETH-USD", "BNB-USD", "XRP-USD", "ADA-USD", "DOGE-USD", "SOL-USD",
                  "DOT-USD", "MATIC-USD", "LTC-USD", "SHIB-USD", "TRX-USD", "AVAX-USD", "LINK-USD",
                  "ATOM-USD", "UNI-USD", "XMR-USD", "ETC-USD", "XLM-USD", "BCH-USD", "ALGO-USD",
                  "VET-USD", "FIL-USD", "NEAR-USD", "HBAR-USD", "THETA-USD", "AXS-USD", "AAVE-USD",
                  "EOS-USD", "MKR-USD", "RUNE-USD", "SNX-USD", "NEO-USD", "KAVA-USD", "COMP-USD"]

UK_STOCKS = {
    "FTSE100": ["HSBA.L", "SHEL.L", "AZN.L", "ULVR.L", "BP.L", "GSK.L", "REL.L", "LSEG.L", 
                "DGE.L", "BATS.L", "RIO.L", "LGEN.L", "PRU.L", "AAL.L", "BT-A.L", "SSE.L", 
                "NG.L", "VOD.L", "FLTR.L", "ADM.L"]
}

EUROPE_STOCKS = {
    "DAX": ["SAP.DE", "SIEMENS.DE", "LVMH.PA", "LORAL.PA", "TOTAL.PA", "SAN.PA", "BNP.PA", 
            "AXA.PA", "DBK.DE", "BMW.DE", "MBG.DE"],
    "STOXX50": ["SAP.DE", "SIEMENS.DE", "LVMH.PA", "TOTAL.PA", "SAN.PA", "BNP.PA", "AXA.PA", 
                "DBK.DE", "ENEL.MI", "INTU.MI", "ISP.MI", "NESN.CH", "NOVN.CH", "UBSG.CH", 
                "ROG.CH", "HOLN.CH"]
}

ASIA_STOCKS = {
    "Japan": ["7203.T", "6758.T", "9984.T", "9432.T"],
    "China": ["00700.HK", "09988.HK", "600519.SS", "0939.HK"],
    "SouthKorea": ["005930.KS", "000660.KS"],
    "Australia": ["CBA.AX", "BHP.AX", "WOW.AX", "WES.AX", "ANZ.AX"]
}

SECTORS = {
    "Technology": ["AAPL", "MSFT", "GOOGL", "NVDA", "INTC", "AMD", "CSCO", "ORCL", "IBM", "ADBE", "CRM", "TXN", "QCOM"],
    "Finance": ["JPM", "BAC", "WFC", "GS", "MS", "C", "AXP", "BLK", "SCHW", "USB", "PNC", "COF"],
    "Healthcare": ["UNH", "JNJ", "PFE", "MRK", "ABBV", "LLY", "BMY", "AMGN", "GILD", "REGN", "VRTX", "ISRG"],
    "Energy": ["XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PSX", "VLO", "OXY", "HAL"],
    "Consumer": ["PG", "KO", "PEP", "WMT", "HD", "COST", "MCD", "NKE", "SBUX", "TGT", "TJX", "DG"],
    "Industrial": ["CAT", "BA", "GE", "MMM", "DE", "UPS", "RTX", "HON", "LMT", "GD", "NSC"],
    "Utilities": ["NEE", "DUK", "SO", "D", "AEP", "SRE", "EXC", "XEL", "ED", "WEC"],
    "Real Estate": ["PLD", "AMT", "EQIX", "CCI", "PSA", "SPG", "O", "WELL", "AVB", "EQR"],
    "Materials": ["LIN", "APD", "SHW", "ECL", "NEM", "FCX", "AA", "NUE", "DOW", "DDG"],
    "Communication": ["META", "NFLX", "CMCSA", "CHTR", "T", "VZ", "TMUS", "DIS", "WBD", "PARA"]
}

CACHE = {}
CACHE_DURATION = 300
REQUEST_LOCK = threading.Lock()
REQUEST_COUNT = defaultdict(int)
REQUEST_WINDOW = 60

def get_rate_limited_ticker(symbols: List[str], delay: float = 0.3) -> Dict:
    global REQUEST_COUNT
    
    with REQUEST_LOCK:
        current_minute = int(time.time() // REQUEST_WINDOW)
        
        if sum(REQUEST_COUNT.values()) >= 50:
            sleep_time = REQUEST_WINDOW - (time.time() % REQUEST_WINDOW)
            if sleep_time > 0:
                time.sleep(sleep_time)
            REQUEST_COUNT.clear()
        
        REQUEST_COUNT[current_minute] += len(symbols)
    
    if len(symbols) > 100:
        chunks = [symbols[i:i+50] for i in range(0, len(symbols), 50)]
        all_data = {}
        for chunk in chunks:
            try:
                tickers = yf.Tickers(" ".join(chunk))
                for sym in chunk:
                    try:
                        ticker = tickers.tickers.get(sym)
                        if ticker:
                            info = ticker.info
                            all_data[sym] = {
                                "symbol": sym,
                                "name": info.get("shortName", info.get("longName", sym)),
                                "price": info.get("currentPrice", info.get("regularMarketPrice", 0)),
                                "volume": info.get("volume", 0),
                                "change": info.get("regularMarketChangePercent", 0),
                                "marketCap": info.get("marketCap", 0),
                                "sector": info.get("sector", "Unknown"),
                                "peRatio": info.get("trailingPE", 0),
                            }
                    except:
                        pass
                time.sleep(delay)
            except:
                pass
        return all_data
    
    try:
        tickers = yf.Tickers(" ".join(symbols))
        result = {}
        
        for sym in symbols:
            try:
                ticker = tickers.tickers.get(sym)
                if ticker:
                    info = ticker.info
                    result[sym] = {
                        "symbol": sym,
                        "name": info.get("shortName", info.get("longName", sym)),
                        "price": info.get("currentPrice", info.get("regularMarketPrice", 0)),
                        "volume": info.get("volume", 0),
                        "change": info.get("regularMarketChangePercent", 0),
                        "marketCap": info.get("marketCap", 0),
                        "sector": info.get("sector", "Unknown"),
                        "peRatio": info.get("trailingPE", 0),
                    }
            except:
                result[sym] = {"symbol": sym, "name": sym, "price": 0, "volume": 0, "change": 0,
                              "marketCap": 0, "sector": "Unknown", "peRatio": 0}
        
        return result
    except Exception as e:
        return {sym: {"symbol": sym, "name": sym, "price": 0, "volume": 0, "change": 0,
                      "marketCap": 0, "sector": "Unknown", "peRatio": 0} for sym in symbols}

def calculate_rsi(prices: pd.Series, period: int = 14) -> float:
    if len(prices) < period + 1:
        return 50
    
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    
    return round(rsi.fillna(50).iloc[-1], 2)

def get_rsi_for_symbol(symbol: str) -> float:
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="2mo")
        
        if len(hist) < 15:
            return 50
        
        return calculate_rsi(hist["Close"])
    except:
        return 50

def calculate_technical_score(stock_data: Dict, rsi: float) -> float:
    score = 0
    
    if stock_data.get("change", 0) > 5:
        score += 25
    elif stock_data.get("change", 0) > 2:
        score += 15
    elif stock_data.get("change", 0) > 0:
        score += 5
    elif stock_data.get("change", 0) < -5:
        score -= 10
    
    if rsi < 30:
        score += 20
    elif rsi > 70:
        score -= 10
    
    if stock_data.get("volume", 0) > 10_000_000:
        score += 15
    elif stock_data.get("volume", 0) > 1_000_000:
        score += 10
    
    if stock_data.get("marketCap", 0) > 100_000_000_000:
        score += 10
    
    return score

def get_cached_data(symbols: List[str], force_refresh: bool = False) -> Dict:
    cache_key = tuple(sorted(symbols))
    current_time = time.time()
    
    if not force_refresh and cache_key in CACHE:
        cached = CACHE[cache_key]
        if current_time - cached["timestamp"] < CACHE_DURATION:
            return cached["data"]
    
    data = get_rate_limited_ticker(symbols)
    CACHE[cache_key] = {"data": data, "timestamp": current_time}
    
    return data

def scan_quick(market: str = "US", force_refresh: bool = False) -> List[Dict]:
    if market == "US":
        symbols = SP500_SYMBOLS[:50]
    elif market == "India":
        symbols = INDIAN_STOCKS["NIFTY50"]
    elif market == "Crypto":
        symbols = CRYPTO_SYMBOLS[:30]
    elif market == "UK":
        symbols = UK_STOCKS["FTSE100"]
    elif market == "Europe":
        symbols = EUROPE_STOCKS["DAX"] + EUROPE_STOCKS["STOXX50"]
        symbols = list(dict.fromkeys(symbols))
    elif market == "Asia":
        symbols = (ASIA_STOCKS["Japan"] + ASIA_STOCKS["China"] + 
                   ASIA_STOCKS["SouthKorea"] + ASIA_STOCKS["Australia"])
    else:
        symbols = SP500_SYMBOLS[:50]
    
    raw_data = get_cached_data(symbols, force_refresh)
    results = []
    
    for sym, data in raw_data.items():
        if data.get("price", 0) > 0:
            rsi = get_rsi_for_symbol(sym) if data.get("volume", 0) > 100000 else 50
            score = calculate_technical_score(data, rsi)
            
            results.append({
                "symbol": data["symbol"],
                "name": data["name"],
                "price": data["price"],
                "volume": data["volume"],
                "change": data["change"],
                "sector": data["sector"],
                "rsi": rsi,
                "score": score
            })
    
    results.sort(key=lambda x: x["volume"], reverse=True)
    return results[:50]

def scan_full(market: str = "US", force_refresh: bool = False) -> List[Dict]:
    if market == "US":
        symbols = SP500_SYMBOLS + NASDAQ100_SYMBOLS
        symbols = list(dict.fromkeys(symbols))[:500]
    elif market == "India":
        symbols = INDIAN_STOCKS["NIFTY50"] + INDIAN_STOCKS["NIFTY100"]
        symbols = list(dict.fromkeys(symbols))
    elif market == "Crypto":
        symbols = CRYPTO_SYMBOLS
    elif market == "UK":
        symbols = UK_STOCKS["FTSE100"]
    elif market == "Europe":
        symbols = EUROPE_STOCKS["DAX"] + EUROPE_STOCKS["STOXX50"]
        symbols = list(dict.fromkeys(symbols))
    elif market == "Asia":
        symbols = (ASIA_STOCKS["Japan"] + ASIA_STOCKS["China"] + 
                   ASIA_STOCKS["SouthKorea"] + ASIA_STOCKS["Australia"])
    else:
        symbols = SP500_SYMBOLS[:500]
    
    raw_data = get_cached_data(symbols, force_refresh)
    results = []
    
    for sym, data in raw_data.items():
        if data.get("price", 0) > 0:
            rsi = get_rsi_for_symbol(sym)
            score = calculate_technical_score(data, rsi)
            
            results.append({
                "symbol": data["symbol"],
                "name": data["name"],
                "price": data["price"],
                "volume": data["volume"],
                "change": data["change"],
                "sector": data["sector"],
                "rsi": rsi,
                "score": score,
                "marketCap": data.get("marketCap", 0),
                "peRatio": data.get("peRatio", 0)
            })
    
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:500]

def scan_by_sector(sector: str, force_refresh: bool = False) -> List[Dict]:
    symbols = SECTORS.get(sector, [])
    
    if not symbols:
        return []
    
    raw_data = get_cached_data(symbols, force_refresh)
    results = []
    
    for sym, data in raw_data.items():
        if data.get("price", 0) > 0:
            rsi = get_rsi_for_symbol(sym)
            score = calculate_technical_score(data, rsi)
            
            results.append({
                "symbol": data["symbol"],
                "name": data["name"],
                "price": data["price"],
                "volume": data["volume"],
                "change": data["change"],
                "sector": data["sector"],
                "rsi": rsi,
                "score": score
            })
    
    results.sort(key=lambda x: x["score"], reverse=True)
    return results

def scan_technical_patterns(pattern: str = "all", force_refresh: bool = False) -> List[Dict]:
    symbols = SP500_SYMBOLS[:200]
    raw_data = get_cached_data(symbols, force_refresh)
    results = []
    
    for sym, data in raw_data.items():
        if data.get("price", 0) > 0:
            rsi = get_rsi_for_symbol(sym)
            score = calculate_technical_score(data, rsi)
            
            stock_info = {
                "symbol": data["symbol"],
                "name": data["name"],
                "price": data["price"],
                "volume": data["volume"],
                "change": data["change"],
                "sector": data["sector"],
                "rsi": rsi,
                "score": score
            }
            
            if pattern == "breakout" and data.get("change", 0) > 3:
                stock_info["pattern"] = "breakout"
                results.append(stock_info)
            elif pattern == "oversold" and rsi < 35:
                stock_info["pattern"] = "oversold"
                results.append(stock_info)
            elif pattern == "overbought" and rsi > 65:
                stock_info["pattern"] = "overbought"
                results.append(stock_info)
            elif pattern == "high_volume" and data.get("volume", 0) > 5_000_000:
                stock_info["pattern"] = "high_volume"
                results.append(stock_info)
            elif pattern == "all":
                if data.get("change", 0) > 3:
                    stock_info["pattern"] = "breakout"
                    results.append(stock_info)
                elif rsi < 35:
                    stock_info["pattern"] = "oversold"
                    results.append(stock_info.copy())
                elif rsi > 65:
                    stock_info["pattern"] = "overbought"
                    results.append(stock_info.copy())
                elif data.get("volume", 0) > 5_000_000:
                    stock_info["pattern"] = "high_volume"
                    results.append(stock_info.copy())
    
    return results

def filter_by_market_cap(stocks: List[Dict], min_cap: int = 0, max_cap: int = float('inf')) -> List[Dict]:
    return [s for s in stocks if min_cap <= s.get("marketCap", 0) <= max_cap]

def filter_by_price(stocks: List[Dict], min_price: float = 0, max_price: float = float('inf')) -> List[Dict]:
    return [s for s in stocks if min_price <= s.get("price", 0) <= max_price]

def filter_by_volume(stocks: List[Dict], min_volume: int = 0) -> List[Dict]:
    return [s for s in stocks if s.get("volume", 0) >= min_volume]

def filter_by_pe_ratio(stocks: List[Dict], min_pe: float = 0, max_pe: float = float('inf')) -> List[Dict]:
    return [s for s in stocks if min_pe <= s.get("peRatio", 0) <= max_pe]

def filter_by_rsi(stocks: List[Dict], oversold: bool = True) -> List[Dict]:
    if oversold:
        return [s for s in stocks if s.get("rsi", 50) < 35]
    else:
        return [s for s in stocks if s.get("rsi", 50) > 65]

def get_stock_lists() -> Dict[str, any]:
    return {
        "US": {"SP500": SP500_SYMBOLS, "NASDAQ100": NASDAQ100_SYMBOLS, "Crypto": CRYPTO_SYMBOLS},
        "India": INDIAN_STOCKS,
        "UK": UK_STOCKS,
        "Europe": EUROPE_STOCKS,
        "Asia": ASIA_STOCKS,
        "Sectors": SECTORS
    }

def main():
    import sys
    
    print("=" * 60)
    print("Enhanced Stock Scanner")
    print("=" * 60)
    
    print("\n[1] Quick Scan (Top 50 by volume - US)")
    print("[2] Full Scan (Top 500 - US)")
    print("[3] Scan by Sector")
    print("[4] Technical Patterns")
    print("[5] Filter Demo")
    print("[6] Get Stock Lists")
    
    choice = input("\nSelect option (1-6): ").strip()
    
    if choice == "1":
        print("\n--- Quick Scan (US Market) ---")
        results = scan_quick("US")
        for i, stock in enumerate(results[:10], 1):
            print(f"{i}. {stock['symbol']}: ${stock['price']:.2f} | Vol: {stock['volume']:,} | "
                  f"Chg: {stock['change']:.2f}% | RSI: {stock['rsi']:.1f} | Score: {stock['score']}")
    
    elif choice == "2":
        print("\n--- Full Scan (US Market) ---")
        results = scan_full("US")
        for i, stock in enumerate(results[:10], 1):
            print(f"{i}. {stock['symbol']}: ${stock['price']:.2f} | Score: {stock['score']} | "
                  f"RSI: {stock['rsi']:.1f}")
    
    elif choice == "3":
        print(f"\nAvailable Sectors: {', '.join(SECTORS.keys())}")
        sector = input("Enter sector name: ").strip()
        print(f"\n--- Scan by Sector: {sector} ---")
        results = scan_by_sector(sector)
        for i, stock in enumerate(results[:10], 1):
            print(f"{i}. {stock['symbol']}: ${stock['price']:.2f} | Score: {stock['score']} | "
                  f"RSI: {stock['rsi']:.1f}")
    
    elif choice == "4":
        print("\n[1] Breakout  [2] Oversold  [3] Overbought  [4] High Volume  [5] All Patterns")
        pattern_choice = input("Select pattern: ").strip()
        
        pattern_map = {"1": "breakout", "2": "oversold", "3": "overbought", "4": "high_volume", "5": "all"}
        pattern = pattern_map.get(pattern_choice, "all")
        
        print(f"\n--- Technical Pattern: {pattern} ---")
        results = scan_technical_patterns(pattern)
        for i, stock in enumerate(results[:10], 1):
            print(f"{i}. {stock['symbol']}: {stock.get('pattern', 'N/A')} | "
                  f"${stock['price']:.2f} | RSI: {stock['rsi']:.1f}")
    
    elif choice == "5":
        print("\n--- Filter Demo ---")
        results = scan_quick("US")
        
        print("\nFilter: Price > $100")
        filtered = filter_by_price(results, min_price=100)
        print(f"Found {len(filtered)} stocks")
        for s in filtered[:5]:
            print(f"  {s['symbol']}: ${s['price']:.2f}")
        
        print("\nFilter: RSI Oversold (<35)")
        filtered = filter_by_rsi(results, oversold=True)
        print(f"Found {len(filtered)} stocks")
        for s in filtered[:5]:
            print(f"  {s['symbol']}: RSI {s['rsi']:.1f}")
        
        print("\nFilter: Volume > 10M")
        filtered = filter_by_volume(results, min_volume=10_000_000)
        print(f"Found {len(filtered)} stocks")
        for s in filtered[:5]:
            print(f"  {s['symbol']}: Vol {s['volume']:,}")
    
    elif choice == "6":
        print("\n--- Stock Lists ---")
        lists = get_stock_lists()
        print(f"\nUS SP500: {len(lists['US']['SP500'])} symbols")
        print(f"US NASDAQ100: {len(lists['US']['NASDAQ100'])} symbols")
        print(f"Crypto: {len(lists['US']['Crypto'])} symbols")
        print(f"India Nifty50: {len(lists['India']['NIFTY50'])} symbols")
        print(f"UK FTSE100: {len(lists['UK']['FTSE100'])} symbols")
        print(f"Europe DAX: {len(lists['Europe']['DAX'])} symbols")
        print(f"Europe Stoxx50: {len(lists['Europe']['STOXX50'])} symbols")
        print(f"Asia Japan: {len(lists['Asia']['Japan'])} symbols")
        print(f"Asia China: {len(lists['Asia']['China'])} symbols")
        print(f"Asia SouthKorea: {len(lists['Asia']['SouthKorea'])} symbols")
        print(f"Asia Australia: {len(lists['Asia']['Australia'])} symbols")
        print(f"Sectors: {len(lists['Sectors'])} sectors")
    
    print("\n" + "=" * 60)
    print("Scan complete!")

if __name__ == "__main__":
    main()
