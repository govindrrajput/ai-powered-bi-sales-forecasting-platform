const BADGE_VARIANTS = {
  ACTIVE: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  INACTIVE: "bg-slate-500/15 text-slate-300 border-slate-400/30",
  DISCONTINUED: "bg-rose-500/15 text-rose-300 border-rose-400/30",
  CONFIRMED: "bg-cyan-500/15 text-cyan-300 border-cyan-400/30",
  PROCESSING: "bg-indigo-500/15 text-indigo-300 border-indigo-400/30",
  SHIPPED: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  DELIVERED: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  PENDING: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  CANCELLED: "bg-rose-500/15 text-rose-300 border-rose-400/30",
  PAID: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  PARTIAL: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  UNPAID: "bg-rose-500/15 text-rose-300 border-rose-400/30",
  REFUNDED: "bg-slate-500/15 text-slate-300 border-slate-400/30",
  VIP: "bg-violet-500/15 text-violet-300 border-violet-400/30",
  REGULAR: "bg-cyan-500/15 text-cyan-300 border-cyan-400/30",
  NEW: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  AT_RISK: "bg-rose-500/15 text-rose-300 border-rose-400/30",
  IN: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  OUT: "bg-rose-500/15 text-rose-300 border-rose-400/30",
  ADJUSTMENT: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  LOW_STOCK: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  ORDER_UPDATE: "bg-cyan-500/15 text-cyan-300 border-cyan-400/30",
  SALES_SUMMARY: "bg-indigo-500/15 text-indigo-300 border-indigo-400/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
  INSUFFICIENT_DATA: "bg-amber-500/15 text-amber-300 border-amber-400/30",
  FAILED: "bg-rose-500/15 text-rose-300 border-rose-400/30",
};

export function StatusBadge({ value }) {
  const label = String(value || "—").replace(/_/g, " ");
  const style = BADGE_VARIANTS[value] || "bg-white/10 text-slate-200 border-white/20";
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium backdrop-blur-sm ${style}`}>
      {label}
    </span>
  );
}
