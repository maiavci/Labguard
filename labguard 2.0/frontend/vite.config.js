import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Arayüz 3131'de çalışır; /api istekleri backend'e (8000) aktarılır.
// Böylece tarayıcı her şeyi aynı adresten ister ve backend'de ayar gerekmez.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3131,
    strictPort: true,
    proxy: {
      // xfwd: backend gerçek istemci IP'sini görsün; yoksa giriş kilidi herkesi etkiler.
      "/api": { target: "http://localhost:8000", xfwd: true },
    },
  },
});
