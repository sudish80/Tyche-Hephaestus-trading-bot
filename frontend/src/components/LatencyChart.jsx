import React, { useEffect, useRef, useState } from "react";
import Chart from "react-apexcharts";

export default function LatencyChart({ symbol }) {
  const [data, setData] = useState([]);
  const wsRef = useRef(null);

  useEffect(() => {
    let active = true;
    async function pingLoop() {
      while (active) {
        const start = Date.now();
        try {
          await fetch(`/api/chart/${symbol}?tf=1s`);
          const latency = Date.now() - start;
          setData((prev) => [...prev.slice(-299), { timestamp: Date.now(), latency }]);
        } catch {
          setData((prev) => [...prev.slice(-299), { timestamp: Date.now(), latency: null }]);
        }
        await new Promise(r => setTimeout(r, 1000));
      }
    }
    pingLoop();
    return () => { active = false; };
  }, [symbol]);

  const chartOptions = {
    chart: { type: "line", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { tooltip: { enabled: true }, title: { text: "ms" } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>API Latency (ms) - {symbol}</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Latency",
          data: data.map(d => [d.timestamp, d.latency])
        }]}
        type="line"
        height={200}
      />
    </div>
  );
}
