import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function MarginUsageChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchMarginUsage() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/margin", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.margin_curve || []);
    }
    fetchMarginUsage();
    const interval = setInterval(fetchMarginUsage, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Margin Usage ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Margin Usage Chart</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Margin Usage",
          data: data.map(d => [d.timestamp, d.margin])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
