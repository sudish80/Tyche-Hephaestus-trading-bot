import React, { useEffect, useRef, useState } from "react";

export default function OrderBookChart({ symbol }) {
  const [orderbook, setOrderbook] = useState({ bids: [], asks: [] });
  const wsRef = useRef(null);

  useEffect(() => {
    const ws = new WebSocket(`${process.env.REACT_APP_WS_URL || "ws://localhost:8000"}/ws/orderbook/${symbol}`);
    wsRef.current = ws;
    ws.onmessage = (e) => {
      const snapshot = JSON.parse(e.data);
      setOrderbook(snapshot);
    };
    return () => ws.close();
  }, [symbol]);

  return (
    <div>
      <h3>Market Depth (Order Book) - {symbol}</h3>
      <div style={{ display: "flex", gap: 24 }}>
        <div>
          <h4>Bids</h4>
          <table><tbody>
            {orderbook.bids.map(([price, size], i) => (
              <tr key={i}><td>{price}</td><td>{size}</td></tr>
            ))}
          </tbody></table>
        </div>
        <div>
          <h4>Asks</h4>
          <table><tbody>
            {orderbook.asks.map(([price, size], i) => (
              <tr key={i}><td>{price}</td><td>{size}</td></tr>
            ))}
          </tbody></table>
        </div>
      </div>
    </div>
  );
}
