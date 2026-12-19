import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Forward WebSocket and API calls to the FastAPI backend, so the page
      // and the socket share one origin (no hard-coded backend URL).
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
      "/health": { target: "http://127.0.0.1:8000" },
      "/api": { target: "http://127.0.0.1:8000" },
    },
  },
});
