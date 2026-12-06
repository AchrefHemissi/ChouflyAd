// /app: the logged-in app. Same start as boot() in web/js/app.js: who is logged in (401 -> /login),
// the terms question when needed, the server settings, then the screen for the URL.
import "../styles/base.css";
import "../styles/root.css";
import "../styles/app.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import { router } from "./routes";
import { loadConfig, loadUser } from "./session";

function App() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    (async () => {
      await loadUser();
      await loadConfig();
      setReady(true);
    })().catch(() => { /* the error is already shown (toast) or the page is moving to /login */ });
  }, []);
  return ready ? <RouterProvider router={router} /> : null;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
