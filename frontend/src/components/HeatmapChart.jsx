import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function HeatmapChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchHeatmap() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/heatmap", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.heatmap || []);
    }
    fetchHeatmap();
    const interval = setInterval(fetchHeatmap, 10000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "heatmap" },
    dataLabels: { enabled: false },
    xaxis: { categories: data.length ? data[0].data.map(d => d.x) : [] },
    yaxis: { title: { text: "Algorithm" } },
    colors: ["#008FFB"],
  };

  return (
    <div>
      <h3>Algorithm Vote Heatmap</h3>
      <Chart
        options={chartOptions}
        series={data}
        type="heatmap"
        height={250}
      />
    </div>
  );
}
