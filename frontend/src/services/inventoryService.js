import api from "./api";

export const inventoryService = {
  listInventory: async (params = {}) => {
    const res = await api.get("/inventory/", { params });
    return res.data;
  },
  listAlerts: async (params = {}) => {
    const res = await api.get("/inventory/alerts/", { params });
    return res.data;
  },
  getValuation: async () => {
    const res = await api.get("/inventory/valuation/");
    return res.data.data;
  },
  adjustStock: async (payload) => {
    const res = await api.post("/inventory/adjust/", payload);
    return res.data.data;
  },
  listMovements: async (params = {}) => {
    const res = await api.get("/stock-movements/", { params });
    return res.data;
  },
};
