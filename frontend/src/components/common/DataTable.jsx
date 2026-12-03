import { ChevronLeft, ChevronRight, Inbox } from "lucide-react";
import { EmptyState, LoadingSpinner } from "./StateViews";

export function DataTable({
  columns,
  rows,
  loading = false,
  emptyTitle = "No records found",
  emptyDescription = "Try adjusting your filters or create a new item.",
  pagination,
  onPageChange,
}) {
  if (loading) {
    return (
      <div className="glass-card">
        <LoadingSpinner />
      </div>
    );
  }

  if (!rows || rows.length === 0) {
    return <EmptyState icon={Inbox} title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <div className="glass-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-white/10 text-left text-sm">
          <thead className="bg-slate-950/45 backdrop-blur-md">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400 ${
                    col.align === "right" ? "text-right" : ""
                  }`}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/10">
            {rows.map((row, idx) => (
              <tr key={row.id || idx} className="transition-colors duration-150 hover:bg-white/5">
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`whitespace-nowrap px-4 py-3 text-slate-200 ${
                      col.align === "right" ? "text-right" : ""
                    }`}
                  >
                    {col.render ? col.render(row) : row[col.key] ?? "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {pagination && pagination.total_pages > 1 && (
        <div className="flex items-center justify-between border-t border-white/10 bg-slate-950/35 px-4 py-3 text-xs text-slate-300">
          <span>
            Page <strong className="text-white">{pagination.page}</strong> of{" "}
            <strong className="text-white">{pagination.total_pages}</strong> ({pagination.count} total)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!pagination.previous}
              onClick={() => onPageChange(pagination.page - 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 font-medium text-slate-200 transition-colors hover:bg-white/15 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </button>
            <button
              type="button"
              disabled={!pagination.next}
              onClick={() => onPageChange(pagination.page + 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-white/15 bg-white/5 px-2.5 py-1.5 font-medium text-slate-200 transition-colors hover:bg-white/15 disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
