// What every screen of the app shares: who is logged in (ME), the server settings (CFG) and the
// list of ads in the sidebar. The old app kept these in global variables (web/js/app.js).
import { create } from "zustand";
import { api, postJSON } from "../lib/api";
import type { AdSummary, Config, Me } from "../lib/types";

type Session = {
  me: Me | null;
  cfg: Config | null;
  ads: AdSummary[];
};

export const useSession = create<Session>(() => ({ me: null, cfg: null, ads: [] }));

export async function loadUser() {
  const me = await api<Me>("/api/auth/me");   // 401 -> /login (in api())
  useSession.setState({ me });
  return me;
}

export async function loadConfig() {
  const cfg = await api<Config>("/api/config");
  useSession.setState({ cfg });
  return cfg;
}

/** Records a consent ("terms" or "voice") and keeps the updated account. */
export async function giveConsent(kind: "terms" | "voice") {
  const me = await postJSON<Me>("/api/account/consent", { kind });
  useSession.setState({ me });
  return me;
}

/** The sidebar's list of ads: pass the list when you already have it, else it is loaded. */
export async function refreshSide(list?: AdSummary[]) {
  if (!list) { try { list = await api<AdSummary[]>("/api/projects"); } catch (_) { return; } }
  useSession.setState({ ads: list });
}

export async function logout() {
  await fetch("/api/auth/logout", { method: "POST" });
  location.href = "/";
}
