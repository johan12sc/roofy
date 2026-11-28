import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Tauri ouvre la fenêtre sur ce port pendant le développement (voir src-tauri/tauri.conf.json)
export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: { port: 1420, strictPort: true },
  build: { target: "es2022" },
});
