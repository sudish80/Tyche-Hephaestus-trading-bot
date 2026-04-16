import { createBrowserRouter } from "react-router";
import { Dashboard } from "./components/Dashboard";
import { TradingHistory } from "./components/TradingHistory";
import { Settings } from "./components/Settings";
import { Portfolio } from "./components/Portfolio";
import { Layout } from "./components/Layout";

export const router = createBrowserRouter([
  {
    path: "/",
    Component: Layout,
    children: [
      { index: true, Component: Dashboard },
      { path: "history", Component: TradingHistory },
      { path: "portfolio", Component: Portfolio },
      { path: "settings", Component: Settings },
    ],
  },
]);
