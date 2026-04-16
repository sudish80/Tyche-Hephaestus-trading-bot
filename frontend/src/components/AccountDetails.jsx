import React, { useEffect, useState } from "react";
import { Bar } from "react-chartjs-2";

const AccountDetails = () => {
  const [account, setAccount] = useState(null);
  const [error, setError] = useState("");
  const apiUrl = process.env.REACT_APP_ACCOUNT_API_URL || "http://localhost:8000/account";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then(setAccount)
      .catch(err => setError("Failed to load data"));
  }, []);

  // Prepare chart data for brokers
  const brokers = ["alpaca", "binance", "ib"];
  const chartData = {
    labels: brokers,
    datasets: [
      {
        label: "Total Money",
        backgroundColor: ["#4caf50", "#2196f3", "#ff9800"],
        data: brokers.map((b) => account[b]?.total_money || 0),
      },
      {
        label: "Total Profit",
        backgroundColor: ["#81c784", "#64b5f6", "#ffb74d"],
        data: brokers.map((b) => account[b]?.total_profit || 0),
      },
      {
        label: "Total Loss",
        backgroundColor: ["#e57373", "#ba68c8", "#ffd54f"],
        data: brokers.map((b) => account[b]?.total_loss || 0),
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    plugins: {
      legend: { position: "top" },
      title: { display: true, text: "Broker Account Analytics" },
    },
  };

  return (
    <div>
      <h3>Brokerage Account Details</h3>
      <Bar data={chartData} options={chartOptions} />
      <h4>Aggregate</h4>
      <ul>
        <li>Total Money: ${account.aggregate?.total_money}</li>
        <li>Total Profit: ${account.aggregate?.total_profit}</li>
        <li>Total Loss: ${account.aggregate?.total_loss}</li>
        <li>Net Difference: ${account.aggregate?.net_difference}</li>
        <li>Commission Paid: ${account.aggregate?.commission_paid}</li>
      </ul>
      <h4>Per Broker</h4>
      <ul>
        {brokers.map((b) => (
          <li key={b}>
            <b>{b.toUpperCase()}</b>: $
            {account[b]?.total_money} (Profit: ${account[b]?.total_profit}, Loss: ${account[b]?.total_loss})
          </li>
        ))}
      </ul>
      {error && <p>{error}</p>}
    </div>
  );
};

export default AccountDetails;
