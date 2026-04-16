import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function VolatilityChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchVolatility() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/volatility", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.atr_curve || []);
    }
    fetchVolatility();
    const interval = setInterval(fetchVolatility, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "line", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "ATR" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Volatility (Short-term ATR)</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "ATR",
          data: data.map(d => [d.timestamp, d.atr])
        }]}
        type="line"
        height={200}
      />
    </div>
  );
}
