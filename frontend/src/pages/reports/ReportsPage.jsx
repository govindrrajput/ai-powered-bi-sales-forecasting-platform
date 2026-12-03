import { useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { PageHeader } from "../../components/common/StateViews";
import { useToast } from "../../context/ToastContext";
import { reportService } from "../../services/reportService";
import { extractErrorMessage } from "../../utils/formatters";

const REPORT_TYPES = [
  {
    key: "sales",
    title: "Sales Report",
    description: "Order-by-order breakdown with subtotals, discounts, taxes, and payment statuses.",
  },
  {
    key: "revenue",
    title: "Revenue & Profit Margin Report",
    description: "Product-level revenue, COGS, gross profit, and margin percentage.",
  },
  {
    key: "inventory",
    title: "Inventory Valuation Report",
    description: "Current stock on hand, reorder thresholds, low-stock flags, and asset valuation.",
  },
  {
    key: "customers",
    title: "Customer Intelligence Report",
    description: "Customer directory with segmentation, order counts, and lifetime spend.",
  },
  {
    key: "forecasting",
    title: "Sales Forecasting Report",
    description: "Predicted future demand, confidence intervals, and selected ML model.",
  },
];

export function ReportsPage() {
  const toast = useToast();
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [downloading, setDownloading] = useState("");

  const handleExport = async (reportType, exportFormat) => {
    const key = `${reportType}:${exportFormat}`;
    setDownloading(key);
    try {
      await reportService.downloadReport({
        report_type: reportType,
        export_format: exportFormat,
        start_date: startDate,
        end_date: endDate,
      });
      toast.success(`Downloaded ${reportType} (${exportFormat.toUpperCase()}) report.`);
    } catch (err) {
      toast.error(extractErrorMessage(err, "Failed to export report."));
    } finally {
      setDownloading("");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Export Center"
        subtitle="Generate and download audit-ready CSV, Excel, and PDF business reports"
        actions={
          <div className="flex items-center gap-2">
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
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {REPORT_TYPES.map((rep) => (
          <div key={rep.key} className="flex flex-col justify-between glass-card-hover p-5">
            <div>
              <h2 className="text-base font-semibold text-white">{rep.title}</h2>
              <p className="mt-1 text-sm text-slate-400">{rep.description}</p>
            </div>

            <div className="mt-5 flex flex-wrap gap-2">
              <button
                type="button"
                disabled={Boolean(downloading)}
                onClick={() => handleExport(rep.key, "csv")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-white/10 disabled:opacity-50"
              >
                <Download className="h-3.5 w-3.5" /> CSV
              </button>
              <button
                type="button"
                disabled={Boolean(downloading)}
                onClick={() => handleExport(rep.key, "xlsx")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-400/30 bg-emerald-500/15 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-100 disabled:opacity-50"
              >
                <FileSpreadsheet className="h-3.5 w-3.5" /> Excel (.xlsx)
              </button>
              <button
                type="button"
                disabled={Boolean(downloading)}
                onClick={() => handleExport(rep.key, "pdf")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-brand-100 disabled:opacity-50"
              >
                <FileText className="h-3.5 w-3.5" /> PDF
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
