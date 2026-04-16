import time
import random
from fastapi import APIRouter, WebSocket
from typing import List

router = APIRouter()

# Simulated in-memory tick data (replace with real source in production)
tick_buffer = []

@router.get("/tick-data")
def get_tick_data(symbol: str, limit: int = 100):
    # Return the latest N ticks for a symbol
    return [t for t in tick_buffer if t['symbol'] == symbol][-limit:]

@router.websocket("/ws/tick-data/{symbol}")
async def ws_tick_data(websocket: WebSocket, symbol: str):
    await websocket.accept()
    while True:
        # Simulate a new tick every second
        tick = {
            "symbol": symbol,
            "timestamp": int(time.time()),
            "price": round(random.uniform(100, 200), 2),
            "volume": random.randint(1, 1000)
        }
        tick_buffer.append(tick)
        await websocket.send_json(tick)
        await asyncio.sleep(1)
