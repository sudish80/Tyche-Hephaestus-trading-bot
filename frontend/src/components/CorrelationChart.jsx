import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function CorrelationChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchCorrelation() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/correlation", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.correlation_matrix || []);
    }
    fetchCorrelation();
    const interval = setInterval(fetchCorrelation, 15000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "heatmap" },
    dataLabels: { enabled: false },
    xaxis: { categories: data.length ? data[0].data.map(d => d.x) : [] },
    yaxis: { title: { text: "Asset" } },
    colors: ["#00E396"],
  };

  return (
    <div>
      <h3>Short-Term Correlation Matrix</h3>
      <Chart
        options={chartOptions}
        series={data}
        type="heatmap"
        height={250}
      />
    </div>
  );
}
