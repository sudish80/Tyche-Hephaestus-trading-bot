import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function ConfidenceGauge({ token }) {
  const [confidence, setConfidence] = useState(0);

  useEffect(() => {
    async function fetchConfidence() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/confidence", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setConfidence(result.confidence || 0);
    }
    fetchConfidence();
    const interval = setInterval(fetchConfidence, 2000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "radialBar" },
    plotOptions: {
      radialBar: {
        hollow: { size: "70%" },
        dataLabels: { name: { show: false }, value: { fontSize: "24px" } }
      }
    },
    labels: ["Confidence"],
  };

  return (
    <div>
      <h3>Confidence Gauge (Live)</h3>
      <Chart
        options={chartOptions}
        series={[confidence]}
        type="radialBar"
        height={200}
      />
    </div>
  );
}
