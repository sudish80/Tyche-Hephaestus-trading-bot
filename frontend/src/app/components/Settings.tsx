import { useState } from "react";
import { Save, RefreshCw, AlertTriangle } from "lucide-react";

export function Settings() {
  const [settings, setSettings] = useState({
    strategy: "scalping",
    riskLevel: "medium",
    maxTradeAmount: "1000",
    stopLoss: "2",
    takeProfit: "5",
    tradingPairs: ["BTC/USDT", "ETH/USDT", "SOL/USDT"],
    enableAutoTrading: true,
    enableNotifications: true,
    trailingStop: false,
  });

  const handleSave = () => {
    // Mock save functionality
    alert("Settings saved successfully!");
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-white">Settings</h1>
          <p className="text-slate-400">Configure your trading bot parameters</p>
        </div>
        <button
          onClick={handleSave}
          className="flex items-center gap-2 rounded-lg bg-blue-500 px-6 py-2 font-medium text-white transition-colors hover:bg-blue-600"
        >
          <Save className="h-4 w-4" />
          Save Changes
        </button>
      </div>

      {/* Trading Strategy */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h3 className="mb-4 font-semibold text-white">Trading Strategy</h3>
        <div className="space-y-4">
          <div>
            <label className="mb-2 block text-sm text-slate-400">Strategy Type</label>
            <select
              value={settings.strategy}
              onChange={(e) => setSettings({ ...settings, strategy: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white outline-none focus:border-blue-500"
            >
              <option value="scalping">Scalping</option>
              <option value="daytrading">Day Trading</option>
              <option value="swing">Swing Trading</option>
              <option value="arbitrage">Arbitrage</option>
            </select>
          </div>

          <div>
            <label className="mb-2 block text-sm text-slate-400">Risk Level</label>
            <div className="grid grid-cols-3 gap-2">
              {["low", "medium", "high"].map((level) => (
                <button
                  key={level}
                  onClick={() => setSettings({ ...settings, riskLevel: level })}
                  className={`rounded-lg border px-4 py-2 text-sm font-medium capitalize transition-colors ${
                    settings.riskLevel === level
                      ? "border-blue-500 bg-blue-500/10 text-blue-400"
                      : "border-slate-700 bg-slate-800 text-slate-400 hover:border-slate-600"
                  }`}
                >
                  {level}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Risk Management */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h3 className="mb-4 font-semibold text-white">Risk Management</h3>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-2 block text-sm text-slate-400">Max Trade Amount ($)</label>
            <input
              type="number"
              value={settings.maxTradeAmount}
              onChange={(e) => setSettings({ ...settings, maxTradeAmount: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm text-slate-400">Stop Loss (%)</label>
            <input
              type="number"
              value={settings.stopLoss}
              onChange={(e) => setSettings({ ...settings, stopLoss: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm text-slate-400">Take Profit (%)</label>
            <input
              type="number"
              value={settings.takeProfit}
              onChange={(e) => setSettings({ ...settings, takeProfit: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="trailingStop"
              checked={settings.trailingStop}
              onChange={(e) => setSettings({ ...settings, trailingStop: e.target.checked })}
              className="h-4 w-4 rounded border-slate-700 bg-slate-800"
            />
            <label htmlFor="trailingStop" className="text-sm text-slate-400">
              Enable Trailing Stop
            </label>
          </div>
        </div>
      </div>

      {/* Trading Pairs */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h3 className="mb-4 font-semibold text-white">Active Trading Pairs</h3>
        <div className="space-y-3">
          {["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "ADA/USDT"].map((pair) => (
            <div key={pair} className="flex items-center gap-3">
              <input
                type="checkbox"
                id={pair}
                checked={settings.tradingPairs.includes(pair)}
                onChange={(e) => {
                  if (e.target.checked) {
                    setSettings({
                      ...settings,
                      tradingPairs: [...settings.tradingPairs, pair],
                    });
                  } else {
                    setSettings({
                      ...settings,
                      tradingPairs: settings.tradingPairs.filter((p) => p !== pair),
                    });
                  }
                }}
                className="h-4 w-4 rounded border-slate-700 bg-slate-800"
              />
              <label htmlFor={pair} className="text-sm text-slate-300">
                {pair}
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* General Settings */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h3 className="mb-4 font-semibold text-white">General</h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-white">Auto Trading</p>
              <p className="text-sm text-slate-400">Enable automatic trade execution</p>
            </div>
            <button
              onClick={() =>
                setSettings({ ...settings, enableAutoTrading: !settings.enableAutoTrading })
              }
              className={`relative h-6 w-11 rounded-full transition-colors ${
                settings.enableAutoTrading ? "bg-blue-500" : "bg-slate-700"
              }`}
            >
              <div
                className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-transform ${
                  settings.enableAutoTrading ? "translate-x-5" : "translate-x-0.5"
                }`}
              />
            </button>
          </div>

          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-white">Notifications</p>
              <p className="text-sm text-slate-400">Receive alerts for trades and errors</p>
            </div>
            <button
              onClick={() =>
                setSettings({ ...settings, enableNotifications: !settings.enableNotifications })
              }
              className={`relative h-6 w-11 rounded-full transition-colors ${
                settings.enableNotifications ? "bg-blue-500" : "bg-slate-700"
              }`}
            >
              <div
                className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-transform ${
                  settings.enableNotifications ? "translate-x-5" : "translate-x-0.5"
                }`}
              />
            </button>
          </div>
        </div>
      </div>

      {/* API Configuration */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h3 className="mb-4 font-semibold text-white">API Configuration</h3>
        <div className="space-y-4">
          <div>
            <label className="mb-2 block text-sm text-slate-400">API Key</label>
            <input
              type="password"
              placeholder="Enter your exchange API key"
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white placeholder-slate-500 outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label className="mb-2 block text-sm text-slate-400">API Secret</label>
            <input
              type="password"
              placeholder="Enter your exchange API secret"
              className="w-full rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-white placeholder-slate-500 outline-none focus:border-blue-500"
            />
          </div>
          <div className="flex items-start gap-3 rounded-lg border border-yellow-500/20 bg-yellow-500/5 p-4">
            <AlertTriangle className="h-5 w-5 text-yellow-400" />
            <div>
              <p className="text-sm font-medium text-yellow-400">Security Notice</p>
              <p className="text-sm text-slate-400">
                Never share your API keys. Make sure to enable IP whitelist and disable withdrawal
                permissions.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Danger Zone */}
      <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-6">
        <h3 className="mb-4 font-semibold text-red-400">Danger Zone</h3>
        <div className="space-y-3">
          <button className="flex w-full items-center justify-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-2 font-medium text-red-400 transition-colors hover:bg-red-500/20">
            <RefreshCw className="h-4 w-4" />
            Reset All Settings
          </button>
          <button className="flex w-full items-center justify-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-2 font-medium text-red-400 transition-colors hover:bg-red-500/20">
            <AlertTriangle className="h-4 w-4" />
            Close All Positions
          </button>
        </div>
      </div>
    </div>
  );
}
