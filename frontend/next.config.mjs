export default {
  experimental: { proxyTimeout: 120000 },
  async rewrites() {
    const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
    return ["documents", "documents/:id", "query", "compare", "system", "history", "history/:id", "evaluation/latest", "evaluation/latest/runs/:id"].map(path => ({
      source: "/api/" + path, destination: backend + "/" + path
    }));
  },
};
