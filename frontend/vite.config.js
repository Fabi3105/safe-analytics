import react from "@vitejs/plugin-react";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig } from "vite";

// O emptyOutDir limpa a pasta a cada build e levaria o .gitkeep com ele. O sentinela tem de
// voltar porque o force-include do pyproject.toml exige que src/safe_analytics/web exista no
// checkout limpo, antes de qualquer build. Só esta saída precisa: web_painel não está no
// force-include e tem config próprio.
function mantemSentinela() {
  let sentinela;
  return {
    name: "safe-analytics-gitkeep",
    apply: "build",
    configResolved(config) {
      sentinela = join(config.build.outDir, ".gitkeep");
    },
    closeBundle() {
      writeFileSync(sentinela, "");
    },
  };
}

export default defineConfig({
  plugins: [react(), mantemSentinela()],
  base: "/",
  build: {
    outDir: "../src/safe_analytics/web",
    emptyOutDir: true,
    assetsInlineLimit: 0,
    chunkSizeWarningLimit: 1500,
  },
});
