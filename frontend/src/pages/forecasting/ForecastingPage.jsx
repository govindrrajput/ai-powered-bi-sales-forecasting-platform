import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertCircle, Award, Play, Sparkles, TrendingUp } from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { KpiCard } from "../../components/common/KpiCard";
import { ErrorBanner, LoadingSpinner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { catalogService } from "../../services/catalogService";
import { forecastingService } from "../../services/forecastingService";
import { extractErrorMessage, formatCurrency, formatDateTime } from "../../utils/formatters";

export function ForecastingPage() {
  const { currency } = useAuth();
  const toast = useToast();

  const [horizonDays, setHorizonDays] = useState(30);
  const [granularity, setGranularity] = useState("DAILY");
  const [productId, setProductId] = useState("");
  const [products, setProducts] = useState([]);
  const [runs, setRuns] = useState([]);
  const [activeRun, setActiveRun] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [prodRes, runsRes] = await Promise.all([
        catalogService.listProducts({ page_size: 100 }),
        forecastingService.listRuns({ page_size: 10 }),
      ]);
      setProducts(prodRes.data || []);
      const runList = runsRes.data || [];
      setRuns(runList);
      if (runList.length > 0) {
        const detail = await forecastingService.getRun(runList[0].id);
        setActiveRun(detail);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load forecasting runs."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  const handleTriggerRun = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError("");
    try {
      const detail = await forecastingService.triggerRun({
        horizon_days: Number(horizonDays),
        granularity,
        product_id: productId || null,
      });
      setActiveRun(detail);
      if (detail.status === "COMPLETED") {
        toast.success(`Forecast completed using ${detail.selected_model_name}.`);
      } else if (detail.status === "INSUFFICIENT_DATA") {
        toast.info(detail.fallback_message);
      } else {
        toast.error(detail.fallback_message || "Forecast run failed.");
      }
      const runsRes = await forecastingService.listRuns({ page_size: 10 });
      setRuns(runsRes.data || []);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to run forecasting pipeline."));
    } finally {
      setRunning(false);
    }
  };

  const selectRun = async (id) => {
    try {
      const detail = await forecastingService.getRun(id);
      setActiveRun(detail);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const formatMetricVal = (val) => {
    if (val === null || val === undefined) return "—";
    if (activeRun?.target_metric === "units") return `${Number(val).toFixed(2)} units`;
    return formatCurrency(val, currency);
  };

  const chartData = useMemo(() => {
    if (!activeRun || activeRun.status !== "COMPLETED") return [];
    const backtest = (activeRun.backtest_results || []).map((pt) => ({
      date: pt.date,
      actual: Number(pt.actual_value),
      predicted: Number(pt.predicted_value),
    }));
    const future = (activeRun.forecasts || []).map((fc) => ({
      date: fc.forecast_date,
      forecast: Number(fc.predicted_value),
      lower: fc.lower_bound !== null ? Number(fc.lower_bound) : null,
      upper: fc.upper_bound !== null ? Number(fc.upper_bound) : null,
    }));
    return [...backtest, ...future];
  }, [activeRun]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI/ML Sales Forecasting"
        subtitle="Chronological backtesting across 5 models (Moving Avg, Linear Regression, Random Forest, ARIMA, SARIMA)"
      />

      <ErrorBanner message={error} onRetry={loadInitial} />

      <form
        onSubmit={handleTriggerRun}
        className="flex flex-wrap items-end gap-4 glass-card p-5"
      >
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-200">Forecast Scope</label>
          <select
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="w-64 rounded-lg border border-white/15 px-3 py-2 text-sm"
          >
            <option value="">Organization Total Revenue</option>
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.sku} — {p.name} (Units)
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-200">Horizon</label>
          <select
            value={horizonDays}
            onChange={(e) => setHorizonDays(Number(e.target.value))}
            className="rounded-lg border border-white/15 px-3 py-2 text-sm"
          >
            <option value={30}>Next 30 Days</option>
            <option value={60}>Next 60 Days</option>
            <option value={90}>Next 90 Days</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-200">Granularity</label>
          <select
            value={granularity}
            onChange={(e) => setGranularity(e.target.value)}
            className="rounded-lg border border-white/15 px-3 py-2 text-sm"
          >
            <option value="DAILY">Daily</option>
            <option value="MONTHLY">Monthly</option>
          </select>
        </div>

        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {running ? "Training & Evaluating..." : "Run ML Forecast"}
        </button>
      </form>

      {loading ? (
        <LoadingSpinner label="Loading forecast runs..." />
      ) : !activeRun ? (
        <div className="rounded-xl border border-dashed border-white/15 bg-white/10 p-10 text-center text-sm text-slate-400">
          <Sparkles className="mx-auto mb-3 h-7 w-7 text-cyan-400" />
          No forecast runs yet. Click <strong>Run ML Forecast</strong> above to train and evaluate models on your sales history.
        </div>
      ) : (
        <div className="space-y-6">
          {activeRun.status === "INSUFFICIENT_DATA" && (
            <div className="flex items-start gap-3 rounded-xl border border-amber-400/30 bg-amber-500/15 p-4 text-sm text-amber-200">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
              <div>
                <p className="font-semibold">Insufficient Historical Data</p>
                <p className="mt-0.5">{activeRun.fallback_message}</p>
              </div>
            </div>
          )}

          {activeRun.status === "COMPLETED" && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <KpiCard
                  title="Winning Model"
                  value={activeRun.selected_model_name}
                  subtitle={`${activeRun.data_points_count} historical periods`}
                  icon={Award}
                />
                <KpiCard
                  title="Test RMSE"
                  value={activeRun.rmse !== null ? activeRun.rmse.toFixed(2) : "—"}
                  subtitle={`MAE: ${activeRun.mae !== null ? activeRun.mae.toFixed(2) : "—"}`}
                  icon={Activity}
                />
                <KpiCard
                  title="Test MAPE"
                  value={activeRun.mape !== null ? `${activeRun.mape.toFixed(2)}%` : "—"}
                  subtitle="Holdout test error"
                  icon={TrendingUp}
                />
                <KpiCard
                  title="EDA Trend & Seasonality"
                  value={activeRun.eda_summary?.trend_direction?.toUpperCase() || "—"}
                  subtitle={
                    activeRun.eda_summary?.has_strong_seasonality
                      ? `Seasonal autocorr: ${activeRun.eda_summary.seasonality_autocorr}`
                      : "Weak/no fixed seasonality"
                  }
                  icon={Sparkles}
                />
              </div>

              <div className="glass-card p-5">
                <h2 className="mb-1 text-base font-semibold text-white">
                  Actual vs Predicted Backtest & {activeRun.horizon_days}-Day Forecast
                </h2>
                <p className="mb-4 text-xs text-slate-400">
                  Test-split actual vs predicted values followed by future predictions and 95% confidence bounds
                </p>
                <div className="h-80 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "rgba(15, 23, 42, 0.9)",
                          borderColor: "rgba(255, 255, 255, 0.15)",
                          borderRadius: "12px",
                          color: "#f8fafc",
                        }}
                        formatter={(v) => formatMetricVal(v)}
                      />
                      <Legend />
                      <Area type="monotone" dataKey="upper" name="Upper 95% CI" stroke="rgba(56,189,248,0.25)" fill="rgba(56,189,248,0.14)" />
                      <Area type="monotone" dataKey="lower" name="Lower 95% CI" stroke="rgba(56,189,248,0.2)" fill="rgba(6,10,22,0.45)" />
                      <Line type="monotone" dataKey="actual" name="Actual (Test)" stroke="#f8fafc" strokeWidth={2} dot={{ r: 2.5 }} />
                      <Line type="monotone" dataKey="predicted" name="Backtest Predicted" stroke="#34d399" strokeWidth={2} strokeDasharray="4 4" dot={false} />
                      <Line type="monotone" dataKey="forecast" name="Future Forecast" stroke="#22d3ee" strokeWidth={2.5} dot={false} />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="glass-card p-5">
                  <h2 className="mb-4 text-base font-semibold text-white">Model Validation Leaderboard</h2>
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-white/10 text-left text-xs">
                      <thead className="text-slate-400">
                        <tr>
                          <th className="py-2 pr-3">Model</th>
                          <th className="py-2 pr-3">Status</th>
                          <th className="py-2 pr-3 text-right">Val MAE</th>
                          <th className="py-2 pr-3 text-right">Val RMSE</th>
                          <th className="py-2 text-right">Val MAPE</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/10">
                        {(activeRun.all_model_metrics || []).map((m) => (
                          <tr key={m.algorithm}>
                            <td className="py-2 pr-3 font-medium text-white">{m.display_name}</td>
                            <td className="py-2 pr-3"><StatusBadge value={m.status === "evaluated" ? "ACTIVE" : "INACTIVE"} /></td>
                            <td className="py-2 pr-3 text-right">{m.validation_mae ?? "—"}</td>
                            <td className="py-2 pr-3 text-right font-semibold">{m.validation_rmse ?? "—"}</td>
                            <td className="py-2 text-right">{m.validation_mape !== undefined ? `${m.validation_mape}%` : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="glass-card p-5">
                  <h2 className="mb-4 text-base font-semibold text-white">Recent Forecast Runs</h2>
                  <div className="space-y-2">
                    {runs.map((r) => (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => selectRun(r.id)}
                        className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition-colors ${
                          activeRun.id === r.id ? "border-cyan-400/50 bg-cyan-500/15" : "border-white/15 hover:bg-white/10"
                        }`}
                      >
                        <div>
                          <p className="font-semibold text-white">
                            {r.product_sku ? `${r.product_sku} (${r.horizon_days}d)` : `Org Revenue (${r.horizon_days}d)`}
                          </p>
                          <p className="text-slate-400">{formatDateTime(r.created_at)}</p>
                        </div>
                        <div className="text-right">
                          <StatusBadge value={r.status} />
                          <p className="mt-1 text-slate-400">{r.selected_model_name || r.granularity}</p>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
