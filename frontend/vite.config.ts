import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Dev-time proxy avoids browser CORS to the FastAPI backend.
      // "/analytics" and "/ai" also name real frontend page routes (see router.tsx),
      // so those two are scoped to require a sub-path (e.g. "/analytics/volatility")
      // — otherwise a direct load or hard-refresh of e.g. localhost:5173/analytics
      // would be forwarded to the backend, which has no bare "/analytics" route,
      // and the user would see a raw FastAPI 404 instead of the React page.
      "^/analytics/.+": "http://localhost:8000",
      "^/ai/.+": "http://localhost:8000",
      "/health": "http://localhost:8000",
      "/portfolio": "http://localhost:8000",
      "/market_data": "http://localhost:8000",
      "/model_portfolio": "http://localhost:8000",
      "/onboarding": "http://localhost:8000",
      "/docs": "http://localhost:8000",
      "/openapi.json": "http://localhost:8000",
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/tests/setupTests.ts"],
    globals: true,
  },
});
