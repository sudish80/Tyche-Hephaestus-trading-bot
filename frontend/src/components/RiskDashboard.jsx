import React, { useEffect, useState } from "react";

const RiskDashboard = () => {
  const [risk, setRisk] = useState(null);
  const apiUrl = process.env.REACT_APP_RISK_API_URL || "http://localhost:8000/risk";

  useEffect(() => {
    fetch(apiUrl)
      .then((res) => res.json())
      .then(setRisk);
  }, []);

  if (!risk) return <div style={{ color: "gray" }}>Loading risk metrics...</div>;
  if (risk.error) return <div style={{ color: "red" }}>Error: {risk.error}</div>;

  return (
    <div>
      <h3>Risk Dashboard</h3>
      <ul>
        <li>Exposure: {(risk.exposure * 100).toFixed(1)}%</li>
        <li>VaR: ${risk.var}</li>
        <li>Max Drawdown: {(risk.max_drawdown * 100).toFixed(1)}%</li>
        <li>Leverage: {risk.leverage}x</li>
        <li>Margin Level: {(risk.margin_level * 100).toFixed(1)}%</li>
      </ul>
    </div>
  );
};

export default RiskDashboard;
