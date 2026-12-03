import api from "./api";

export const catalogService = {
  listCategories: async (params = {}) => {
    const res = await api.get("/categories/", { params });
    return res.data;
  },
  createCategory: async (payload) => {
    const res = await api.post("/categories/", payload);
    return res.data.data;
  },
  updateCategory: async (id, payload) => {
    const res = await api.patch(`/categories/${id}/`, payload);
    return res.data.data;
  },
  deleteCategory: async (id) => {
    await api.delete(`/categories/${id}/`);
  },
  listProducts: async (params = {}) => {
    const res = await api.get("/products/", { params });
    return res.data;
  },
  createProduct: async (payload) => {
    const res = await api.post("/products/", payload);
    return res.data.data;
  },
  updateProduct: async (id, payload) => {
    const res = await api.patch(`/products/${id}/`, payload);
    return res.data.data;
  },
  deleteProduct: async (id) => {
    await api.delete(`/products/${id}/`);
  },
};
