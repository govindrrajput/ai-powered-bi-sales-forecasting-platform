import api from "./api";

export const reportService = {
  downloadReport: async ({ report_type, export_format, start_date, end_date }) => {
    const res = await api.get("/reports/export/", {
      params: {
        report_type,
        export_format,
        start_date: start_date || undefined,
        end_date: end_date || undefined,
      },
      responseType: "blob",
    });
    const ext = export_format || "csv";
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `${report_type}-report.${ext}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
