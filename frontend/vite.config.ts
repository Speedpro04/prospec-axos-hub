import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Em localhost, /api vai para o backend FastAPI (uvicorn na porta 8000), sem CORS.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5177,
    strictPort: true,
    proxy: { "/api": "http://localhost:8000" },
  },
  test: { environment: "node" },
});
