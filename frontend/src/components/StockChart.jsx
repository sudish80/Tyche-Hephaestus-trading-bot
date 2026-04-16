
import React, { useEffect, useRef, useState } from "react";
import Chart from "react-apexcharts";
import { fetchLiveChartData, fetchNewsForSymbol } from "../utils/chartApi";
import NewsSignals from "./NewsSignals";
import "./StockChart.css";

const INDICATOR_LABELS = {
  sma: "SMA",
  ema: "EMA",
  rsi: "RSI",
  macd: "MACD"
};

const TIMEFRAMES = [
  { label: "1D", value: "1d" },
  { label: "1W", value: "1w" },
  { label: "1M", value: "1m" },
  { label: "3M", value: "3m" },
  { label: "1Y", value: "1y" },
  { label: "ALL", value: "all" },
];

const INDICATORS = [
  { label: "SMA", value: "sma" },
  { label: "EMA", value: "ema" },
  { label: "RSI", value: "rsi" },
  { label: "MACD", value: "macd" },
];

export default function StockChart({ symbol, theme, token }) {
  const [chartType, setChartType] = useState("candlestick");
  const [timeframe, setTimeframe] = useState("1d");
  const [interval, setInterval] = useState(5); // seconds
  const [series, setSeries] = useState([]);
  const [volume, setVolume] = useState([]);
  const [price, setPrice] = useState(null);
  const [percent, setPercent] = useState(null);
  const [indicators, setIndicators] = useState({ sma: false, ema: false, rsi: false, macd: false });
  const [bidAsk, setBidAsk] = useState({ bid: null, ask: null });
  const [alerts, setAlerts] = useState([]);
  const [news, setNews] = useState([]);
  const [status, setStatus] = useState("connecting");
  const [showVolume, setShowVolume] = useState(true);
  const [audioAlert, setAudioAlert] = useState(false);
  const wsRef = useRef(null);
  const cacheRef = useRef([]);
  const reconnectTimeout = useRef(null);
  const [indicatorSignals, setIndicatorSignals] = useState({}); // {sma: 'BUY', ema: 'SELL', ...}
  const [mainSignal, setMainSignal] = useState(null); // 'BUY' | 'SELL' | 'HOLD'

  // Fetch chart data (WebSocket preferred, fallback to polling)
  useEffect(() => {
    let active = true;
    setStatus("connecting");
    let ws;
    function connectWS() {
      // Use backend server URL or fallback to localhost
      const wsUrl = (process.env.REACT_APP_WS_URL || "ws://localhost:8000") + `/ws/price/${symbol}`;
      ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onopen = () => setStatus("live");
      ws.onclose = () => {
        setStatus("reconnecting");
        if (active) reconnectTimeout.current = setTimeout(connectWS, 3000);
      };
      ws.onerror = () => ws.close();
      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          // Accepts {type: 'price', price, volume, signal, ...}
          if (data.type === "price") {
            setPrice(data.price);
            setVolume(v => [...v.slice(-99), [data.timestamp * 1000, data.volume]]);
            setMainSignal(data.signal);
            // Optionally update series for chart demo
            setSeries(s => {
              const last = s.length ? s[s.length - 1] : null;
              const next = [data.timestamp * 1000, data.price];
              if (!last || last[0] !== next[0]) return [...s.slice(-99), next];
              return s;
            });
          }
          if (data.type === "signal") {
            setMainSignal(data.signal);
          }
        } catch (err) { /* ignore */ }
      };
    }
    connectWS();
    return () => {
      active = false;
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
    };
    // eslint-disable-next-line
  }, [symbol, timeframe]);

  // Fallback polling if WebSocket not available
  useEffect(() => {
    if (status === "live") return;
    const poll = setInterval(async () => {
      const data = await fetchLiveChartData(symbol, timeframe, token);
      updateChart(data);
    }, interval * 1000);
    return () => clearInterval(poll);
    // eslint-disable-next-line
  }, [symbol, timeframe, interval, status, token]);

  // Fetch news
  useEffect(() => {
    fetchNewsForSymbol(symbol, token).then(setNews);
  }, [symbol, token]);

  function updateChart(data) {
    if (!data) return;
    setSeries(data.series);
    setVolume(data.volume);
    setPrice(data.price);
    setPercent(data.percent);
    setBidAsk({ bid: data.bid, ask: data.ask });
    if (data.indicator_signals) setIndicatorSignals(data.indicator_signals);
    if (data.main_signal) setMainSignal(data.main_signal);
    cacheRef.current.push(data);
    if (cacheRef.current.length > 1000) cacheRef.current.shift();
  }

  function handleIndicatorToggle(ind) {
    setIndicators((prev) => ({ ...prev, [ind]: !prev[ind] }));
  }

  function handleAlert(priceTarget) {
    setAlerts((prev) => [...prev, { price: priceTarget, triggered: false }]);
  }

  // Price alert logic
  useEffect(() => {
    alerts.forEach((alert, idx) => {
      if (!alert.triggered && price && ((price >= alert.price && percent > 0) || (price <= alert.price && percent < 0))) {
        setAlerts((prev) => prev.map((a, i) => i === idx ? { ...a, triggered: true } : a));
        if (audioAlert) new Audio("/alert.mp3").play();
      }
    });
    // eslint-disable-next-line
  }, [price]);

  // Chart options
  const chartOptions = {
    chart: {
      type: chartType,
      animations: { enabled: true, easing: "easeinout", speed: 500 },
      toolbar: { show: true },
      background: theme === "dark" ? "#181818" : "#fff",
      id: "stock-chart",
    },
    xaxis: { type: "datetime" },
    yaxis: [{
      tooltip: { enabled: true },
      labels: { formatter: (val) => val.toFixed(2) },
    }],
    theme: { mode: theme },
    tooltip: { enabled: true },
    grid: { show: true },
    stroke: { curve: "smooth" },
    markers: { size: 0 },
    legend: { show: true },
  };

  return (
    <div className={`stock-chart-container ${theme}`}> 
      <div className="chart-header">
        <h2>{symbol} <span className={percent > 0 ? "up" : "down"}>{price} ({percent}%)</span></h2>
        <div className={`status-indicator ${status}`}></div>
        <select value={chartType} onChange={e => setChartType(e.target.value)}>
          <option value="candlestick">Candlestick</option>
          <option value="line">Line</option>
        </select>
        <select value={timeframe} onChange={e => setTimeframe(e.target.value)}>
          {TIMEFRAMES.map(tf => <option key={tf.value} value={tf.value}>{tf.label}</option>)}
        </select>
        <label>
          Refresh Interval
          <input type="number" min={1} max={60} value={interval} onChange={e => setInterval(Number(e.target.value))} />s
        </label>
        <button onClick={() => setShowVolume(v => !v)}>{showVolume ? "Hide" : "Show"} Volume</button>
        <button onClick={() => setAudioAlert(a => !a)}>{audioAlert ? "🔊 Audio On" : "🔇 Audio Off"}</button>
        <button onClick={() => window.matchMedia('(prefers-color-scheme: dark)').matches ? setTheme('dark') : setTheme('light')}>Theme</button>
      </div>
      <div className="indicator-toggles">
        {INDICATORS.map(ind => (
          <label key={ind.value}>
            <input type="checkbox" checked={indicators[ind.value]} onChange={() => handleIndicatorToggle(ind.value)} />
            {ind.label}
          </label>
        ))}
      </div>

      {/* Live Buy/Sell Indicator */}
      <div className="live-signal-bar">
        {mainSignal && (
          <span className={`live-signal ${mainSignal.toLowerCase()}`}>{mainSignal}</span>
        )}
        <span style={{ marginLeft: 12, fontWeight: 500 }}>Trading Indicators:</span>
        {Object.entries(indicatorSignals).map(([key, val]) => (
          <span key={key} className={`indicator-signal ${val && val.toLowerCase()}`}>{INDICATOR_LABELS[key] || key}: {val}</span>
        ))}
      </div>

      <Chart
        options={chartOptions}
        series={series}
        type={chartType}
        height={400}
      />
      {showVolume && <Chart options={{ chart: { type: "bar", height: 100, background: "transparent" }, xaxis: { type: "datetime" }, yaxis: { show: false } }} series={[{ name: "Volume", data: volume }]} type="bar" height={100} />}
      <div className="bid-ask">
        <span>Bid: {bidAsk.bid}</span> | <span>Ask: {bidAsk.ask}</span>
      </div>
      <div className="alerts">
        <h4>Price Alerts</h4>
        <ul>
          {alerts.map((a, i) => <li key={i} className={a.triggered ? "triggered" : ""}>Alert at {a.price} {a.triggered && "(Triggered)"}</li>)}
        </ul>
        <input type="number" placeholder="Set alert price" onKeyDown={e => { if (e.key === "Enter") handleAlert(Number(e.target.value)); }} />
      </div>
      <div className="news-section">
        <h4>Related News</h4>
        <NewsSignals news={news} />
      </div>
      <div className={`connection-status ${status}`}>{status}</div>
    </div>
  );
}
