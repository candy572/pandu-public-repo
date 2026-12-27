import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the UI calls /api on the Vite server, which proxies to FastAPI.
// In Docker, nginx does the same job (see nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": process.env.VITE_API_PROXY ?? "http://localhost:8000" },
  },
});
