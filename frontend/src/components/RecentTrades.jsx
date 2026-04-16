import React, { useEffect, useState } from "react";

const RecentTrades = ({ token }) => {
  const [trades, setTrades] = useState([]);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_TRADES_API_URL || "http://localhost:8000/trades";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Authorization": `Bearer ${token}`,
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setTrades)
      .catch(err => setError("Failed to load data"));
  }, [token]);

  if (!trades.length) return <div style={{ color: "gray" }}>No trades found or loading...</div>;
  if (trades.error) return <div style={{ color: "red" }}>Error: {trades.error}</div>;

  return (
    <div>
      <h3>Recent Trades</h3>
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Symbol</th>
            <th>Side</th>
            <th>Qty</th>
            <th>Price</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {trades.map((trade) => (
            <tr key={trade.id}>
              <td>{trade.timestamp}</td>
              <td>{trade.symbol}</td>
              <td>{trade.side}</td>
              <td>{trade.quantity}</td>
              <td>{trade.price}</td>
              <td>{trade.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default RecentTrades;
