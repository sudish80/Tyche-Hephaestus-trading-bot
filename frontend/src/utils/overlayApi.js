// Overlay and marker API utilities
export async function fetchOverlays(symbol, token) {
  const apiBase = process.env.REACT_APP_API_URL || "http://localhost:8000";
  const res = await fetch(`${apiBase}/chart/overlays/${symbol}`, {
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json"
    }
  });
  if (!res.ok) return { overlays: [] };
  return await res.json();
}

export async function fetchMarkers(symbol, token) {
  const apiBase = process.env.REACT_APP_API_URL || "http://localhost:8000";
  const res = await fetch(`${apiBase}/chart/markers/${symbol}`, {
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json"
    }
  });
  if (!res.ok) return { markers: [] };
  return await res.json();
}
