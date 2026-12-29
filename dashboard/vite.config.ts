import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Served by the Masark API (app/core/dashboard.py), so the API is on the same origin (no CORS).
// `npm run dev` forwards /api to the API on this PC; set MASARK_API to use another one.
export default defineConfig(({ command }) => ({
  base: command === "build" ? "/dashboard/" : "/", // the pages themselves are at /teacher, /school and /owner
  plugins: [react()],
  server: { port: 5173, proxy: Object.fromEntries(["/api", "/stage"].map((k) => [k, process.env.MASARK_API ?? "http://localhost:8001"])) },
}));
