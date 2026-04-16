import ConfidenceGauge from "./ConfidenceGauge";
import Overlay from "./Overlay";
import Marker from "./Marker";
import Gauge from "./Gauge";
import UnrealizedPnLChart from "./UnrealizedPnLChart";
import CapitalUsageChart from "./CapitalUsageChart";
import SectorExposureChart from "./SectorExposureChart";
import MarginUsageChart from "./MarginUsageChart";
import CommissionImpactChart from "./CommissionImpactChart";
import CashFlowTimelineChart from "./CashFlowTimelineChart";
import CorrelationChart from "./CorrelationChart";
import React, { useState, useEffect, useMemo } from "react";
import ApiKeyPopup from "./ApiKeyPopup";
import ErrorBoundary from "./ErrorBoundary";
import { fetchOverlays, fetchMarkers } from "../utils/overlayApi";
import Login from "./Login";
import PortfolioOverview from "./PortfolioOverview";
import RecentTrades from "./RecentTrades";
import NewsSignals from "./NewsSignals";
import Analytics from "./Analytics";
import StockChart from "./StockChart";
import TickChart from "./TickChart";
import OrderBookChart from "./OrderBookChart";
import LatencyChart from "./LatencyChart";
import PnLChart from "./PnLChart";
import DrawdownChart from "./DrawdownChart";
import RiskRewardChart from "./RiskRewardChart";
import WinLossChart from "./WinLossChart";
import VolatilityChart from "./VolatilityChart";
import HeatmapChart from "./HeatmapChart";
import Alerts from "./Alerts";
import RiskDashboard from "./RiskDashboard";
import Settings from "./Settings";
import AccountDetails from "./AccountDetails";

const Dashboard = React.memo(() => {
  const [token, setToken] = useState(null);
  const [userEmail, setUserEmail] = useState(null);
  const [apiKey, setApiKey] = useState(localStorage.getItem("userApiKey") || "");
  const [showApiKeyPopup, setShowApiKeyPopup] = useState(!apiKey && localStorage.getItem("hideApiKeyPopup") !== "true");

  const handleLogin = (jwt, email) => {
    setToken(jwt);
    setUserEmail(email);
    fetch(process.env.REACT_APP_NOTIFY_LOGIN_URL || "http://localhost:8000/notify-login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email })
    });
  };

  const handleLogout = () => {
    setToken(null);
    setUserEmail(null);
    fetch(process.env.REACT_APP_LOGOUT_API_URL || "http://localhost:8000/auth/logout", {
      method: "POST",
      credentials: "include"
    });
  };

  const handleApiKeySet = (key) => {
    setApiKey(key);
    setShowApiKeyPopup(false);
  };

  useEffect(() => {
    if (!apiKey && localStorage.getItem("hideApiKeyPopup") !== "true") {
      setShowApiKeyPopup(true);
    }
  }, [apiKey]);

  if (showApiKeyPopup) return <ApiKeyPopup onApiKeySet={handleApiKeySet} />;
  if (!token) return <Login onLogin={handleLogin} />;

  const [activeTab, setActiveTab] = useState("portfolio");

  // Example: symbol and theme could come from props, context, or user selection
  const symbol = "AAPL";
  const theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? "dark" : "light";
  const [overlays, setOverlays] = useState([]);
  const [markers, setMarkers] = useState([]);

  useEffect(() => {
    if (!token) return;
    fetchOverlays(symbol, token).then(res => setOverlays(res.overlays || []));
    fetchMarkers(symbol, token).then(res => setMarkers(res.markers || []));
  }, [symbol, token]);
  return (
    <ErrorBoundary>
      <div style={{ padding: 24 }}>
        <h1>Trading System Dashboard</h1>
        <div className="main-chart-area">
          {useMemo(() => <StockChart symbol={symbol} theme={theme} token={token} />, [symbol, theme, token])}
          {useMemo(() => <Overlay series={[]} overlaySeries={overlays} options={{ chart: { type: "line", height: 200 }, stroke: { curve: "smooth" }, markers: { size: 0 } }} />, [overlays])}
          {useMemo(() => <Marker markers={markers} />, [markers])}
          {useMemo(() => <Gauge value={75} min={0} max={100} label="Custom Gauge" />, [])}
          {useMemo(() => <TickChart symbol={symbol} token={token} />, [symbol, token])}
          {useMemo(() => <OrderBookChart symbol={symbol} />, [symbol])}
          {useMemo(() => <LatencyChart symbol={symbol} />, [symbol])}
          {useMemo(() => <PnLChart token={token} />, [token])}
          {useMemo(() => <DrawdownChart token={token} />, [token])}
          {useMemo(() => <RiskRewardChart token={token} />, [token])}
          {useMemo(() => <WinLossChart token={token} />, [token])}
          {useMemo(() => <VolatilityChart token={token} />, [token])}
          {useMemo(() => <HeatmapChart token={token} />, [token])}
          {useMemo(() => <ConfidenceGauge token={token} />, [token])}
          {useMemo(() => <UnrealizedPnLChart token={token} />, [token])}
          {useMemo(() => <CapitalUsageChart token={token} />, [token])}
          {useMemo(() => <SectorExposureChart token={token} />, [token])}
          {useMemo(() => <MarginUsageChart token={token} />, [token])}
          {useMemo(() => <CommissionImpactChart token={token} />, [token])}
          {useMemo(() => <CashFlowTimelineChart token={token} />, [token])}
          {useMemo(() => <CorrelationChart token={token} />, [token])}
        </div>
        <div className="side-widgets">
          {useMemo(() => <PortfolioOverview token={token} />, [token])}
          {useMemo(() => <RecentTrades token={token} />, [token])}
          {useMemo(() => <Analytics token={token} />, [token])}
          {useMemo(() => <NewsSignals token={token} />, [token])}
        </div>
      </div>
    </ErrorBoundary>
  );
});

export default Dashboard;
