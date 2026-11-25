import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Painel exportado: um unico script e um unico estilo, depois embutidos num arquivo HTML sem dependencias externas.
export default defineConfig({
  plugins: [react()],
  base: "./",
  publicDir: false,
  build: {
    outDir: "../src/safe_analytics/web_painel",
    emptyOutDir: true,
    assetsInlineLimit: 100000000,
    chunkSizeWarningLimit: 2000,
    cssCodeSplit: false,
    rollupOptions: { input: "painel.html", output: { inlineDynamicImports: true } },
  },
});
