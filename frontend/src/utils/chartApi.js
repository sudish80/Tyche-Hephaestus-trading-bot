// Utility for fetching chart data and news

export async function fetchLiveChartData(symbol, timeframe, token) {
  // REST fallback for chart data
  const apiBase = process.env.REACT_APP_API_URL || "http://localhost:8000";
  const res = await fetch(`${apiBase}/chart/${symbol}?tf=${timeframe}`, {
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json"
    }
  });
  if (!res.ok) return null;
  const data = await res.json();
  // Ensure volume/series/price shape for chart
  return {
    series: data.series || [],
    volume: data.volume || [],
    price: data.price,
    percent: data.percent,
    bid: data.bid,
    ask: data.ask,
    indicator_signals: data.indicator_signals,
    main_signal: data.main_signal
  };
}

export async function fetchNewsForSymbol(symbol, token) {
  const res = await fetch(`/api/news?symbol=${symbol}`, {
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json"
    }
  });
  if (!res.ok) return [];
  return await res.json();
}
