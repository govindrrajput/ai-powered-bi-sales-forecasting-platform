import api from "./api";

export const orderService = {
  list: async (params = {}) => {
    const res = await api.get("/orders/", { params });
    return res.data;
  },
  get: async (id) => {
    const res = await api.get(`/orders/${id}/`);
    return res.data.data;
  },
  create: async (payload) => {
    const res = await api.post("/orders/", payload);
    return res.data.data;
  },
  updateStatus: async (id, status) => {
    const res = await api.post(`/orders/${id}/status/`, { status });
    return res.data.data;
  },
  recordPayment: async (id, payload) => {
    const res = await api.post(`/orders/${id}/payments/`, payload);
    return res.data.data;
  },
  downloadInvoice: async (id, orderNumber) => {
    const res = await api.get(`/orders/${id}/invoice/`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `invoice-${orderNumber || id}.pdf`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
