import React from "react";
import Chart from "react-apexcharts";

export default function Gauge({ value, min = 0, max = 100, label = "Gauge" }) {
  const options = {
    chart: { type: "radialBar" },
    plotOptions: {
      radialBar: {
        hollow: { size: "70%" },
        dataLabels: { name: { show: true }, value: { fontSize: "24px" } }
      }
    },
    labels: [label],
  };
  return (
    <div className="gauge-chart">
      <Chart options={options} series={[value]} type="radialBar" height={200} />
    </div>
  );
}
