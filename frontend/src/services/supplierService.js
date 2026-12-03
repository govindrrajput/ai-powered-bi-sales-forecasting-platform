import api from "./api";

export const supplierService = {
  list: async (params = {}) => {
    const res = await api.get("/suppliers/", { params });
    return res.data;
  },
  create: async (payload) => {
    const res = await api.post("/suppliers/", payload);
    return res.data.data;
  },
  update: async (id, payload) => {
    const res = await api.patch(`/suppliers/${id}/`, payload);
    return res.data.data;
  },
  remove: async (id) => {
    await api.delete(`/suppliers/${id}/`);
  },
  listSupplierProducts: async (supplierId) => {
    const res = await api.get(`/suppliers/${supplierId}/products/`);
    return res.data.data;
  },
  linkProduct: async (supplierId, payload) => {
    const res = await api.post(`/suppliers/${supplierId}/products/`, payload);
    return res.data.data;
  },
  listPurchases: async (params = {}) => {
    const res = await api.get("/purchases/", { params });
    return res.data;
  },
  createPurchase: async (payload) => {
    const res = await api.post("/purchases/", payload);
    return res.data.data;
  },
};
