import api from "./api";

export const organizationService = {
  getCurrent: async () => {
    const res = await api.get("/organizations/current/");
    return res.data.data;
  },
  updateCurrent: async (payload) => {
    const res = await api.patch("/organizations/current/", payload);
    return res.data.data;
  },
  listUsers: async (params = {}) => {
    const res = await api.get("/users/", { params });
    return res.data;
  },
  createUser: async (payload) => {
    const res = await api.post("/users/", payload);
    return res.data.data;
  },
  updateUser: async (id, payload) => {
    const res = await api.patch(`/users/${id}/`, payload);
    return res.data.data;
  },
  assignRoles: async (id, roles) => {
    const res = await api.put(`/users/${id}/roles/`, { roles });
    return res.data.data;
  },
  listRoles: async () => {
    const res = await api.get("/users/roles/");
    return res.data.data;
  },
};
