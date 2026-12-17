// The frontend: one HTML entry per page, like the old web/ folder.
//   /              index.html    the public homepage (static HTML)
//   /terms         terms.html    (static HTML)
//   /privacy       privacy.html  (static HTML)
//   /login /signup /forgot-password /reset-password   auth.html (React)
//   /app, /app/... app.html      (React; the path after /app picks the screen)
//   /admin         admin.html    (React)
//
// `npm run dev` serves it on http://localhost:5173. The browser only talks to this address: requests for the
// API and the media files are passed on to the backend (BACKEND_URL, default http://127.0.0.1:8000), so the
// login cookie works as on one server. In production nginx does the same (deploy/nginx/nginx.conf).
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

// The page URLs (no .html), as the backend served them.
const PAGES: Record<string, string> = {
  "/terms": "/terms.html",
  "/privacy": "/privacy.html",
  "/login": "/auth.html",
  "/signup": "/auth.html",
  "/forgot-password": "/auth.html",
  "/reset-password": "/auth.html",
  "/app": "/app.html",
  "/admin": "/admin.html",
};

function pageUrls(): Plugin {
  const rewrite = (req: { url?: string }, _res: unknown, next: () => void) => {
    const [path, query] = (req.url || "").split("?");
    const page = PAGES[path.replace(/\/$/, "")] ?? (path.startsWith("/app/") ? "/app.html" : undefined);
    if (page) req.url = page + (query ? `?${query}` : "");
    next();
  };
  return {
    name: "chouflyad-page-urls",
    configureServer(server) { server.middlewares.use(rewrite); },          // npm run dev
    configurePreviewServer(server) { server.middlewares.use(rewrite); },   // npm run preview (the built files)
  };
}

const toBackend = { target: BACKEND, changeOrigin: false };

export default defineConfig({
  plugins: [react(), tailwindcss(), pageUrls()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // Remotion is only loaded when the live preview opens (React.lazy). Bundled with React from the start, so
  // the dev server never finds it late and serves a second copy of React (the "useContext of null" crash).
  optimizeDeps: { include: ["remotion", "@remotion/player"] },
  server: {
    port: 5173,
    strictPort: true,
    proxy: { "/api": toBackend, "/files": toBackend, "/healthz": toBackend },
  },
  preview: {
    port: 4173,
    proxy: { "/api": toBackend, "/files": toBackend, "/healthz": toBackend },
  },
  build: {
    rolldownOptions: {
      input: {
        index: "index.html",
        terms: "terms.html",
        privacy: "privacy.html",
        auth: "auth.html",
        app: "app.html",
        admin: "admin.html",
      },
    },
  },
});
