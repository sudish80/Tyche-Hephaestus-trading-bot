import React, { useEffect, useState } from "react";

const Analytics = ({ token }) => {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Authorization": `Bearer ${token}`,
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setData)
      .catch(err => setError("Failed to load data"));
  }, [token]);

  if (!data) return <div style={{ color: "gray" }}>Loading analytics...</div>;
  if (data.error) return <div style={{ color: "red" }}>Error: {data.error}</div>;

  return (
    <div>
      <h3>Performance Analytics</h3>
      <ul>
        <li>P&L: ${data.pnl}</li>
        <li>Drawdown: {(data.drawdown * 100).toFixed(2)}%</li>
        <li>Win Rate: {(data.win_rate * 100).toFixed(1)}%</li>
        <li>Trade Count: {data.trade_count}</li>
        <li>Best Trade: {data.best_trade.symbol} (${data.best_trade.profit})</li>
        <li>Worst Trade: {data.worst_trade.symbol} (${data.worst_trade.loss})</li>
      </ul>
    </div>
  );
};

export default Analytics;
