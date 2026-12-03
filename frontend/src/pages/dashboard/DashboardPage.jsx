import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Calendar,
  DollarSign,
  Package,
  ShoppingBag,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { KpiCard } from "../../components/common/KpiCard";
import { ErrorBanner, LoadingSpinner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { analyticsService } from "../../services/analyticsService";
import { extractErrorMessage, formatCurrency, formatDate, formatNumber } from "../../utils/formatters";

export function DashboardPage() {
  const { currency } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [summary, setSummary] = useState(null);
  const [rangeDays, setRangeDays] = useState(30);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const end = new Date();
      const start = new Date();
      start.setDate(end.getDate() - (rangeDays - 1));
      const data = await analyticsService.getDashboardSummary({
        start_date: start.toISOString().slice(0, 10),
        end_date: end.toISOString().slice(0, 10),
      });
      setSummary(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load dashboard summary."));
    } finally {
      setLoading(false);
    }
  }, [rangeDays]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return (
    <div>
      <PageHeader
        title="Executive Dashboard"
        subtitle="Real-time KPIs, revenue growth, top-selling products, and inventory alerts"
        actions={
          <div className="flex items-center gap-2 rounded-lg border border-white/15 bg-slate-900/50 backdrop-blur-xl px-3 py-1.5 text-sm">
            <Calendar className="h-4 w-4 text-slate-400" />
            <select
              value={rangeDays}
              onChange={(e) => setRangeDays(Number(e.target.value))}
              className="bg-transparent text-sm font-medium text-slate-200 focus:outline-none"
            >
              <option value={7}>Last 7 Days</option>
              <option value={30}>Last 30 Days</option>
              <option value={90}>Last 90 Days</option>
              <option value={365}>Last 365 Days</option>
            </select>
          </div>
        }
      />

      <ErrorBanner message={error} onRetry={loadDashboard} />

      {loading || !summary ? (
        <LoadingSpinner label="Loading executive metrics..." />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <KpiCard
              title="Total Revenue"
              value={formatCurrency(summary.total_revenue, currency)}
              trend={summary.revenue_growth_pct}
              subtitle="vs prior period"
              icon={DollarSign}
            />
            <KpiCard
              title="Monthly Sales"
              value={formatCurrency(summary.monthly_sales, currency)}
              subtitle="Current month-to-date"
              icon={TrendingUp}
            />
            <KpiCard
              title="Total Orders"
              value={formatNumber(summary.total_orders)}
              subtitle={`AOV: ${formatCurrency(summary.average_order_value, currency)}`}
              icon={ShoppingBag}
            />
            <KpiCard
              title="Customers"
              value={formatNumber(summary.total_customers)}
              subtitle="Total CRM accounts"
              icon={Users}
            />
            <KpiCard
              title="Active Products"
              value={formatNumber(summary.total_products)}
              subtitle={`${summary.inventory_alerts.length} low-stock alerts`}
              icon={Package}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="glass-card p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-white">Revenue Trend</h2>
                  <p className="text-xs text-slate-400">
                    Period revenue: {formatCurrency(summary.period_revenue, currency)}
                  </p>
                </div>
                <Link to="/analytics" className="text-xs font-medium text-cyan-400 hover:underline">
                  Deep Analytics →
                </Link>
              </div>
              {summary.revenue_trend.length === 0 ? (
                <div className="flex h-64 items-center justify-center text-sm text-slate-400">
                  No sales recorded in the selected date window.
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={summary.revenue_trend}>
                      <defs>
                        <linearGradient id="dashRev" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                      <XAxis dataKey="period" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "rgba(15, 23, 42, 0.9)",
                          borderColor: "rgba(255, 255, 255, 0.15)",
                          borderRadius: "12px",
                          color: "#f8fafc",
                        }}
                        formatter={(v) => formatCurrency(v, currency)}
                      />
                      <Area type="monotone" dataKey="revenue" stroke="#22d3ee" strokeWidth={2.5} fill="url(#dashRev)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="glass-card p-5">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-500" />
                  <h2 className="text-base font-semibold text-white">Inventory Alerts</h2>
                </div>
                <Link to="/inventory" className="text-xs font-medium text-cyan-400 hover:underline">
                  Manage
                </Link>
              </div>
              {summary.inventory_alerts.length === 0 ? (
                <p className="py-10 text-center text-sm text-slate-400">All SKUs are above reorder levels.</p>
              ) : (
                <div className="space-y-2.5">
                  {summary.inventory_alerts.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between rounded-lg border border-amber-400/25 bg-amber-500/10 px-3 py-2 text-sm"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-white">{item.product_name}</p>
                        <p className="text-xs text-slate-400">SKU: {item.sku} (min {item.low_stock_threshold})</p>
                      </div>
                      <span className="ml-2 shrink-0 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                        {item.quantity_on_hand} left
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="glass-card p-5">
              <h2 className="mb-4 text-base font-semibold text-white">Top-Selling Products</h2>
              {summary.top_selling_products.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-400">No product sales in this period.</p>
              ) : (
                <div className="space-y-3">
                  {summary.top_selling_products.map((prod) => (
                    <div key={prod.product_id} className="flex items-center justify-between border-b border-slate-100 pb-2.5 last:border-0 last:pb-0 text-sm">
                      <div>
                        <p className="font-medium text-white">{prod.product_name}</p>
                        <p className="text-xs text-slate-400">{prod.sku} · {prod.units_sold} units sold</p>
                      </div>
                      <div className="text-right">
                        <p className="font-semibold text-white">{formatCurrency(prod.revenue, currency)}</p>
                        <p className="text-xs text-emerald-400">{prod.profit_margin_pct}% margin</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="glass-card p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold text-white">Recent Transactions</h2>
                <Link to="/orders" className="text-xs font-medium text-cyan-400 hover:underline">
                  All Orders →
                </Link>
              </div>
              {summary.recent_transactions.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-400">No orders recorded yet.</p>
              ) : (
                <div className="space-y-3">
                  {summary.recent_transactions.map((ord) => (
                    <div key={ord.id} className="flex items-center justify-between border-b border-slate-100 pb-2.5 last:border-0 last:pb-0 text-sm">
                      <div>
                        <p className="font-medium text-white">{ord.order_number} · {ord.customer_name}</p>
                        <p className="text-xs text-slate-400">{formatDate(ord.ordered_at)}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge value={ord.status} />
                        <span className="font-semibold text-white">{formatCurrency(ord.total_amount, currency)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
