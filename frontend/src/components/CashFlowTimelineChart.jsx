import React, { useEffect, useState } from "react";
import Chart from "react-apexcharts";

export default function CashFlowTimelineChart({ token }) {
  const [data, setData] = useState([]);

  useEffect(() => {
    async function fetchCashFlow() {
      const res = await fetch(process.env.REACT_APP_ANALYTICS_API_URL || "http://localhost:8000/analytics/cashflow", {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json"
        }
      });
      const result = await res.json();
      setData(result.cashflow_curve || []);
    }
    fetchCashFlow();
    const interval = setInterval(fetchCashFlow, 10000);
    return () => clearInterval(interval);
  }, [token]);

  const chartOptions = {
    chart: { type: "area", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { title: { text: "Cash Flow ($)" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Cash Flow Timeline</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Cash Flow",
          data: data.map(d => [d.timestamp, d.cashflow])
        }]}
        type="area"
        height={200}
      />
    </div>
  );
}
