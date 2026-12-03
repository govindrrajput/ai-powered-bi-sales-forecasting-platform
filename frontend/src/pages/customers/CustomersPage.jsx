import { useCallback, useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { DataTable } from "../../components/common/DataTable";
import { Modal } from "../../components/common/Modal";
import { ErrorBanner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { customerService } from "../../services/customerService";
import { extractErrorMessage, formatCurrency } from "../../utils/formatters";

const EMPTY_CUSTOMER = { name: "", email: "", phone: "", company_name: "", address: "" };

export function CustomersPage() {
  const { currency, hasRole } = useAuth();
  const toast = useToast();
  const canWrite = hasRole("COMPANY_ADMIN", "MANAGER", "EMPLOYEE");

  const [customers, setCustomers] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [segment, setSegment] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_CUSTOMER);
  const [saving, setSaving] = useState(false);

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await customerService.list({
        page,
        search: search || undefined,
        segment: segment || undefined,
      });
      setCustomers(res.data || []);
      setPagination(res.meta?.pagination || null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, search, segment]);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await customerService.create(form);
      toast.success("Customer created.");
      setForm(EMPTY_CUSTOMER);
      setModalOpen(false);
      loadCustomers();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const columns = [
    { key: "name", header: "Name", render: (r) => <span className="font-medium text-white">{r.name}</span> },
    { key: "company_name", header: "Company", render: (r) => r.company_name || "—" },
    { key: "email", header: "Email", render: (r) => r.email || "—" },
    { key: "phone", header: "Phone", render: (r) => r.phone || "—" },
    { key: "segment", header: "Segment", render: (r) => <StatusBadge value={r.segment} /> },
    { key: "total_orders", header: "Orders", align: "right" },
    {
      key: "total_spent",
      header: "Total Spent",
      align: "right",
      render: (r) => <span className="font-semibold">{formatCurrency(r.total_spent, currency)}</span>,
    },
    {
      key: "is_repeat_customer",
      header: "Repeat",
      render: (r) => (r.is_repeat_customer ? "Yes" : "No"),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Customers"
        subtitle="Customer profiles, repeat buyer identification, and lifetime spend"
        actions={
          canWrite && (
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-cyan-500"
            >
              <Plus className="h-4 w-4" /> Add Customer
            </button>
          )
        }
      />

      <ErrorBanner message={error} onRetry={loadCustomers} />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search customers by name, email, or company..."
            className="w-full rounded-lg border border-white/15 bg-white/10 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={segment}
          onChange={(e) => {
            setPage(1);
            setSegment(e.target.value);
          }}
          className="rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-sm"
        >
          <option value="">All Segments</option>
          <option value="NEW">New</option>
          <option value="REGULAR">Regular</option>
          <option value="VIP">VIP</option>
          <option value="AT_RISK">At Risk</option>
        </select>
      </div>

      <DataTable columns={columns} rows={customers} loading={loading} pagination={pagination} onPageChange={setPage} />

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Add Customer">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Full Name</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Email</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Phone</label>
              <input
                type="text"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Company Name</label>
            <input
              type="text"
              value={form.company_name}
              onChange={(e) => setForm({ ...form, company_name: e.target.value })}
              className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Customer"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
