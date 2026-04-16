import React, { useEffect, useState } from "react";

const apiUrl = process.env.REACT_APP_PORTFOLIO_API_URL || "http://localhost:8000/portfolio";

const PortfolioOverview = ({ token }) => {
  const [portfolio, setPortfolio] = useState(null);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_PORTFOLIO_API_URL || "http://localhost:8000/portfolio";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Authorization": `Bearer ${token}`,
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setPortfolio)
      .catch(err => setError("Failed to load data"));
  }, [token]);

  if (!portfolio) return <div style={{ color: "gray" }}>Loading portfolio...</div>;
  if (portfolio.error) return <div style={{ color: "red" }}>Error: {portfolio.error}</div>;

  return (
    <div>
      <h3>Portfolio Value: ${portfolio.value}</h3>
      <ul>
        {portfolio.positions.map((pos) => (
          <li key={pos.symbol}>
            {pos.symbol}: {pos.quantity} @ ${pos.price}
          </li>
        ))}
      </ul>
    </div>
  );
};

export default PortfolioOverview;
