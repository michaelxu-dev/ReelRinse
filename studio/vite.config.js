import { defineConfig } from "vite";
import { copyFileSync } from "node:fs";
export default defineConfig({
  publicDir: false,
  plugins: [
    {
      name: "headers",
      apply: "build",
      closeBundle() {
        copyFileSync("_headers", "dist/_headers");
      },
    },
  ],
  server: { proxy: { "/api": "http://127.0.0.1:3003" } },
  build: {
    assetsInlineLimit: 0,
    rollupOptions: { input: ["index.html", "admin/index.html"] },
  },
});
