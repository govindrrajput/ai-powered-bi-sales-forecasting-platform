import api from "./api";

export const analyticsService = {
  getDashboardSummary: async (params = {}) => {
    const res = await api.get("/dashboard/summary/", { params });
    return res.data.data;
  },
  getSales: async (params = {}) => {
    const res = await api.get("/analytics/sales/", { params });
    return res.data.data;
  },
  getRevenueMargins: async (params = {}) => {
    const res = await api.get("/analytics/revenue-margins/", { params });
    return res.data.data;
  },
  getCategories: async (params = {}) => {
    const res = await api.get("/analytics/categories/", { params });
    return res.data.data;
  },
  getProducts: async (params = {}) => {
    const res = await api.get("/analytics/products/", { params });
    return res.data.data;
  },
  getCustomers: async (params = {}) => {
    const res = await api.get("/analytics/customers/", { params });
    return res.data.data;
  },
};
