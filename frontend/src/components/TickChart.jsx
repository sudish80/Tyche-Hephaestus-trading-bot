import React, { useEffect, useRef, useState } from "react";
import Chart from "react-apexcharts";

export default function TickChart({ symbol, token }) {
  const [data, setData] = useState([]);
  const wsRef = useRef(null);

  useEffect(() => {
    const ws = new WebSocket(`${process.env.REACT_APP_WS_URL || "ws://localhost:8000"}/ws/tick-data/${symbol}`);
    wsRef.current = ws;
    ws.onmessage = (e) => {
      const tick = JSON.parse(e.data);
      setData((prev) => [...prev.slice(-299), tick]);
    };
    return () => ws.close();
  }, [symbol]);

  const chartOptions = {
    chart: { type: "line", animations: { enabled: true } },
    xaxis: { type: "datetime" },
    yaxis: { tooltip: { enabled: true } },
    tooltip: { enabled: true },
  };

  return (
    <div>
      <h3>Ultra High Frequency Tick Chart ({symbol})</h3>
      <Chart
        options={chartOptions}
        series={[{
          name: "Price",
          data: data.map(t => [t.timestamp * 1000, t.price])
        }]}
        type="line"
        height={250}
      />
      <Chart
        options={{ ...chartOptions, chart: { type: "bar" } }}
        series={[{
          name: "Volume",
          data: data.map(t => [t.timestamp * 1000, t.volume])
        }]}
        type="bar"
        height={100}
      />
    </div>
  );
}
