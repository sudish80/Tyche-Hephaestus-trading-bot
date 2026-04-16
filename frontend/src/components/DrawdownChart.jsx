import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function DrawdownChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchDrawdown() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/drawdown", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.drawdown_curve || []);
    }
    fetchDrawdown();
    const interval = setInterval(fetchDrawdown, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Drawdown (%)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Drawdown Chart (Live)</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Drawdown",
          data: data.map(d => [d.timestamp, d.drawdown])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
