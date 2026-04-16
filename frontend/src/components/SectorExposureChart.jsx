import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function SectorExposureChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchSectorExposure() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/sector", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.sector_exposure || []);
    }
    fetchSectorExposure();
    const interval = setInterval(fetchSectorExposure, 10000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "bar" },
    xaxis: { categories: data.map(d => d.sector), title: { text: "Sector" } },
    yaxis: { title: { text: "Exposure (%)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Exposure by Sector</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Exposure",
          data: data.map(d => d.exposure)
        }]}
        type="bar"
        height={200}
      />
    </div>
  );
}
