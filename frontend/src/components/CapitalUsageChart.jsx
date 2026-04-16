import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function CapitalUsageChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchCapitalUsage() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/capital", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.capital_curve || []);
    }
    fetchCapitalUsage();
    const interval = setInterval(fetchCapitalUsage, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Capital Usage ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Capital Usage (Live Margin Update)</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Capital Usage",
          data: data.map(d => [d.timestamp, d.capital])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
