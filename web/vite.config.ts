import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:18765",
    },
  },
  build: {
    outDir: "../src/agent_skills_bunker/web/static",
    emptyOutDir: true,
    sourcemap: false,
  },
});
