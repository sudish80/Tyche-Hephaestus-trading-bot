import React, { useEffect, useState } from "react";

const Settings = () => {
  const [settings, setSettings] = useState(null);
  const [form, setForm] = useState({});
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);
  const apiUrl = process.env.REACT_APP_SETTINGS_API_URL || "http://localhost:8000/settings";

  useEffect(() => {
    fetch(apiUrl, {
      credentials: "include",
      headers: {
        "Content-Type": "application/json"
      }
    })
      .then((res) => res.json())
      .then((data) => {
        setSettings(data);
        setForm({
          auto_rebalance: data.auto_rebalance || false,
          notification_email: data.notification_email || "",
          risk_limit: data.risk_limit || 0.1,
          trade_size: data.trade_size || 1000,
          broker: data.current_broker || "paper"
        });
      })
      .catch(err => setError("Failed to load settings"));
  }, []);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm({ 
      ...form, 
      [name]: type === "checkbox" ? checked : value
    });
  };

  const validateForm = () => {
    if (!form.notification_email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.notification_email)) {
      setError("Please enter a valid email address.");
      return false;
    }
    if (form.risk_limit === undefined || isNaN(Number(form.risk_limit)) || Number(form.risk_limit) <= 0) {
      setError("Risk limit must be a positive number.");
      return false;
    }
    if (form.trade_size === undefined || isNaN(Number(form.trade_size)) || Number(form.trade_size) <= 0) {
      setError("Trade size must be a positive number.");
      return false;
    }
    setError("");
    return true;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!validateForm()) return;
    
    setLoading(true);
    setSuccess("");
    
    fetch(apiUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(form),
    })
      .then((res) => res.json())
      .then((data) => {
        setSettings(data);
        if (data.warnings && data.warnings.length > 0) {
          setSuccess(`Settings saved. Warnings: ${data.warnings.join(", ")}`);
        } else {
          setSuccess("Settings saved successfully");
        }
        if (data.note) {
          console.log("Note:", data.note);
        }
        setTimeout(() => setSuccess(""), 5000);
      })
      .catch(err => setError("Failed to save settings"))
      .finally(() => setLoading(false));
  };

  if (!settings) return <div style={{ color: "gray" }}>Loading settings...</div>;
  if (settings.error) return <div style={{ color: "red" }}>Error: {settings.error}</div>;

  const isPaperMode = settings.current_broker === "paper";
  const modeColor = isPaperMode ? "#4CAF50" : "#F44336";
  const modeLabel = isPaperMode ? "📄 PAPER MODE (Simulated)" : "🔴 LIVE MODE (Real Money)";

  return (
    <div style={{ maxWidth: "600px", margin: "20px auto", padding: "20px", border: "1px solid #ddd", borderRadius: "8px" }}>
      <h2>Settings & Broker Selection</h2>
      
      {/* Mode Indicator */}
      <div style={{
        padding: "12px 16px",
        background: isPaperMode ? "#E8F5E9" : "#FFEBEE",
        border: `2px solid ${modeColor}`,
        borderRadius: "6px",
        marginBottom: "20px",
        fontWeight: "bold",
        color: modeColor
      }}>
        {modeLabel}
        <br/>
        <span style={{ fontSize: "0.9em", fontWeight: "normal" }}>
          Current: <code>{settings.current_broker.toUpperCase()}</code>
        </span>
      </div>

      {error && <div style={{ color: "red", marginBottom: "10px", padding: "10px", background: "#FFEBEE", borderRadius: "4px" }}>{error}</div>}
      {success && <div style={{ color: "green", marginBottom: "10px", padding: "10px", background: "#E8F5E9", borderRadius: "4px" }}>{success}</div>}
      
      <form onSubmit={handleSubmit}>
        {/* Broker Selection */}
        <div style={{ marginBottom: "15px", padding: "12px", background: "#F5F5F5", borderRadius: "4px", border: "1px solid #E0E0E0" }}>
          <label style={{ display: "block", fontWeight: "bold", marginBottom: "8px" }}>
            💱 Trading Mode
          </label>
          <select 
            name="broker" 
            value={form.broker} 
            onChange={handleChange}
            style={{
              width: "100%",
              padding: "8px",
              border: "1px solid #ccc",
              borderRadius: "4px",
              fontSize: "14px"
            }}
          >
            <optgroup label="Simulated">
              <option value="paper">📄 Paper Trading (Simulated)</option>
            </optgroup>
            <optgroup label="Real Money">
              <option value="alpaca">🚀 Alpaca (Real Money)</option>
              <option value="binance">₿ Binance (Real Money)</option>
              <option value="ib">📊 Interactive Brokers (Real Money)</option>
            </optgroup>
          </select>
          <small style={{ display: "block", marginTop: "8px", color: "#666" }}>
            {form.broker === "paper" 
              ? "✓ Simulated trading - no real capital at risk"
              : "⚠️ REAL MONEY - Trades will execute with real capital"
            }
          </small>
          {form.broker !== "paper" && (
            <small style={{ display: "block", marginTop: "6px", color: "#d32f2f", fontWeight: "bold" }}>
              Note: Requires API credentials configured in environment. Service restart needed.
            </small>
          )}
        </div>

        {/* Risk Settings */}
        <div style={{ marginBottom: "15px", padding: "12px", background: "#F5F5F5", borderRadius: "4px", border: "1px solid #E0E0E0" }}>
          <label style={{ display: "block", fontWeight: "bold", marginBottom: "8px" }}>
            Auto Rebalance
          </label>
          <select 
            name="auto_rebalance" 
            value={form.auto_rebalance ? "true" : "false"} 
            onChange={(e) => setForm({ ...form, auto_rebalance: e.target.value === "true" })}
            style={{
              width: "100%",
              padding: "8px",
              border: "1px solid #ccc",
              borderRadius: "4px"
            }}
          >
            <option value="true">Enabled</option>
            <option value="false">Disabled</option>
          </select>
        </div>

        <label style={{ display: "block", marginBottom: "15px" }}>
          Notification Email
          <input 
            name="notification_email" 
            type="email"
            value={form.notification_email} 
            onChange={handleChange}
            style={{
              width: "100%",
              padding: "8px",
              marginTop: "4px",
              border: "1px solid #ccc",
              borderRadius: "4px",
              boxSizing: "border-box"
            }}
          />
        </label>

        <label style={{ display: "block", marginBottom: "15px" }}>
          Risk Limit (%)
          <input 
            name="risk_limit" 
            type="number" 
            step="0.01" 
            value={form.risk_limit} 
            onChange={handleChange}
            style={{
              width: "100%",
              padding: "8px",
              marginTop: "4px",
              border: "1px solid #ccc",
              borderRadius: "4px",
              boxSizing: "border-box"
            }}
          />
        </label>

        <label style={{ display: "block", marginBottom: "20px" }}>
          Trade Size ($)
          <input 
            name="trade_size" 
            type="number" 
            step="1"
            value={form.trade_size} 
            onChange={handleChange}
            style={{
              width: "100%",
              padding: "8px",
              marginTop: "4px",
              border: "1px solid #ccc",
              borderRadius: "4px",
              boxSizing: "border-box"
            }}
          />
        </label>

        <button 
          type="submit" 
          disabled={loading}
          style={{
            width: "100%",
            padding: "10px",
            background: "#2196F3",
            color: "white",
            border: "none",
            borderRadius: "4px",
            cursor: loading ? "not-allowed" : "pointer",
            fontWeight: "bold",
            opacity: loading ? 0.6 : 1
          }}
        >
          {loading ? "Saving..." : "Save Settings"}
        </button>
      </form>

      <div style={{ marginTop: "20px", padding: "12px", background: "#E3F2FD", borderRadius: "4px", fontSize: "12px", color: "#1565C0" }}>
        <strong>ℹ️ How to Switch Brokers:</strong>
        <ol style={{ marginTop: "8px", marginBottom: 0 }}>
          <li>Select broker above (Paper / Alpaca / Binance / IB)</li>
          <li>Click "Save Settings"</li>
          <li>For live brokers: Set BROKER=&lt;broker&gt; environment variable</li>
          <li>Restart backend service</li>
          <li>New orders will use the selected broker</li>
        </ol>
      </div>
    </div>
  );
};

export default Settings;
