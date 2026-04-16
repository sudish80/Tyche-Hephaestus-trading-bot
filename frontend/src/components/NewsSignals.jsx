import React, { useEffect, useState } from "react";

const NewsSignals = ({ token }) => {
  const [signals, setSignals] = useState([]);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_NEWS_API_URL || "http://localhost:8000/news-signals";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Authorization": `Bearer ${token}`,
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setSignals)
      .catch(err => setError("Failed to load data"));
  }, [token]);

  if (!signals.length) return <div style={{ color: "gray" }}>No news/signals or loading...</div>;
  if (signals.error) return <div style={{ color: "red" }}>Error: {signals.error}</div>;

  return (
    <div>
      <h3>News & Signals</h3>
      <ul>
        {signals.map((signal) => (
          <li key={signal.id}>
            <strong>{signal.sentiment}</strong> ({signal.score}) - {signal.source}
            <br />
            <small>{signal.raw_text}</small>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default NewsSignals;
