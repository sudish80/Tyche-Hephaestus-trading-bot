import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function RiskRewardChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchRiskReward() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/riskreward", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.risk_reward || []);
    }
    fetchRiskReward();
    const interval = setInterval(fetchRiskReward, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "bar", animations: { enabled: true } },
    xaxis: { categories: data.map(d => d.trade_id), title: { text: "Trade" } },
    yaxis: { title: { text: "Risk/Reward" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Risk-Reward Ratio Per Active Trade</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Risk/Reward",
          data: data.map(d => d.ratio)
        }]}
        type="bar"
        height={200}
      />
    </div>
  );
}
