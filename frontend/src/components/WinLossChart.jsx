import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function WinLossChart({ token }) {
  const [data, setData] = useState({ win: 0, loss: 0 });

  useEffect(() => {
    async function fetchWinLoss() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/winloss", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result);
    }
    fetchWinLoss();
    const interval = setInterval(fetchWinLoss, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "pie" },
    labels: ["Win", "Loss"],
    legend: { position: "bottom" },
  };

  return (
    <div>
      <h3>Win vs Loss Ratio (Live Session)</h3>
      <Chart
        options={chartOptions}
        series={[data.win, data.loss]}
        type="pie"
        height={200}
      />
    </div>
  );
}
