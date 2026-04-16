import React, { useEffect, useState } from "react";

const Alerts = () => {
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_ALERTS_API_URL || "http://localhost:8000/alerts";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setAlerts)
      .catch(err => setError("Failed to load data"));
  }, []);

  if (!alerts.length) return <div style={{ color: "gray" }}>No alerts or loading...</div>;
  if (alerts.error) return <div style={{ color: "red" }}>Error: {alerts.error}</div>;

  return (
    <div>
      <h3>Alerts</h3>
      <ul>
        {alerts.map((alert) => (
          <li key={alert.id}>
            <strong>{alert.type.toUpperCase()}</strong>: {alert.message}
          </li>
        ))}
      </ul>
    </div>
  );
};

export default Alerts;
