import api from "./api";

export const customerService = {
  list: async (params = {}) => {
    const res = await api.get("/customers/", { params });
    return res.data;
  },
  create: async (payload) => {
    const res = await api.post("/customers/", payload);
    return res.data.data;
  },
  update: async (id, payload) => {
    const res = await api.patch(`/customers/${id}/`, payload);
    return res.data.data;
  },
  remove: async (id) => {
    await api.delete(`/customers/${id}/`);
  },
  getOrders: async (id, params = {}) => {
    const res = await api.get(`/customers/${id}/orders/`, { params });
    return res.data;
  },
  getSegments: async () => {
    const res = await api.get("/customers/segments/");
    return res.data.data;
  },
};
