import { useState } from "react";
import { Play, Pause, Moon, Sun, Download } from "lucide-react";
import { LineChart, Line, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

// Mock data matching the reference
const algos = [
  { name: 'LSTM', acc: 96 }, { name: 'XGBoost', acc: 94 }, { name: 'Random Forest', acc: 89 },
  { name: 'Transformer (TFT)', acc: 93 }, { name: 'GRU', acc: 91 }, { name: 'CNN-LSTM', acc: 92 },
  { name: 'Bi-LSTM', acc: 94 }, { name: 'SVM (RBF)', acc: 88 }, { name: 'XGB+LSTM', acc: 96 },
  { name: 'ARIMA-LSTM', acc: 93 }, { name: 'CNN 1D', acc: 91 }, { name: 'LightGBM', acc: 90 },
  { name: 'Ensemble Stack', acc: 97 }, { name: 'Prophet+ML', acc: 87 }, { name: 'ANN/MLP', acc: 85 },
  { name: 'Attn-LSTM', acc: 94 }, { name: 'RF+TechInd', acc: 90 }, { name: 'SVR', acc: 86 },
  { name: 'Deep LSTM', acc: 96 }, { name: 'GAN Hybrid', acc: 88 }
];

const signals = [
  { sym: 'NVDA', detail: 'Tech · NASDAQ', action: 'buy', conf: 94, algo: 'Ensemble' },
  { sym: 'TSLA', detail: 'EV · Consumer', action: 'sell', conf: 81, algo: 'LSTM' },
  { sym: 'AAPL', detail: 'Tech · NASDAQ', action: 'hold', conf: 76, algo: 'XGBoost' },
  { sym: 'MSFT', detail: 'Cloud · Tech', action: 'buy', conf: 89, algo: 'TFT' },
  { sym: 'AMD', detail: 'Semis · Tech', action: 'buy', conf: 91, algo: 'CNN-LSTM' },
  { sym: 'META', detail: 'Social · Tech', action: 'sell', conf: 83, algo: 'BiLSTM' },
];

const trades = [
  { t: '14:32', sym: 'NVDA', side: 'b', qty: 10, price: '892.40', pnl: '+$124' },
  { t: '14:18', sym: 'TSLA', side: 's', qty: 5, price: '176.20', pnl: '+$43' },
  { t: '13:55', sym: 'AMD', side: 'b', qty: 20, price: '168.90', pnl: '+$87' },
  { t: '13:41', sym: 'META', side: 's', qty: 8, price: '492.10', pnl: '-$31' },
  { t: '13:22', sym: 'AAPL', side: 'b', qty: 15, price: '211.40', pnl: '+$62' },
  { t: '12:58', sym: 'GOOGL', side: 'b', qty: 5, price: '178.20', pnl: '+$38' },
  { t: '12:34', sym: 'AMZN', side: 's', qty: 3, price: '192.80', pnl: '-$14' },
  { t: '12:11', sym: 'MSFT', side: 'b', qty: 12, price: '418.60', pnl: '+$91' },
];

const tickers = [
  { sym: 'NVDA', price: '$892.40', chg: '+2.34%', up: true },
  { sym: 'AAPL', price: '$211.40', chg: '+0.87%', up: true },
  { sym: 'TSLA', price: '$176.20', chg: '-1.23%', up: false },
  { sym: 'MSFT', price: '$418.60', chg: '+1.12%', up: true },
  { sym: 'AMD', price: '$168.90', chg: '+3.41%', up: true },
  { sym: 'META', price: '$492.10', chg: '-0.67%', up: false },
  { sym: 'GOOGL', price: '$178.20', chg: '+0.54%', up: true },
  { sym: 'AMZN', price: '$192.80', chg: '+0.23%', up: true },
];

const modelVoteData = [
  { name: 'Buy signals', pct: 62, color: '#10b981' },
  { name: 'Hold signals', pct: 22, color: '#BA7517' },
  { name: 'Sell signals', pct: 16, color: '#ef4444' },
];

const riskData = [
  { k: 'Max drawdown', v: '4.2%', bar: 42, color: '#10b981' },
  { k: 'Sharpe ratio', v: '2.41', bar: 80, color: '#378ADD' },
  { k: 'Position limit', v: '5% each', bar: 50, color: '#7F77DD' },
  { k: 'Stop loss', v: '1.5%', bar: 30, color: '#BA7517' },
  { k: 'Daily loss limit', v: '$2,000', bar: 60, color: '#ef4444' },
];

const topPicks: Record<string, any[]> = {
  tech: [
    { sym: 'NVDA', name: 'NVIDIA Corp', score: 96, signal: 'Strong buy', reason: 'Breakout + LSTM trend confirmation, AI demand cycle' },
    { sym: 'AMD', name: 'Advanced Micro Devices', score: 91, signal: 'Buy', reason: 'Momentum + Transformer pattern, sector rotation' },
    { sym: 'MSFT', name: 'Microsoft Corp', score: 88, signal: 'Buy', reason: 'Ensemble consensus, cloud growth trajectory' },
  ],
  energy: [
    { sym: 'ENPH', name: 'Enphase Energy', score: 89, signal: 'Buy', reason: 'EMA crossover + RSI reset, solar tailwinds' },
    { sym: 'NEE', name: 'NextEra Energy', score: 85, signal: 'Buy', reason: 'Defensive positioning + dividend yield' },
  ],
  pharma: [
    { sym: 'LLY', name: 'Eli Lilly', score: 93, signal: 'Strong buy', reason: 'GLP-1 pipeline, LSTM trend + volume surge' },
    { sym: 'MRNA', name: 'Moderna', score: 79, signal: 'Buy', reason: 'BiLSTM directional signal, pipeline catalyst' },
  ],
  finance: [
    { sym: 'JPM', name: 'JPMorgan Chase', score: 87, signal: 'Buy', reason: 'Rate environment + earnings momentum' },
    { sym: 'GS', name: 'Goldman Sachs', score: 84, signal: 'Buy', reason: 'XGBoost feature signal, deal pipeline' },
  ],
  consumer: [
    { sym: 'AMZN', name: 'Amazon', score: 90, signal: 'Buy', reason: 'AWS + ad revenue, CNN chart pattern breakout' },
    { sym: 'SBUX', name: 'Starbucks', score: 76, signal: 'Hold', reason: 'Recovery thesis, ensemble mixed signal' },
  ],
  crypto: [
    { sym: 'IBIT', name: 'iShares Bitcoin ETF', score: 88, signal: 'Buy', reason: 'BTC momentum + Fear&Greed, GRU trend' },
    { sym: 'FBTC', name: 'Fidelity Bitcoin ETF', score: 85, signal: 'Buy', reason: 'Institutional flow + CNN pattern confirm' },
  ],
};

// Generate equity curve data
const generateEquityData = () => {
  const pts = [];
  let v = 100000;
  for (let i = 0; i < 60; i++) {
    v += v * (Math.random() * 0.008 - 0.002);
    pts.push({ index: i, value: Math.round(v) });
  }
  pts[59].value = 104872;
  return pts;
};

export function Dashboard() {
  const [isTrading, setIsTrading] = useState(true);
  const [activeTab, setActiveTab] = useState<'all' | 'buy' | 'sell'>('all');
  const [showScanResults, setShowScanResults] = useState(false);
  const [domain, setDomain] = useState('tech');
  const [portfolioVal, setPortfolioVal] = useState(104872);
  const [equityData] = useState(generateEquityData());
  const [isDark, setIsDark] = useState(false);

  const filteredSignals = signals.filter(s => activeTab === 'all' || s.action === activeTab);
  const currentPicks = topPicks[domain] || topPicks.tech;

  // Export CSV function
  const exportToCSV = () => {
    // Generate comprehensive trade data
    const csvData = [
      ['Time', 'Symbol', 'Side', 'Quantity', 'Price', 'P&L', 'Algorithm', 'Confidence'],
      ...trades.map((t, i) => [
        t.t,
        t.sym,
        t.side === 'b' ? 'BUY' : 'SELL',
        t.qty,
        t.price,
        t.pnl,
        signals[i % signals.length].algo,
        signals[i % signals.length].conf + '%'
      ])
    ];

    const csvContent = csvData.map(row => row.join(',')).join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    
    link.setAttribute('href', url);
    link.setAttribute('download', `trading_bot_data_${new Date().toISOString().split('T')[0]}.csv`);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className={`min-h-screen p-4 ${isDark ? 'bg-slate-950' : 'bg-white'}`}>
      <div className="mx-auto max-w-[960px]">
        {/* Top Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#10b981] text-sm font-medium text-white">
              AT
            </div>
            <div>
              <div className={`font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>AutoTrader AI</div>
              <div className={`text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Powered by OpenClaw · 20-Model Ensemble</div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => setIsDark(!isDark)}
              className={`flex items-center gap-2 rounded border px-2 py-1 text-[11px] ${
                isDark
                  ? 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
              }`}
            >
              {isDark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              {isDark ? 'Light' : 'Dark'}
            </button>
            <div className={`flex items-center gap-2 rounded border px-2 py-1 text-[11px] ${
              isDark ? 'border-slate-700 bg-slate-800 text-slate-300' : 'border-slate-200 bg-slate-50 text-slate-600'
            }`}>
              <div className={`h-1.5 w-1.5 rounded-full ${isTrading ? 'animate-pulse bg-[#10b981]' : 'bg-[#BA7517]'}`}></div>
              Email alerts: on
            </div>
            <div className={`flex items-center gap-2 text-[12px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
              <div className={`h-2 w-2 rounded-full ${isTrading ? 'animate-pulse bg-[#10b981]' : 'bg-[#BA7517]'}`}></div>
              <span>Live · Paper mode</span>
            </div>
            <button
              onClick={() => setIsTrading(!isTrading)}
              className="flex items-center gap-2 rounded-md bg-[#10b981] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#059669]"
            >
              {isTrading ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {isTrading ? 'Pause trading' : 'Resume trading'}
            </button>
          </div>
        </div>

        {/* Ticker Strip */}
        <div className={`mb-5 flex gap-4 overflow-x-auto border-b pb-2 ${isDark ? 'border-slate-800' : 'border-slate-200'}`}>
          {tickers.map((t) => (
            <div key={t.sym} className="flex items-center gap-2 whitespace-nowrap">
              <span className={`text-[12px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{t.sym}</span>
              <span className={`text-[12px] ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>{t.price}</span>
              <span className={`text-[11px] ${t.up ? 'text-[#10b981]' : 'text-[#ef4444]'}`}>{t.chg}</span>
            </div>
          ))}
        </div>

        {/* Metrics Grid */}
        <div className="mb-5 grid grid-cols-4 gap-3">
          {[
            { label: 'Portfolio value', val: `$${portfolioVal.toLocaleString()}`, delta: '+$4,872 since start' },
            { label: 'Today\'s P&L', val: '+$1,243', delta: '+1.20% return', green: true },
            { label: 'Win rate', val: '68.4%', delta: 'Last 250 trades' },
            { label: 'Trades today', val: '47', delta: '12 open positions' },
          ].map((m, i) => (
            <div key={i} className={`rounded-lg px-4 py-3.5 ${isDark ? 'bg-slate-900' : 'bg-slate-50'}`}>
              <div className={`mb-1 text-[11px] uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{m.label}</div>
              <div className={`text-[22px] font-medium ${m.green ? 'text-[#10b981]' : isDark ? 'text-white' : 'text-slate-900'}`}>{m.val}</div>
              <div className={`mt-0.5 text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{m.delta}</div>
            </div>
          ))}
        </div>

        {/* Controls */}
        <div className="mb-5 flex flex-wrap gap-2">
          <input
            type="text"
            placeholder="Ticker or domain (e.g. AAPL, Tech, EV)"
            className={`flex-1 min-w-[200px] rounded-md border px-3 py-1.5 text-[12px] outline-none ${
              isDark
                ? 'border-slate-700 bg-slate-900 text-white placeholder-slate-500 focus:border-slate-600'
                : 'border-slate-300 bg-slate-50 text-slate-900 placeholder-slate-400 focus:border-slate-400'
            }`}
          />
          <select
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            className={`rounded-md border px-3 py-1.5 text-[12px] outline-none ${
              isDark ? 'border-slate-700 bg-slate-900 text-white' : 'border-slate-300 bg-slate-50 text-slate-900'
            }`}
          >
            <option value="">All domains</option>
            <option value="tech">Technology</option>
            <option value="energy">Clean Energy</option>
            <option value="pharma">Pharma / Biotech</option>
            <option value="finance">Finance</option>
            <option value="consumer">Consumer</option>
            <option value="crypto">Crypto ETFs</option>
          </select>
          <select className={`rounded-md border px-3 py-1.5 text-[12px] ${
            isDark ? 'border-slate-700 bg-slate-900 text-white' : 'border-slate-300 bg-slate-50 text-slate-900'
          }`}>
            <option value="moderate">Moderate risk</option>
            <option value="low">Low risk</option>
            <option value="high">High risk</option>
          </select>
          <button
            onClick={() => setShowScanResults(true)}
            className="rounded-md bg-[#10b981] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#059669]"
          >
            Scan best picks ↗
          </button>
          <button className={`rounded-md border px-3 py-1.5 text-[12px] ${
            isDark ? 'border-slate-700 bg-transparent text-white' : 'border-slate-300 bg-transparent text-slate-900'
          }`}>
            Help ↗
          </button>
        </div>

        {/* Scan Results */}
        {showScanResults && (
          <div className={`mb-5 rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className="mb-3 flex items-center justify-between">
              <span className={`text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                Top picks — AI ensemble recommendation
              </span>
              <button
                onClick={() => setShowScanResults(false)}
                className={`text-[11px] ${isDark ? 'text-slate-400 hover:text-slate-300' : 'text-slate-500 hover:text-slate-700'}`}
              >
                ✕
              </button>
            </div>
            <div className="space-y-2">
              {currentPicks.map((p) => (
                <div key={p.sym} className={`rounded-lg p-3 ${isDark ? 'bg-slate-800' : 'bg-slate-50'}`}>
                  <div className="mb-1 flex items-center justify-between">
                    <div>
                      <span className={`text-[13px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{p.sym}</span>
                      <span className={`ml-2 text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{p.name}</span>
                    </div>
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                        p.signal.includes('Strong') || p.signal === 'Buy'
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-amber-100 text-amber-700'
                      }`}
                    >
                      {p.signal}
                    </span>
                  </div>
                  <div className={`text-[11px] ${isDark ? 'text-slate-300' : 'text-slate-600'}`}>{p.reason}</div>
                  <div className="mt-2 flex gap-2">
                    <span className="rounded bg-emerald-100 px-2 py-0.5 text-[10px] text-emerald-700">
                      AI score: {p.score}%
                    </span>
                    <span className={`rounded border px-2 py-0.5 text-[10px] ${
                      isDark ? 'border-slate-700 bg-slate-900 text-slate-400' : 'border-slate-200 bg-white text-slate-600'
                    }`}>
                      Ensemble vote
                    </span>
                    <span className={`rounded border px-2 py-0.5 text-[10px] ${
                      isDark ? 'border-slate-700 bg-slate-900 text-slate-400' : 'border-slate-200 bg-white text-slate-600'
                    }`}>
                      LSTM confirmed
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Main Grid */}
        <div className="mb-5 grid grid-cols-[1.6fr_1fr] gap-3">
          {/* Live Signals */}
          <div className={`rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className="mb-3 flex items-center justify-between">
              <span className={`text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Live signals</span>
              <div className="flex gap-1">
                {(['all', 'buy', 'sell'] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setActiveTab(tab)}
                    className={`rounded px-2.5 py-1 text-[11px] ${
                      activeTab === tab
                        ? 'border border-blue-200 bg-blue-50 text-blue-600'
                        : isDark
                        ? 'border border-slate-700 text-slate-400'
                        : 'border border-slate-200 text-slate-500'
                    }`}
                  >
                    {tab.charAt(0).toUpperCase() + tab.slice(1)}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-2">
              {filteredSignals.map((s) => (
                <div key={s.sym} className={`flex items-center justify-between rounded-lg p-3 ${isDark ? 'bg-slate-800' : 'bg-slate-50'}`}>
                  <div>
                    <div className={`text-[13px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{s.sym}</div>
                    <div className={`text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{s.detail} · {s.algo}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                        s.action === 'buy'
                          ? 'bg-emerald-100 text-emerald-700'
                          : s.action === 'sell'
                          ? 'bg-red-100 text-red-700'
                          : 'bg-amber-100 text-amber-700'
                      }`}
                    >
                      {s.action.toUpperCase()}
                    </span>
                    <span className={`text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{s.conf}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Model Consensus */}
          <div className={`rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className={`mb-3 text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Model consensus</div>
            <div className="space-y-2">
              {modelVoteData.map((m) => (
                <div key={m.name} className="flex items-center gap-2">
                  <span className={`min-w-[80px] text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{m.name}</span>
                  <div className={`h-1.5 flex-1 overflow-hidden rounded-full ${isDark ? 'bg-slate-800' : 'bg-slate-200'}`}>
                    <div className="h-1.5 rounded-full" style={{ width: `${m.pct}%`, backgroundColor: m.color }}></div>
                  </div>
                  <span className={`min-w-[30px] text-right text-[11px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{m.pct}%</span>
                </div>
              ))}
            </div>
            <div className={`mt-4 border-t pt-4 ${isDark ? 'border-slate-800' : 'border-slate-200'}`}>
              <div className={`mb-2 text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Email alert settings</div>
              <div className="space-y-2">
                <label className={`flex items-center gap-2 text-[11px] ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                  <input type="checkbox" defaultChecked className="h-3 w-3" />
                  P&L alert on close
                </label>
                <label className={`flex items-center gap-2 text-[11px] ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                  <input type="checkbox" defaultChecked className="h-3 w-3" />
                  New high-conf signal
                </label>
                <label className={`flex items-center gap-2 text-[11px] ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                  <input type="checkbox" className="h-3 w-3" />
                  Hourly equity report
                </label>
                <input
                  type="email"
                  placeholder="your@email.com"
                  className={`mt-2 w-full rounded border px-2 py-1.5 text-[12px] outline-none ${
                    isDark
                      ? 'border-slate-700 bg-slate-800 text-white placeholder-slate-500'
                      : 'border-slate-300 bg-slate-50 text-slate-900 placeholder-slate-400'
                  }`}
                />
                <button className="w-fit rounded bg-[#10b981] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#059669]">
                  Save alerts
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Three Column Grid */}
        <div className="mb-5 grid grid-cols-3 gap-3">
          {/* Algorithm Ensemble */}
          <div className={`rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className={`mb-3 text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
              Algorithm ensemble (20 models)
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {algos.map((a) => (
                <div key={a.name} className={`flex items-center justify-between rounded px-2 py-1.5 ${isDark ? 'bg-slate-800' : 'bg-slate-50'}`}>
                  <span className={`text-[11px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{a.name}</span>
                  <div className="flex items-center gap-1">
                    <div className={`h-0.5 w-10 overflow-hidden rounded-full ${isDark ? 'bg-slate-700' : 'bg-slate-200'}`}>
                      <div className="h-0.5 rounded-full bg-[#10b981]" style={{ width: `${a.acc - 70}%` }}></div>
                    </div>
                    <span className="text-[11px] font-medium text-[#10b981]">{a.acc}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Risk Management */}
          <div className={`rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className={`mb-3 text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Risk management</div>
            <div className="space-y-3">
              {riskData.map((r) => (
                <div key={r.k} className={`flex items-center justify-between border-b pb-2.5 text-[12px] last:border-b-0 ${isDark ? 'border-slate-800' : 'border-slate-200'}`}>
                  <span className={isDark ? 'text-slate-400' : 'text-slate-500'}>{r.k}</span>
                  <div className="flex items-center gap-2">
                    <div className={`h-1 w-[60px] overflow-hidden rounded-full ${isDark ? 'bg-slate-800' : 'bg-slate-200'}`}>
                      <div className="h-1 rounded-full" style={{ width: `${r.bar}%`, backgroundColor: r.color }}></div>
                    </div>
                    <span className={`font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{r.v}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Trade Log */}
          <div className={`rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
            <div className={`mb-3 text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Trade log</div>
            <div className="max-h-[180px] space-y-1 overflow-y-auto">
              {trades.map((t, i) => (
                <div key={i} className={`flex items-center justify-between rounded px-2 py-1.5 text-[11px] ${isDark ? 'bg-slate-800' : 'bg-slate-50'}`}>
                  <span className={isDark ? 'min-w-[50px] text-slate-400' : 'min-w-[50px] text-slate-500'}>{t.t}</span>
                  <span className={`min-w-[42px] font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{t.sym}</span>
                  <span className={`min-w-[30px] ${t.side === 'b' ? 'text-[#10b981]' : 'text-[#ef4444]'}`}>
                    {t.side === 'b' ? 'BUY' : 'SELL'}
                  </span>
                  <span className={`min-w-[55px] text-right ${t.pnl.startsWith('+') ? 'text-[#10b981]' : 'text-[#ef4444]'}`}>
                    {t.pnl}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Equity Curve */}
        <div className={`mb-5 rounded-lg border p-5 ${isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'}`}>
          <div className="mb-3 flex items-center justify-between">
            <span className={`text-[13px] font-medium uppercase tracking-wide ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Equity curve</span>
            <div className="flex items-center gap-3">
              <span className={`text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>+4.87% total return</span>
              <button
                onClick={exportToCSV}
                className={`flex items-center gap-1.5 rounded border px-2 py-1 text-[11px] ${
                  isDark
                    ? 'border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700'
                    : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                <Download className="h-3 w-3" />
                Export CSV
              </button>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={equityData}>
              <defs>
                <linearGradient id="colorValue" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke={isDark ? '#1e293b' : '#e2e8f0'} />
              <XAxis dataKey="index" hide />
              <YAxis
                stroke={isDark ? '#64748b' : '#94a3b8'}
                tick={{ fontSize: 10 }}
                tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: isDark ? '#1e293b' : '#fff',
                  border: isDark ? '1px solid #334155' : '1px solid #e2e8f0',
                  borderRadius: '6px',
                  fontSize: '11px',
                  color: isDark ? '#fff' : '#000',
                }}
                formatter={(value: number) => [`$${value.toLocaleString()}`, 'Portfolio']}
              />
              <Area
                type="monotone"
                dataKey="value"
                stroke="#10b981"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#colorValue)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Footer */}
        <div className={`flex items-center justify-between border-t pt-3 text-[11px] ${isDark ? 'border-slate-800 text-slate-400' : 'border-slate-200 text-slate-500'}`}>
          <span>OpenClaw architecture · Alpaca / Binance ready · Paper mode active</span>
          <span>⚠ Not financial advice. Trade at your own risk.</span>
        </div>
      </div>
    </div>
  );
}