import api from "./api";

export const notificationService = {
  list: async (params = {}) => {
    const res = await api.get("/notifications/", { params });
    return res.data;
  },
  getUnreadCount: async () => {
    const res = await api.get("/notifications/unread-count/");
    return res.data.data?.unread_count || 0;
  },
  markRead: async (id) => {
    const res = await api.patch(`/notifications/${id}/read/`);
    return res.data.data;
  },
  markAllRead: async () => {
    const res = await api.post("/notifications/read-all/");
    return res.data.data;
  },
};
