import time
import random
from fastapi import APIRouter, WebSocket
import asyncio

router = APIRouter()

orderbook_buffer = {}

@router.get("/orderbook")
def get_orderbook(symbol: str):
    # Return a simulated order book snapshot
    bids = [[round(random.uniform(99, 100), 2), random.randint(1, 100)] for _ in range(10)]
    asks = [[round(random.uniform(100, 101), 2), random.randint(1, 100)] for _ in range(10)]
    return {"symbol": symbol, "bids": bids, "asks": asks, "timestamp": int(time.time())}

@router.websocket("/ws/orderbook/{symbol}")
async def ws_orderbook(websocket: WebSocket, symbol: str):
    await websocket.accept()
    while True:
        bids = [[round(random.uniform(99, 100), 2), random.randint(1, 100)] for _ in range(10)]
        asks = [[round(random.uniform(100, 101), 2), random.randint(1, 100)] for _ in range(10)]
        snapshot = {"symbol": symbol, "bids": bids, "asks": asks, "timestamp": int(time.time())}
        await websocket.send_json(snapshot)
        await asyncio.sleep(1)
