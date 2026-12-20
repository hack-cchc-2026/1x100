import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react(), {
    name: "aguila-offline-modules",
    // Incluye archivos públicos sin hash (planos, guías, iconos) y los módulos de Vite.
    apply: "build",
    writeBundle({ dir }) {
      if (!dir) throw new Error("Falta el directorio de salida de la PWA");
      const hash = createHash("sha256");
      for (const name of readdirSync(dir, { recursive: true, encoding: "utf8" }).sort()) {
        const file = join(dir, name);
        if (statSync(file).isFile()) {
          hash.update(name.replaceAll("\\", "/")).update(readFileSync(file));
        }
      }
      const sw = join(dir, "sw.js");
      const version = hash.digest("hex").slice(0, 16);
      writeFileSync(sw, readFileSync(sw, "utf8").replace("aguila-shell-dev", "aguila-shell-" + version));
    },
    // El service worker también necesita los módulos diferidos y el worker de PDF.js.
    transformIndexHtml(_html, {bundle}) {
      return Object.keys(bundle ?? {}).filter(file => file.endsWith(".js") || file.endsWith(".mjs"))
        .map(file => ({tag:"meta", attrs:{"data-offline-src":"/" + file}}));
    },
  }],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": {
        target: "ws://127.0.0.1:8000",
        ws: true,
      },
    },
  },
});
