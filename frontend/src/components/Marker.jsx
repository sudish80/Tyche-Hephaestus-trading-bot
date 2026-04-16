import React from "react";

export default function Marker({ markers }) {
  // markers: [{ x, y, label, color }]
  return (
    <div className="marker-bar">
      {markers && markers.map((m, i) => (
        <span key={i} style={{ color: m.color || '#f00', marginRight: 8 }}>
          ● {m.label} ({m.x}, {m.y})
        </span>
      ))}
    </div>
  );
}
