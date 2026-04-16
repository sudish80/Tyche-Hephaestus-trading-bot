import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function PnLChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchPnL() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/pnl", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.pnl_curve || []);
    }
    fetchPnL();
    const interval = setInterval(fetchPnL, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "line", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "P&L ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Real-Time P&L Curve</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "P&L",
          data: data.map(d => [d.timestamp, d.pnl])
        }]}
        type="line"
        height={200}
      />
    </div>
  );
}
