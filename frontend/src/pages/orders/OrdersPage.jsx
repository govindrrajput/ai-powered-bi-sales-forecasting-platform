import { useCallback, useEffect, useState } from "react";
import { Download, Eye, Plus, Trash2 } from "lucide-react";
import { DataTable } from "../../components/common/DataTable";
import { Modal } from "../../components/common/Modal";
import { ErrorBanner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { catalogService } from "../../services/catalogService";
import { customerService } from "../../services/customerService";
import { orderService } from "../../services/orderService";
import { extractErrorMessage, formatCurrency, formatDateTime } from "../../utils/formatters";

export function OrdersPage() {
  const { currency, hasRole } = useAuth();
  const toast = useToast();
  const canWrite = hasRole("COMPANY_ADMIN", "MANAGER", "EMPLOYEE");

  const [orders, setOrders] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [orderForm, setOrderForm] = useState({
    customer_id: "",
    discount_amount: "0.00",
    tax_rate: "0.00",
    items: [{ product_id: "", quantity: 1 }],
  });

  const [detailOrder, setDetailOrder] = useState(null);
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("CARD");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ordRes, custRes, prodRes] = await Promise.all([
        orderService.list({ page, status: statusFilter || undefined }),
        customerService.list({ page_size: 100 }),
        catalogService.listProducts({ page_size: 100, status: "ACTIVE" }),
      ]);
      setOrders(ordRes.data || []);
      setPagination(ordRes.meta?.pagination || null);
      setCustomers(custRes.data || []);
      setProducts(prodRes.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openOrderDetail = async (id) => {
    try {
      const detail = await orderService.get(id);
      setDetailOrder(detail);
      const paid = (detail.payments || []).reduce((acc, p) => acc + Number(p.amount), 0);
      const remaining = Math.max(0, Number(detail.total_amount) - paid);
      setPaymentAmount(remaining.toFixed(2));
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleCreateOrder = async (e) => {
    e.preventDefault();
    try {
      await orderService.create({
        customer_id: orderForm.customer_id,
        discount_amount: orderForm.discount_amount || "0.00",
        tax_rate: orderForm.tax_rate || "0.00",
        items: orderForm.items.map((it) => ({
          product_id: it.product_id,
          quantity: Number(it.quantity),
        })),
      });
      toast.success("Order created.");
      setCreateOpen(false);
      setOrderForm({ customer_id: "", discount_amount: "0.00", tax_rate: "0.00", items: [{ product_id: "", quantity: 1 }] });
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleStatusChange = async (newStatus) => {
    if (!detailOrder) return;
    try {
      const updated = await orderService.updateStatus(detailOrder.id, newStatus);
      setDetailOrder(updated);
      toast.success(`Order status updated to ${newStatus}.`);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleRecordPayment = async (e) => {
    e.preventDefault();
    if (!detailOrder) return;
    try {
      await orderService.recordPayment(detailOrder.id, {
        amount: paymentAmount,
        method: paymentMethod,
      });
      toast.success("Payment recorded.");
      await openOrderDetail(detailOrder.id);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const columns = [
    { key: "order_number", header: "Order #", render: (r) => <span className="font-mono text-xs font-semibold text-white">{r.order_number}</span> },
    { key: "customer_name", header: "Customer" },
    { key: "ordered_at", header: "Date", render: (r) => formatDateTime(r.ordered_at) },
    { key: "status", header: "Order Status", render: (r) => <StatusBadge value={r.status} /> },
    { key: "payment_status", header: "Payment", render: (r) => <StatusBadge value={r.payment_status} /> },
    { key: "total_amount", header: "Total", align: "right", render: (r) => <span className="font-semibold">{formatCurrency(r.total_amount, currency)}</span> },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (r) => (
        <div className="inline-flex items-center gap-2">
          <button
            type="button"
            onClick={() => openOrderDetail(r.id)}
            className="rounded p-1 text-slate-400 hover:bg-white/15 hover:text-cyan-400"
            title="Inspect order"
          >
            <Eye className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => orderService.downloadInvoice(r.id, r.order_number)}
            className="rounded p-1 text-slate-400 hover:bg-white/15 hover:text-cyan-400"
            title="Download PDF invoice"
          >
            <Download className="h-4 w-4" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Sales & Orders"
        subtitle="Create multi-item orders, process payments, and download PDF invoices"
        actions={
          canWrite && (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-cyan-500"
            >
              <Plus className="h-4 w-4" /> Create Order
            </button>
          )
        }
      />

      <ErrorBanner message={error} onRetry={loadData} />

      <div className="mb-4 flex justify-end">
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="CONFIRMED">Confirmed</option>
          <option value="PROCESSING">Processing</option>
          <option value="SHIPPED">Shipped</option>
          <option value="DELIVERED">Delivered</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      <DataTable columns={columns} rows={orders} loading={loading} pagination={pagination} onPageChange={setPage} />

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Sales Order" maxWidth="max-w-2xl">
        <form onSubmit={handleCreateOrder} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Customer</label>
            <select
              required
              value={orderForm.customer_id}
              onChange={(e) => setOrderForm({ ...orderForm, customer_id: e.target.value })}
              className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
            >
              <option value="">Select customer</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-slate-200">Order Items</label>
              <button
                type="button"
                onClick={() =>
                  setOrderForm({
                    ...orderForm,
                    items: [...orderForm.items, { product_id: "", quantity: 1 }],
                  })
                }
                className="text-xs font-medium text-cyan-400 hover:underline"
              >
                + Add Line Item
              </button>
            </div>
            {orderForm.items.map((item, idx) => (
              <div key={idx} className="flex items-center gap-2">
                <select
                  required
                  value={item.product_id}
                  onChange={(e) => {
                    const next = [...orderForm.items];
                    next[idx].product_id = e.target.value;
                    setOrderForm({ ...orderForm, items: next });
                  }}
                  className="flex-1 rounded-lg border border-white/15 px-3 py-2 text-sm"
                >
                  <option value="">Select product</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.sku} — {p.name} ({formatCurrency(p.selling_price, currency)}, Stock: {p.quantity_on_hand})
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min="1"
                  required
                  value={item.quantity}
                  onChange={(e) => {
                    const next = [...orderForm.items];
                    next[idx].quantity = e.target.value;
                    setOrderForm({ ...orderForm, items: next });
                  }}
                  className="w-24 rounded-lg border border-white/15 px-3 py-2 text-sm"
                />
                {orderForm.items.length > 1 && (
                  <button
                    type="button"
                    onClick={() =>
                      setOrderForm({
                        ...orderForm,
                        items: orderForm.items.filter((_, i) => i !== idx),
                      })
                    }
                    className="rounded p-2 text-rose-400 hover:bg-rose-50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Order Discount ({currency})</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={orderForm.discount_amount}
                onChange={(e) => setOrderForm({ ...orderForm, discount_amount: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Tax Rate (%)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="100"
                value={orderForm.tax_rate}
                onChange={(e) => setOrderForm({ ...orderForm, tax_rate: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">
              Cancel
            </button>
            <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white">
              Submit Order
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(detailOrder)} onClose={() => setDetailOrder(null)} title={`Order ${detailOrder?.order_number || ""}`} maxWidth="max-w-2xl">
        {detailOrder && (
          <div className="space-y-5 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-white/5 p-3">
              <div>
                <p className="font-semibold text-white">{detailOrder.customer_name}</p>
                <p className="text-xs text-slate-400">{formatDateTime(detailOrder.ordered_at)}</p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge value={detailOrder.status} />
                <StatusBadge value={detailOrder.payment_status} />
                <button
                  type="button"
                  onClick={() => orderService.downloadInvoice(detailOrder.id, detailOrder.order_number)}
                  className="inline-flex items-center gap-1 rounded-lg border border-white/15 bg-white/10 px-2.5 py-1 text-xs font-medium hover:bg-white/15"
                >
                  <Download className="h-3.5 w-3.5" /> Invoice PDF
                </button>
              </div>
            </div>

            <div className="overflow-x-auto rounded-lg border border-white/15">
              <table className="min-w-full divide-y divide-white/10 text-left text-xs">
                <thead className="bg-white/5 text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Product</th>
                    <th className="px-3 py-2 text-right">Qty</th>
                    <th className="px-3 py-2 text-right">Unit Price</th>
                    <th className="px-3 py-2 text-right">Line Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/10">
                  {(detailOrder.items || []).map((it) => (
                    <tr key={it.id}>
                      <td className="px-3 py-2">{it.product_sku} — {it.product_name}</td>
                      <td className="px-3 py-2 text-right">{it.quantity}</td>
                      <td className="px-3 py-2 text-right">{formatCurrency(it.unit_price, currency)}</td>
                      <td className="px-3 py-2 text-right font-medium">{formatCurrency(it.line_total, currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex justify-end">
              <div className="w-60 space-y-1 text-xs">
                <div className="flex justify-between"><span className="text-slate-400">Subtotal:</span><span>{formatCurrency(detailOrder.subtotal, currency)}</span></div>
                <div className="flex justify-between"><span className="text-slate-400">Discount:</span><span>-{formatCurrency(detailOrder.discount_amount, currency)}</span></div>
                <div className="flex justify-between"><span className="text-slate-400">Tax ({detailOrder.tax_rate}%):</span><span>{formatCurrency(detailOrder.tax_amount, currency)}</span></div>
                <div className="flex justify-between border-t border-white/15 pt-1 text-sm font-semibold"><span>Total:</span><span>{formatCurrency(detailOrder.total_amount, currency)}</span></div>
              </div>
            </div>

            {canWrite && detailOrder.status !== "CANCELLED" && (
              <div className="grid grid-cols-1 gap-4 border-t border-white/15 pt-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-200">Update Status</label>
                  <div className="flex gap-2">
                    {["PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => handleStatusChange(st)}
                        className="rounded border border-white/15 px-2 py-1 text-xs font-medium hover:bg-white/15"
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>

                {detailOrder.payment_status !== "PAID" && (
                  <form onSubmit={handleRecordPayment} className="space-y-2">
                    <label className="block text-xs font-medium text-slate-200">Record Payment</label>
                    <div className="flex gap-2">
                      <input
                        type="number"
                        step="0.01"
                        min="0.01"
                        required
                        value={paymentAmount}
                        onChange={(e) => setPaymentAmount(e.target.value)}
                        className="w-28 rounded-lg border border-white/15 px-2.5 py-1.5 text-xs"
                      />
                      <select
                        value={paymentMethod}
                        onChange={(e) => setPaymentMethod(e.target.value)}
                        className="rounded-lg border border-white/15 px-2.5 py-1.5 text-xs"
                      >
                        <option value="CARD">Card</option>
                        <option value="BANK_TRANSFER">Bank</option>
                        <option value="CASH">Cash</option>
                        <option value="ONLINE">Online</option>
                      </select>
                      <button type="submit" className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white">
                        Pay
                      </button>
                    </div>
                  </form>
                )}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
