import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const api = "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    // In development, pass API calls and live updates on to the Python server.
    proxy: { "/help-requests": api, "/knowledge": api, "/ws": { target: api, ws: true } },
  },
  test: { environment: "jsdom" },
});
