import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function CommissionImpactChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchCommission() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/commission", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.commission_curve || []);
    }
    fetchCommission();
    const interval = setInterval(fetchCommission, 10000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Commission & Fees ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Commission & Fees Impact</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Commission",
          data: data.map(d => [d.timestamp, d.commission])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
