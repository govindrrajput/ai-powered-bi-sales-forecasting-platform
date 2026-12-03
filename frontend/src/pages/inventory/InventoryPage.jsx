import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ArrowUpDown, Boxes, DollarSign } from "lucide-react";
import { DataTable } from "../../components/common/DataTable";
import { KpiCard } from "../../components/common/KpiCard";
import { Modal } from "../../components/common/Modal";
import { ErrorBanner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { inventoryService } from "../../services/inventoryService";
import { extractErrorMessage, formatCurrency, formatDateTime, formatNumber } from "../../utils/formatters";

export function InventoryPage() {
  const { currency, hasRole } = useAuth();
  const toast = useToast();
  const canAdjust = hasRole("COMPANY_ADMIN", "MANAGER");

  const [tab, setTab] = useState("stock");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [inventory, setInventory] = useState([]);
  const [movements, setMovements] = useState([]);
  const [valuation, setValuation] = useState(null);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [adjustItem, setAdjustItem] = useState(null);
  const [adjustForm, setAdjustForm] = useState({ movement_type: "IN", quantity: 1, reason: "" });

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const val = await inventoryService.getValuation();
      setValuation(val);

      if (tab === "stock") {
        const res = await inventoryService.listInventory({
          page,
          low_stock: lowStockOnly ? "true" : undefined,
        });
        setInventory(res.data || []);
        setPagination(res.meta?.pagination || null);
      } else {
        const res = await inventoryService.listMovements({ page });
        setMovements(res.data || []);
        setPagination(res.meta?.pagination || null);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [tab, page, lowStockOnly]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAdjustSubmit = async (e) => {
    e.preventDefault();
    try {
      await inventoryService.adjustStock({
        product_id: adjustItem.product,
        movement_type: adjustForm.movement_type,
        quantity: Number(adjustForm.quantity),
        reason: adjustForm.reason,
      });
      toast.success("Inventory updated.");
      setAdjustItem(null);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const stockColumns = [
    { key: "product_sku", header: "SKU", render: (r) => <span className="font-mono text-xs font-semibold">{r.product_sku}</span> },
    { key: "product_name", header: "Product", render: (r) => <span className="font-medium text-white">{r.product_name}</span> },
    { key: "category_name", header: "Category" },
    { key: "quantity_on_hand", header: "On Hand", align: "right", render: (r) => <span className="font-semibold">{r.quantity_on_hand}</span> },
    { key: "low_stock_threshold", header: "Threshold", align: "right" },
    {
      key: "stock_cost_value",
      header: "Cost Value",
      align: "right",
      render: (r) => formatCurrency(r.stock_cost_value, currency),
    },
    {
      key: "is_low_stock",
      header: "Health",
      render: (r) =>
        r.is_low_stock ? (
          <span className="inline-flex items-center rounded-full border border-amber-400/30 bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-800">
            Low Stock
          </span>
        ) : (
          <span className="inline-flex items-center rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
            Healthy
          </span>
        ),
    },
  ];

  if (canAdjust) {
    stockColumns.push({
      key: "actions",
      header: "Action",
      align: "right",
      render: (r) => (
        <button
          type="button"
          onClick={() => {
            setAdjustItem(r);
            setAdjustForm({ movement_type: "IN", quantity: 10, reason: "" });
          }}
          className="inline-flex items-center gap-1 rounded-md border border-white/15 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-white/10"
        >
          <ArrowUpDown className="h-3.5 w-3.5" /> Adjust
        </button>
      ),
    });
  }

  const movementColumns = [
    { key: "created_at", header: "Timestamp", render: (r) => formatDateTime(r.created_at) },
    { key: "product_sku", header: "SKU", render: (r) => <span className="font-mono text-xs font-semibold">{r.product_sku}</span> },
    { key: "product_name", header: "Product" },
    { key: "movement_type", header: "Type", render: (r) => <StatusBadge value={r.movement_type} /> },
    {
      key: "quantity_delta",
      header: "Delta",
      align: "right",
      render: (r) => (
        <span className={`font-semibold ${r.quantity_delta >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
          {r.quantity_delta >= 0 ? `+${r.quantity_delta}` : r.quantity_delta}
        </span>
      ),
    },
    { key: "balance_after", header: "Balance", align: "right" },
    { key: "reason", header: "Reason", render: (r) => r.reason || r.reference_type || "—" },
  ];

  return (
    <div>
      <PageHeader title="Inventory & Stock Ledger" subtitle="Monitor stock levels, valuation, alerts, and immutable movement logs" />
      <ErrorBanner message={error} onRetry={loadData} />

      {valuation && (
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard title="Total Units On Hand" value={formatNumber(valuation.total_units)} subtitle={`${valuation.total_skus} SKUs`} icon={Boxes} />
          <KpiCard title="Cost Valuation" value={formatCurrency(valuation.total_cost_value, currency)} icon={DollarSign} />
          <KpiCard title="Retail Valuation" value={formatCurrency(valuation.total_retail_value, currency)} icon={DollarSign} />
          <KpiCard title="Low Stock Alerts" value={formatNumber(valuation.low_stock_count)} subtitle="At or below threshold" icon={AlertTriangle} />
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg border border-white/15 bg-slate-900/50 backdrop-blur-xl p-1">
          <button
            type="button"
            onClick={() => {
              setPage(1);
              setTab("stock");
            }}
            className={`rounded-md px-3.5 py-1.5 text-sm font-medium ${
              tab === "stock" ? "bg-cyan-600 text-white" : "text-slate-300 hover:text-white"
            }`}
          >
            Stock Levels
          </button>
          <button
            type="button"
            onClick={() => {
              setPage(1);
              setTab("movements");
            }}
            className={`rounded-md px-3.5 py-1.5 text-sm font-medium ${
              tab === "movements" ? "bg-cyan-600 text-white" : "text-slate-300 hover:text-white"
            }`}
          >
            Movement History
          </button>
        </div>

        {tab === "stock" && (
          <label className="flex items-center gap-2 text-sm text-slate-200">
            <input
              type="checkbox"
              checked={lowStockOnly}
              onChange={(e) => {
                setPage(1);
                setLowStockOnly(e.target.checked);
              }}
              className="rounded border-white/15"
            />
            Show low-stock only
          </label>
        )}
      </div>

      <DataTable
        columns={tab === "stock" ? stockColumns : movementColumns}
        rows={tab === "stock" ? inventory : movements}
        loading={loading}
        pagination={pagination}
        onPageChange={setPage}
      />

      <Modal open={Boolean(adjustItem)} onClose={() => setAdjustItem(null)} title={`Adjust Stock: ${adjustItem?.product_name || ""}`}>
        <form onSubmit={handleAdjustSubmit} className="space-y-4">
          <p className="text-xs text-slate-400">
            Current quantity on hand: <strong>{adjustItem?.quantity_on_hand}</strong>
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Movement Type</label>
              <select
                value={adjustForm.movement_type}
                onChange={(e) => setAdjustForm({ ...adjustForm, movement_type: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              >
                <option value="IN">Stock In (+)</option>
                <option value="OUT">Stock Out (-)</option>
                <option value="ADJUSTMENT">Adjustment (+/-)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Quantity</label>
              <input
                type="number"
                required
                value={adjustForm.quantity}
                onChange={(e) => setAdjustForm({ ...adjustForm, quantity: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Reason</label>
            <input
              type="text"
              required
              value={adjustForm.reason}
              onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
              placeholder="Cycle count reconciliation, damaged units, etc."
              className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setAdjustItem(null)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">
              Cancel
            </button>
            <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white">
              Apply Movement
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
