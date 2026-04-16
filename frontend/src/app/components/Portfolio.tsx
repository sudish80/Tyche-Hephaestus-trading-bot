import { TrendingUp, TrendingDown } from "lucide-react";
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from "recharts";

const holdings = [
  { symbol: "BTC", name: "Bitcoin", amount: 0.245, value: 10378.25, change: "+5.2%", color: "#f7931a" },
  { symbol: "ETH", name: "Ethereum", amount: 4.52, value: 10129.60, change: "+3.8%", color: "#627eea" },
  { symbol: "SOL", name: "Solana", amount: 85.3, value: 8398.35, change: "+8.1%", color: "#14f195" },
  { symbol: "USDT", name: "Tether", amount: 5240.80, value: 5240.80, change: "0.0%", color: "#26a17b" },
  { symbol: "BNB", name: "Binance Coin", amount: 12.4, value: 4836.40, change: "-1.2%", color: "#f3ba2f" },
];

const pieData = holdings.map((h) => ({
  name: h.symbol,
  value: h.value,
}));

const COLORS = holdings.map((h) => h.color);

export function Portfolio() {
  const totalValue = holdings.reduce((sum, h) => sum + h.value, 0);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-white">Portfolio</h1>
          <p className="text-slate-400">Manage your crypto holdings</p>
        </div>
        <div className="text-right">
          <p className="text-sm text-slate-400">Total Portfolio Value</p>
          <p className="text-3xl font-semibold text-white">${totalValue.toLocaleString()}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Holdings List */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <h3 className="mb-4 font-semibold text-white">Current Holdings</h3>
          <div className="space-y-3">
            {holdings.map((holding) => (
              <div
                key={holding.symbol}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-800/50 p-4"
              >
                <div className="flex items-center gap-4">
                  <div
                    className="flex h-10 w-10 items-center justify-center rounded-full font-semibold text-white"
                    style={{ backgroundColor: holding.color }}
                  >
                    {holding.symbol.charAt(0)}
                  </div>
                  <div>
                    <p className="font-medium text-white">{holding.name}</p>
                    <p className="text-sm text-slate-400">
                      {holding.amount} {holding.symbol}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="font-medium text-white">${holding.value.toLocaleString()}</p>
                  <div
                    className={`flex items-center gap-1 text-sm ${
                      holding.change.startsWith("+") ? "text-green-400" : holding.change.startsWith("-") ? "text-red-400" : "text-slate-400"
                    }`}
                  >
                    {holding.change.startsWith("+") ? (
                      <TrendingUp className="h-3 w-3" />
                    ) : holding.change.startsWith("-") ? (
                      <TrendingDown className="h-3 w-3" />
                    ) : null}
                    <span>{holding.change}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Allocation Chart */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <h3 className="mb-4 font-semibold text-white">Portfolio Allocation</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={pieData}
                cx="50%"
                cy="50%"
                labelLine={false}
                outerRadius={100}
                fill="#8884d8"
                dataKey="value"
              >
                {pieData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "8px",
                }}
              />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
          <div className="mt-6 space-y-2">
            {holdings.map((holding) => (
              <div key={holding.symbol} className="flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <div
                    className="h-3 w-3 rounded-full"
                    style={{ backgroundColor: holding.color }}
                  ></div>
                  <span className="text-slate-300">{holding.symbol}</span>
                </div>
                <span className="text-slate-400">
                  {((holding.value / totalValue) * 100).toFixed(1)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
