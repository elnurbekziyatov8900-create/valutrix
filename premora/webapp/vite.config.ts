import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Served by the bot's aiohttp server under /app/ (see app/web/spa.py).
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: {
    outDir: "dist",
    assetsDir: "assets",
    target: "es2020",
    sourcemap: false,
    chunkSizeWarningLimit: 400,
  },
  server: {
    proxy: { "/api": "http://localhost:8080" },
  },
});
