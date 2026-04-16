import { Search, Download, TrendingUp, TrendingDown } from "lucide-react";
import { useState } from "react";

const trades = [
  {
    id: "TX001",
    date: "2026-04-16 14:32:15",
    pair: "BTC/USDT",
    type: "BUY",
    entryPrice: 42180.50,
    exitPrice: 42350.50,
    amount: 0.025,
    profit: 4.25,
    profitPercent: 2.5,
    status: "Closed",
  },
  {
    id: "TX002",
    date: "2026-04-16 13:45:22",
    pair: "ETH/USDT",
    type: "SELL",
    entryPrice: 2240.80,
    exitPrice: 2280.30,
    amount: 0.5,
    profit: 19.75,
    profitPercent: 1.8,
    status: "Closed",
  },
  {
    id: "TX003",
    date: "2026-04-16 12:18:40",
    pair: "BTC/USDT",
    type: "SELL",
    entryPrice: 42350.20,
    exitPrice: 42180.20,
    amount: 0.025,
    profit: -4.25,
    profitPercent: -0.3,
    status: "Closed",
  },
  {
    id: "TX004",
    date: "2026-04-16 11:05:12",
    pair: "SOL/USDT",
    type: "BUY",
    entryPrice: 98.45,
    exitPrice: 101.60,
    amount: 5.0,
    profit: 15.75,
    profitPercent: 3.2,
    status: "Closed",
  },
  {
    id: "TX005",
    date: "2026-04-16 10:22:55",
    pair: "BNB/USDT",
    type: "BUY",
    entryPrice: 385.20,
    exitPrice: 391.80,
    amount: 2.5,
    profit: 16.50,
    profitPercent: 1.7,
    status: "Closed",
  },
  {
    id: "TX006",
    date: "2026-04-16 09:15:33",
    pair: "ETH/USDT",
    type: "BUY",
    entryPrice: 2215.40,
    exitPrice: 2240.80,
    amount: 1.0,
    profit: 25.40,
    profitPercent: 1.1,
    status: "Closed",
  },
  {
    id: "TX007",
    date: "2026-04-15 18:45:11",
    pair: "BTC/USDT",
    type: "SELL",
    entryPrice: 41890.30,
    exitPrice: 42180.50,
    amount: 0.05,
    profit: 14.51,
    profitPercent: 0.7,
    status: "Closed",
  },
  {
    id: "TX008",
    date: "2026-04-15 16:32:28",
    pair: "SOL/USDT",
    type: "SELL",
    entryPrice: 101.20,
    exitPrice: 98.45,
    amount: 10.0,
    profit: -27.50,
    profitPercent: -2.7,
    status: "Closed",
  },
];

export function TradingHistory() {
  const [searchTerm, setSearchTerm] = useState("");

  const filteredTrades = trades.filter(
    (trade) =>
      trade.pair.toLowerCase().includes(searchTerm.toLowerCase()) ||
      trade.id.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-white">Trading History</h1>
          <p className="text-slate-400">View all your completed trades</p>
        </div>
        <button className="flex items-center gap-2 rounded-lg bg-blue-500/10 px-4 py-2 text-blue-400 transition-colors hover:bg-blue-500/20">
          <Download className="h-4 w-4" />
          Export CSV
        </button>
      </div>

      {/* Search and Filter */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
        <div className="flex items-center gap-3">
          <Search className="h-5 w-5 text-slate-400" />
          <input
            type="text"
            placeholder="Search by pair or transaction ID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="flex-1 bg-transparent text-white placeholder-slate-500 outline-none"
          />
        </div>
      </div>

      {/* Stats Summary */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
          <p className="text-sm text-slate-400">Total Trades</p>
          <p className="mt-1 text-2xl font-semibold text-white">{trades.length}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
          <p className="text-sm text-slate-400">Winning Trades</p>
          <p className="mt-1 text-2xl font-semibold text-green-400">
            {trades.filter((t) => t.profit > 0).length}
          </p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
          <p className="text-sm text-slate-400">Total Profit</p>
          <p className="mt-1 text-2xl font-semibold text-green-400">
            ${trades.reduce((sum, t) => sum + t.profit, 0).toFixed(2)}
          </p>
        </div>
      </div>

      {/* Trades Table */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/50">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-slate-800 bg-slate-800/50">
              <tr>
                <th className="px-6 py-4 text-left text-sm font-medium text-slate-400">ID</th>
                <th className="px-6 py-4 text-left text-sm font-medium text-slate-400">Date</th>
                <th className="px-6 py-4 text-left text-sm font-medium text-slate-400">Pair</th>
                <th className="px-6 py-4 text-left text-sm font-medium text-slate-400">Type</th>
                <th className="px-6 py-4 text-right text-sm font-medium text-slate-400">Entry</th>
                <th className="px-6 py-4 text-right text-sm font-medium text-slate-400">Exit</th>
                <th className="px-6 py-4 text-right text-sm font-medium text-slate-400">Amount</th>
                <th className="px-6 py-4 text-right text-sm font-medium text-slate-400">Profit</th>
                <th className="px-6 py-4 text-center text-sm font-medium text-slate-400">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {filteredTrades.map((trade) => (
                <tr key={trade.id} className="transition-colors hover:bg-slate-800/30">
                  <td className="px-6 py-4 text-sm text-slate-300">{trade.id}</td>
                  <td className="px-6 py-4 text-sm text-slate-400">{trade.date}</td>
                  <td className="px-6 py-4 text-sm font-medium text-white">{trade.pair}</td>
                  <td className="px-6 py-4">
                    <span
                      className={`rounded px-2 py-1 text-xs font-medium ${
                        trade.type === "BUY"
                          ? "bg-green-500/10 text-green-400"
                          : "bg-red-500/10 text-red-400"
                      }`}
                    >
                      {trade.type}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-right text-sm text-slate-300">
                    ${trade.entryPrice.toLocaleString()}
                  </td>
                  <td className="px-6 py-4 text-right text-sm text-slate-300">
                    ${trade.exitPrice.toLocaleString()}
                  </td>
                  <td className="px-6 py-4 text-right text-sm text-slate-300">{trade.amount}</td>
                  <td className="px-6 py-4 text-right">
                    <div
                      className={`flex items-center justify-end gap-1 text-sm font-medium ${
                        trade.profit > 0 ? "text-green-400" : "text-red-400"
                      }`}
                    >
                      {trade.profit > 0 ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : (
                        <TrendingDown className="h-3 w-3" />
                      )}
                      <span>
                        ${Math.abs(trade.profit).toFixed(2)} ({trade.profitPercent > 0 ? "+" : ""}
                        {trade.profitPercent}%)
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 text-center">
                    <span className="rounded bg-slate-700/50 px-2 py-1 text-xs text-slate-300">
                      {trade.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
