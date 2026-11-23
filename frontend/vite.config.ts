/// <reference types="vitest/config" />
import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import { tanstackRouter } from "@tanstack/router-plugin/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// 127.0.0.1: Node localhost'u önce ::1'e çözer, uvicorn yalnızca IPv4 dinler (502)
const PORTAL_API = process.env.PORTAL_API_URL ?? "http://127.0.0.1:8100"

export default defineConfig({
  plugins: [
    // Dosya tabanlı rotalar: src/routes → src/routeTree.gen.ts (üretilir, elle düzenlenmez)
    tanstackRouter({ target: "react", autoCodeSplitting: true }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    // Dizi biçimi: nesne anahtarı "cn" önekini de eşler ve "cn/config"'i bozardı. /^cn$/ yalnızca tam adı
    // yapılandırılmış cn'e (src/lib/utils.ts, createCn) çözer; vitest aynı resolve'u kullanır (DZ5 adım 0).
    alias: [
      { find: /^cn$/, replacement: resolve(import.meta.dirname, "./src/lib/utils.ts") },
      { find: "@", replacement: resolve(import.meta.dirname, "./src") },
    ],
  },
  server: {
    port: 5173,
    strictPort: true,
    // Portal ile API aynı kökenden görünür: CORS yok, oturum çerezi doğrudan çalışır.
    // Sunucuda aynı yönlendirmeyi ters proxy yapar (docs/08).
    proxy: {
      "/api": { target: PORTAL_API, changeOrigin: false, rewrite: (p) => p.replace(/^\/api/, "") },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
})
