import api from "./api";

export const authService = {
  register: async (payload) => {
    const res = await api.post("/auth/register/", payload);
    return res.data.data;
  },
  login: async (payload) => {
    const res = await api.post("/auth/login/", payload);
    return res.data.data;
  },
  logout: async (refresh) => {
    const res = await api.post("/auth/logout/", { refresh });
    return res.data.data;
  },
  getMe: async () => {
    const res = await api.get("/auth/me/");
    return res.data.data;
  },
  updateMe: async (payload) => {
    const res = await api.patch("/auth/me/", payload);
    return res.data.data;
  },
  changePassword: async (payload) => {
    const res = await api.post("/auth/change-password/", payload);
    return res.data.data;
  },
  requestPasswordReset: async (email) => {
    const res = await api.post("/auth/password-reset/", { email });
    return res.data.data;
  },
  confirmPasswordReset: async (payload) => {
    const res = await api.post("/auth/password-reset/confirm/", payload);
    return res.data.data;
  },
};
