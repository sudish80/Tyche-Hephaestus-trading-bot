// Global types for dashboard components
export interface ChartDataPoint {
  x: number | string;
  y: number;
}

export interface Overlay {
  name: string;
  data: ChartDataPoint[];
  type: string;
}

export interface Marker {
  x: number;
  y: number;
  label: string;
  color: string;
}

export interface GaugeProps {
  value: number;
  min: number;
  max: number;
  label: string;
}

export interface RiskDashboardData {
  exposure: number;
  var: number;
  max_drawdown: number;
  leverage: number;
  margin_level: number;
}

export interface AccountDetailsData {
  alpaca?: any;
  binance?: any;
  ib?: any;
  aggregate?: {
    total_money: number;
    total_profit: number;
    total_loss: number;
    net_difference: number;
    commission_paid: number;
  };
}
