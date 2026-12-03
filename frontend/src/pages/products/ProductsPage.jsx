import { useCallback, useEffect, useState } from "react";
import { Edit2, FolderPlus, Plus, Search, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../../components/common/ConfirmDialog";
import { DataTable } from "../../components/common/DataTable";
import { Modal } from "../../components/common/Modal";
import { ErrorBanner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { catalogService } from "../../services/catalogService";
import { extractErrorMessage, formatCurrency } from "../../utils/formatters";

const EMPTY_PRODUCT = {
  category: "",
  sku: "",
  name: "",
  description: "",
  cost_price: "",
  selling_price: "",
  reorder_level: 10,
  unit: "unit",
  status: "ACTIVE",
  initial_stock: 0,
};

export function ProductsPage() {
  const { currency, hasRole } = useAuth();
  const toast = useToast();
  const canEdit = hasRole("COMPANY_ADMIN", "MANAGER");

  const [products, setProducts] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [page, setPage] = useState(1);

  const [productModalOpen, setProductModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState(null);
  const [form, setForm] = useState(EMPTY_PRODUCT);
  const [saving, setSaving] = useState(false);

  const [categoryModalOpen, setCategoryModalOpen] = useState(false);
  const [categoryName, setCategoryName] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [prodRes, catRes] = await Promise.all([
        catalogService.listProducts({
          page,
          search: search || undefined,
          status: statusFilter || undefined,
          category: categoryFilter || undefined,
        }),
        catalogService.listCategories({ page_size: 100 }),
      ]);
      setProducts(prodRes.data || []);
      setPagination(prodRes.meta?.pagination || null);
      setCategories(catRes.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, categoryFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreateModal = () => {
    setEditingProduct(null);
    setForm({ ...EMPTY_PRODUCT, category: categories[0]?.id || "" });
    setProductModalOpen(true);
  };

  const openEditModal = (product) => {
    setEditingProduct(product);
    setForm({
      category: product.category,
      sku: product.sku,
      name: product.name,
      description: product.description || "",
      cost_price: product.cost_price,
      selling_price: product.selling_price,
      reorder_level: product.reorder_level,
      unit: product.unit,
      status: product.status,
      initial_stock: 0,
    });
    setProductModalOpen(true);
  };

  const handleSaveProduct = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingProduct) {
        const { initial_stock: _ignored, ...payload } = form;
        await catalogService.updateProduct(editingProduct.id, payload);
        toast.success("Product updated.");
      } else {
        await catalogService.createProduct({
          ...form,
          reorder_level: Number(form.reorder_level),
          initial_stock: Number(form.initial_stock || 0),
        });
        toast.success("Product created.");
      }
      setProductModalOpen(false);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    try {
      await catalogService.createCategory({ name: categoryName });
      toast.success("Category created.");
      setCategoryName("");
      setCategoryModalOpen(false);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleDeleteProduct = async () => {
    if (!deleteTarget) return;
    try {
      await catalogService.deleteProduct(deleteTarget.id);
      toast.success("Product deleted.");
      setDeleteTarget(null);
      loadData();
    } catch (err) {
      toast.error(extractErrorMessage(err, "Cannot delete product linked to orders or stock history."));
    }
  };

  const columns = [
    { key: "sku", header: "SKU", render: (r) => <span className="font-mono text-xs font-semibold">{r.sku}</span> },
    { key: "name", header: "Product", render: (r) => <span className="font-medium text-white">{r.name}</span> },
    { key: "category_name", header: "Category" },
    {
      key: "cost_price",
      header: "Cost",
      align: "right",
      render: (r) => formatCurrency(r.cost_price, currency),
    },
    {
      key: "selling_price",
      header: "Price",
      align: "right",
      render: (r) => <span className="font-semibold">{formatCurrency(r.selling_price, currency)}</span>,
    },
    { key: "quantity_on_hand", header: "Stock", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  if (canEdit) {
    columns.push({
      key: "actions",
      header: "Actions",
      align: "right",
      render: (r) => (
        <div className="inline-flex items-center gap-2">
          <button
            type="button"
            onClick={() => openEditModal(r)}
            className="rounded p-1 text-slate-400 hover:bg-white/15 hover:text-cyan-400"
            title="Edit product"
          >
            <Edit2 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setDeleteTarget(r)}
            className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-400"
            title="Delete product"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ),
    });
  }

  return (
    <div>
      <PageHeader
        title="Products & Categories"
        subtitle="Manage SKU catalog, pricing, margins, and reorder thresholds"
        actions={
          canEdit && (
            <>
              <button
                type="button"
                onClick={() => setCategoryModalOpen(true)}
                className="inline-flex items-center gap-2 rounded-lg border border-white/15 bg-white/10 px-3.5 py-2 text-sm font-medium text-slate-200 hover:bg-white/10"
              >
                <FolderPlus className="h-4 w-4" /> New Category
              </button>
              <button
                type="button"
                onClick={openCreateModal}
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-cyan-500"
              >
                <Plus className="h-4 w-4" /> Add Product
              </button>
            </>
          )
        }
      />

      <ErrorBanner message={error} onRetry={loadData} />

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
            placeholder="Search by SKU, name, or category..."
            className="w-full rounded-lg border border-white/15 bg-white/10 py-2 pl-9 pr-3 text-sm focus:border-cyan-400 focus:outline-none"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => {
            setPage(1);
            setCategoryFilter(e.target.value);
          }}
          className="rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-sm"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="INACTIVE">Inactive</option>
          <option value="DISCONTINUED">Discontinued</option>
        </select>
      </div>

      <DataTable
        columns={columns}
        rows={products}
        loading={loading}
        pagination={pagination}
        onPageChange={setPage}
      />

      <Modal
        open={productModalOpen}
        onClose={() => setProductModalOpen(false)}
        title={editingProduct ? `Edit ${editingProduct.sku}` : "Create Product"}
      >
        <form onSubmit={handleSaveProduct} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">SKU</label>
              <input
                type="text"
                required
                value={form.sku}
                onChange={(e) => setForm({ ...form, sku: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Category</label>
              <select
                required
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              >
                <option value="">Select category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Product Name</label>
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
              <label className="mb-1 block text-xs font-medium text-slate-200">Cost Price</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={form.cost_price}
                onChange={(e) => setForm({ ...form, cost_price: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Selling Price</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={form.selling_price}
                onChange={(e) => setForm({ ...form, selling_price: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Reorder Level</label>
              <input
                type="number"
                min="0"
                value={form.reorder_level}
                onChange={(e) => setForm({ ...form, reorder_level: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Status</label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
              >
                <option value="ACTIVE">ACTIVE</option>
                <option value="INACTIVE">INACTIVE</option>
                <option value="DISCONTINUED">DISCONTINUED</option>
              </select>
            </div>
            {!editingProduct && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-200">Initial Stock</label>
                <input
                  type="number"
                  min="0"
                  value={form.initial_stock}
                  onChange={(e) => setForm({ ...form, initial_stock: e.target.value })}
                  className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
                />
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={() => setProductModalOpen(false)}
              className="rounded-lg border border-white/15 px-4 py-2 text-sm font-medium text-slate-200"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500 disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Product"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={categoryModalOpen} onClose={() => setCategoryModalOpen(false)} title="Create Category" maxWidth="max-w-sm">
        <form onSubmit={handleCreateCategory} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Category Name</label>
            <input
              type="text"
              required
              value={categoryName}
              onChange={(e) => setCategoryName(e.target.value)}
              placeholder="e.g. Electronics"
              className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCategoryModalOpen(false)}
              className="rounded-lg border border-white/15 px-3.5 py-2 text-sm"
            >
              Cancel
            </button>
            <button type="submit" className="rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white">
              Create
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDeleteProduct}
        title="Delete Product"
        message={`Delete "${deleteTarget?.name}" (${deleteTarget?.sku})?`}
        confirmLabel="Delete"
        danger
      />
    </div>
  );
}
