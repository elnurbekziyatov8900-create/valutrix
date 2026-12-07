import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

import pkg from "./package.json";

// Served by the bot's aiohttp server under /app/ (see app/web/spa.py).
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  define: {
    "import.meta.env.VITE_APP_VERSION": JSON.stringify(pkg.version),
  },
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
