// The frontend: one HTML entry per page (app, and later auth, admin…), like the old web/ folder.
//
// `npm run dev` serves it on http://localhost:5173. The browser only talks to this address: requests for the
// API, the media files and the pages not ported to React yet are passed on to the backend (BACKEND_URL,
// default http://127.0.0.1:8000), so the login cookie works as on one server. In production nginx does the same.
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

// The page URLs (no .html), as the backend served them: /app -> app.html
const PAGES: Record<string, string> = {
  "/app": "/app.html",
};

function pageUrls(): Plugin {
  return {
    name: "chouflyad-page-urls",
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        const [path, query] = (req.url || "").split("?");
        const page = PAGES[path.replace(/\/$/, "") || "/"];
        if (page) req.url = page + (query ? `?${query}` : "");
        next();
      });
    },
  };
}

const toBackend = { target: BACKEND, changeOrigin: false };

export default defineConfig({
  plugins: [react(), pageUrls()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": toBackend,
      "/files": toBackend,
      "/healthz": toBackend,
      // Pages still served by the backend until they are ported (and the files they load).
      "^/(login|signup|admin|terms|privacy)?$": toBackend,
      "/static": toBackend,
    },
  },
  build: {
    rolldownOptions: {
      input: { app: "app.html" },
    },
  },
});
