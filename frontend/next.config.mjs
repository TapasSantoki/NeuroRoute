export default {
  async rewrites() {
    const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
    return ["query", "history", "history/:id"].map(path => ({
      source: "/api/" + path, destination: backend + "/" + path
    }));
  },
};
