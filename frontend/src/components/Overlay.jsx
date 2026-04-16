import React from "react";
import Chart from "react-apexcharts";

export default function Overlay({ series, overlaySeries, options }) {
  // overlaySeries: [{ name, data, type }]
  const mergedSeries = [...series, ...(overlaySeries || [])];
  const mergedOptions = {
    ...options,
    stroke: { ...options.stroke, width: [2, ...Array(overlaySeries?.length || 0).fill(2)] },
    markers: { ...options.markers, size: 0 },
  };
  return (
    <div className="overlay-chart">
      <Chart options={mergedOptions} series={mergedSeries} type={options.chart.type} height={options.chart.height || 400} />
    </div>
  );
}
