import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function UnrealizedPnLChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchUnrealized() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/unrealized", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.unrealized_curve || []);
    }
    fetchUnrealized();
    const interval = setInterval(fetchUnrealized, 5000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Unrealized P&L ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Unrealized Profit/Loss (Live)</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Unrealized P&L",
          data: data.map(d => [d.timestamp, d.unrealized])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
