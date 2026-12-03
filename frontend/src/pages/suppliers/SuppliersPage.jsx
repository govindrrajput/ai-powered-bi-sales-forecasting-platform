import { useCallback, useEffect, useState } from "react";
import { Plus, ShoppingBag } from "lucide-react";
import { DataTable } from "../../components/common/DataTable";
import { Modal } from "../../components/common/Modal";
import { ErrorBanner, PageHeader } from "../../components/common/StateViews";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { catalogService } from "../../services/catalogService";
import { supplierService } from "../../services/supplierService";
import { extractErrorMessage, formatCurrency, formatDate } from "../../utils/formatters";

export function SuppliersPage() {
  const { currency, hasRole } = useAuth();
  const toast = useToast();
  const canWrite = hasRole("COMPANY_ADMIN", "MANAGER");

  const [tab, setTab] = useState("suppliers");
  const [suppliers, setSuppliers] = useState([]);
  const [purchases, setPurchases] = useState([]);
  const [products, setProducts] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [supModal, setSupModal] = useState(false);
  const [supForm, setSupForm] = useState({ name: "", contact_person: "", email: "", phone: "", lead_time_days: 7 });

  const [poModal, setPoModal] = useState(false);
  const [poForm, setPoForm] = useState({ supplier: "", product: "", quantity: 10, unit_cost: "", reference_no: "" });

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [supRes, prodRes] = await Promise.all([
        supplierService.list({ page: tab === "suppliers" ? page : 1, page_size: 50 }),
        catalogService.listProducts({ page_size: 100 }),
      ]);
      setSuppliers(supRes.data || []);
      setProducts(prodRes.data || []);

      if (tab === "suppliers") {
        setPagination(supRes.meta?.pagination || null);
      } else {
        const purRes = await supplierService.listPurchases({ page });
        setPurchases(purRes.data || []);
        setPagination(purRes.meta?.pagination || null);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [tab, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateSupplier = async (e) => {
    e.preventDefault();
    try {
      await supplierService.create({ ...supForm, lead_time_days: Number(supForm.lead_time_days) });
      toast.success("Supplier added.");
      setSupForm({ name: "", contact_person: "", email: "", phone: "", lead_time_days: 7 });
      setSupModal(false);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleCreatePurchase = async (e) => {
    e.preventDefault();
    try {
      await supplierService.createPurchase({
        ...poForm,
        quantity: Number(poForm.quantity),
      });
      toast.success("Purchase recorded and inventory restocked.");
      setPoForm({ supplier: "", product: "", quantity: 10, unit_cost: "", reference_no: "" });
      setPoModal(false);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const supplierColumns = [
    { key: "name", header: "Supplier", render: (r) => <span className="font-medium text-white">{r.name}</span> },
    { key: "contact_person", header: "Contact", render: (r) => r.contact_person || "—" },
    { key: "email", header: "Email", render: (r) => r.email || "—" },
    { key: "phone", header: "Phone", render: (r) => r.phone || "—" },
    { key: "lead_time_days", header: "Lead Time", render: (r) => `${r.lead_time_days} days` },
  ];

  const purchaseColumns = [
    { key: "purchased_at", header: "Date", render: (r) => formatDate(r.purchased_at) },
    { key: "reference_no", header: "Reference", render: (r) => r.reference_no || "—" },
    { key: "supplier_name", header: "Supplier" },
    { key: "product_name", header: "Product", render: (r) => `${r.product_sku} — ${r.product_name}` },
    { key: "quantity", header: "Qty", align: "right" },
    { key: "unit_cost", header: "Unit Cost", align: "right", render: (r) => formatCurrency(r.unit_cost, currency) },
    { key: "total_cost", header: "Total", align: "right", render: (r) => <span className="font-semibold">{formatCurrency(r.total_cost, currency)}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Suppliers & Procurement"
        subtitle="Manage vendor directory and restock purchases"
        actions={
          canWrite && (
            <>
              <button
                type="button"
                onClick={() => setPoModal(true)}
                className="inline-flex items-center gap-2 rounded-lg border border-white/15 bg-white/10 px-3.5 py-2 text-sm font-medium text-slate-200 hover:bg-white/10"
              >
                <ShoppingBag className="h-4 w-4" /> Record Purchase
              </button>
              <button
                type="button"
                onClick={() => setSupModal(true)}
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-cyan-500"
              >
                <Plus className="h-4 w-4" /> Add Supplier
              </button>
            </>
          )
        }
      />

      <ErrorBanner message={error} onRetry={loadData} />

      <div className="mb-4 inline-flex rounded-lg border border-white/15 bg-slate-900/50 backdrop-blur-xl p-1">
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("suppliers");
          }}
          className={`rounded-md px-3.5 py-1.5 text-sm font-medium ${
            tab === "suppliers" ? "bg-cyan-600 text-white" : "text-slate-300"
          }`}
        >
          Suppliers
        </button>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("purchases");
          }}
          className={`rounded-md px-3.5 py-1.5 text-sm font-medium ${
            tab === "purchases" ? "bg-cyan-600 text-white" : "text-slate-300"
          }`}
        >
          Purchase Records
        </button>
      </div>

      <DataTable
        columns={tab === "suppliers" ? supplierColumns : purchaseColumns}
        rows={tab === "suppliers" ? suppliers : purchases}
        loading={loading}
        pagination={pagination}
        onPageChange={setPage}
      />

      <Modal open={supModal} onClose={() => setSupModal(false)} title="Add Supplier">
        <form onSubmit={handleCreateSupplier} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Supplier Name</label>
            <input type="text" required value={supForm.name} onChange={(e) => setSupForm({ ...supForm, name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Contact Person</label>
              <input type="text" value={supForm.contact_person} onChange={(e) => setSupForm({ ...supForm, contact_person: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Lead Time (Days)</label>
              <input type="number" min="1" value={supForm.lead_time_days} onChange={(e) => setSupForm({ ...supForm, lead_time_days: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Email</label>
              <input type="email" value={supForm.email} onChange={(e) => setSupForm({ ...supForm, email: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Phone</label>
              <input type="text" value={supForm.phone} onChange={(e) => setSupForm({ ...supForm, phone: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setSupModal(false)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white">Save Supplier</button>
          </div>
        </form>
      </Modal>

      <Modal open={poModal} onClose={() => setPoModal(false)} title="Record Purchase (Auto Stock-In)">
        <form onSubmit={handleCreatePurchase} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Supplier</label>
            <select required value={poForm.supplier} onChange={(e) => setPoForm({ ...poForm, supplier: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm">
              <option value="">Select supplier</option>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Product</label>
            <select required value={poForm.product} onChange={(e) => setPoForm({ ...poForm, product: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm">
              <option value="">Select product</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Quantity</label>
              <input type="number" min="1" required value={poForm.quantity} onChange={(e) => setPoForm({ ...poForm, quantity: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Unit Cost</label>
              <input type="number" step="0.01" min="0" required value={poForm.unit_cost} onChange={(e) => setPoForm({ ...poForm, unit_cost: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Reference #</label>
              <input type="text" value={poForm.reference_no} onChange={(e) => setPoForm({ ...poForm, reference_no: e.target.value })} placeholder="PO-2026" className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setPoModal(false)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white">Record Purchase</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
