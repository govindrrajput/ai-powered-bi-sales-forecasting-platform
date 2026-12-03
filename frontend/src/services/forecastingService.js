import api from "./api";

export const forecastingService = {
  listRuns: async (params = {}) => {
    const res = await api.get("/forecasting/runs/", { params });
    return res.data;
  },
  getRun: async (id) => {
    const res = await api.get(`/forecasting/runs/${id}/`);
    return res.data.data;
  },
  triggerRun: async (payload) => {
    const res = await api.post("/forecasting/runs/", payload);
    return res.data.data;
  },
  listModels: async () => {
    const res = await api.get("/forecasting/models/");
    return res.data;
  },
  getActualVsPredicted: async (params = {}) => {
    const res = await api.get("/forecasting/actual-vs-predicted/", { params });
    return res.data.data;
  },
};
