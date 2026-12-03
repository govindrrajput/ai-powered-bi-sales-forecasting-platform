import { useCallback, useEffect, useState } from "react";
import { BarChart3, DollarSign, Percent, Repeat, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { KpiCard } from "../../components/common/KpiCard";
import { ErrorBanner, LoadingSpinner, PageHeader } from "../../components/common/StateViews";
import { useAuth } from "../../context/AuthContext";
import { analyticsService } from "../../services/analyticsService";
import { extractErrorMessage, formatCurrency } from "../../utils/formatters";

export function AnalyticsPage() {
  const { currency } = useAuth();
  const todayStr = new Date().toISOString().slice(0, 10);
  const defaultStart = new Date(Date.now() - 89 * 86400000).toISOString().slice(0, 10);

  const [startDate, setStartDate] = useState(defaultStart);
  const [endDate, setEndDate] = useState(todayStr);
  const [granularity, setGranularity] = useState("monthly");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [sales, setSales] = useState(null);
  const [margins, setMargins] = useState(null);
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);
  const [customerPatterns, setCustomerPatterns] = useState(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { start_date: startDate, end_date: endDate, granularity };
      const [salesRes, marginRes, catRes, prodRes, custRes] = await Promise.all([
        analyticsService.getSales(params),
        analyticsService.getRevenueMargins(params),
        analyticsService.getCategories({ start_date: startDate, end_date: endDate }),
        analyticsService.getProducts({ start_date: startDate, end_date: endDate, limit: 10 }),
        analyticsService.getCustomers({ start_date: startDate, end_date: endDate }),
      ]);
      setSales(salesRes);
      setMargins(marginRes);
      setCategories(catRes);
      setProducts(prodRes);
      setCustomerPatterns(custRes);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load BI analytics."));
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate, granularity]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business Intelligence & Analytics"
        subtitle="Revenue margins, category performance, product rankings, and customer buying patterns"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="rounded-lg border border-white/15 bg-white/10 px-3 py-1.5 text-sm"
            />
            <span className="text-xs text-slate-400">to</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="rounded-lg border border-white/15 bg-white/10 px-3 py-1.5 text-sm"
            />
            <select
              value={granularity}
              onChange={(e) => setGranularity(e.target.value)}
              className="rounded-lg border border-white/15 bg-white/10 px-3 py-1.5 text-sm font-medium"
            >
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
            </select>
          </div>
        }
      />

      <ErrorBanner message={error} onRetry={loadAnalytics} />

      {loading || !sales || !margins || !customerPatterns ? (
        <LoadingSpinner label="Computing analytics..." />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              title="Period Revenue"
              value={formatCurrency(sales.summary.total_revenue, currency)}
              trend={sales.summary.revenue_growth_pct}
              subtitle="vs previous period"
              icon={DollarSign}
            />
            <KpiCard
              title="Gross Profit"
              value={formatCurrency(margins.totals.gross_profit, currency)}
              subtitle={`COGS: ${formatCurrency(margins.totals.cogs, currency)}`}
              icon={TrendingUp}
            />
            <KpiCard
              title="Profit Margin"
              value={`${margins.totals.profit_margin_pct}%`}
              subtitle={`${margins.totals.units_sold} units sold`}
              icon={Percent}
            />
            <KpiCard
              title="Repeat Buyer Rate"
              value={`${customerPatterns.repeat_buyer_rate_pct}%`}
              subtitle={`${customerPatterns.repeat_buyers_in_period} / ${customerPatterns.active_buyers_in_period} active buyers`}
              icon={Repeat}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="glass-card p-5">
              <h2 className="mb-4 text-base font-semibold text-white">Revenue vs Gross Profit</h2>
              {margins.series.length === 0 ? (
                <div className="flex h-64 items-center justify-center text-sm text-slate-400">No sales data in range.</div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={margins.series}>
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
                      <Legend />
                      <Bar dataKey="revenue" name="Revenue" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="gross_profit" name="Gross Profit" fill="#34d399" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="glass-card p-5">
              <div className="mb-4 flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-cyan-400" />
                <h2 className="text-base font-semibold text-white">Category Performance</h2>
              </div>
              {categories.length === 0 ? (
                <div className="flex h-64 items-center justify-center text-sm text-slate-400">No category sales in range.</div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={categories} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                      <XAxis type="number" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <YAxis dataKey="category_name" type="category" width={110} tick={{ fontSize: 11, fill: "#cbd5e1" }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "rgba(15, 23, 42, 0.9)",
                          borderColor: "rgba(255, 255, 255, 0.15)",
                          borderRadius: "12px",
                          color: "#f8fafc",
                        }}
                        formatter={(v) => formatCurrency(v, currency)}
                      />
                      <Bar dataKey="revenue" name="Revenue" fill="#818cf8" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="glass-card p-5">
              <h2 className="mb-4 text-base font-semibold text-white">Product Performance</h2>
              {products.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-400">No product transactions found.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-white/10 text-left text-xs">
                    <thead className="text-slate-400">
                      <tr>
                        <th className="py-2 pr-3">Product</th>
                        <th className="py-2 pr-3 text-right">Units</th>
                        <th className="py-2 pr-3 text-right">Revenue</th>
                        <th className="py-2 text-right">Margin</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/10">
                      {products.map((p) => (
                        <tr key={p.product_id}>
                          <td className="py-2 pr-3 font-medium text-white">{p.sku} — {p.product_name}</td>
                          <td className="py-2 pr-3 text-right">{p.units_sold}</td>
                          <td className="py-2 pr-3 text-right font-semibold">{formatCurrency(p.revenue, currency)}</td>
                          <td className="py-2 text-right text-emerald-400">{p.profit_margin_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="glass-card p-5">
              <h2 className="mb-4 text-base font-semibold text-white">Top Customers & Order Distribution</h2>
              <div className="mb-4 grid grid-cols-3 gap-3 rounded-lg bg-white/5 p-3 text-xs">
                <div>
                  <p className="text-slate-400">Avg Orders / Buyer</p>
                  <p className="mt-0.5 text-sm font-semibold text-white">{customerPatterns.avg_orders_per_buyer}</p>
                </div>
                <div>
                  <p className="text-slate-400">Median Order</p>
                  <p className="mt-0.5 text-sm font-semibold text-white">{formatCurrency(customerPatterns.median_order_value, currency)}</p>
                </div>
                <div>
                  <p className="text-slate-400">90th Percentile</p>
                  <p className="mt-0.5 text-sm font-semibold text-white">{formatCurrency(customerPatterns.p90_order_value, currency)}</p>
                </div>
              </div>
              {customerPatterns.top_customers.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-400">No active customer orders in range.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-white/10 text-left text-xs">
                    <thead className="text-slate-400">
                      <tr>
                        <th className="py-2 pr-3">Customer</th>
                        <th className="py-2 pr-3 text-right">Orders</th>
                        <th className="py-2 text-right">Spent</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/10">
                      {customerPatterns.top_customers.map((c) => (
                        <tr key={c.customer_id}>
                          <td className="py-2 pr-3 font-medium text-white">{c.customer_name}</td>
                          <td className="py-2 pr-3 text-right">{c.order_count}</td>
                          <td className="py-2 text-right font-semibold">{formatCurrency(c.total_spent, currency)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
