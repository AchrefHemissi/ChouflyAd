// Moving between the app's screens. Every screen is a path under /app ("" is the list of ads):
// "settings", "actors/new", "brands/<id>", adPath(id, "voice") -> "ads/<id>/voice" (the editor's card).

/** The old steps' names in an address (before #50), as the editor's cards ("product", "voice", "video"… are cards' names too). */
export const OLD_STEPS: Record<string, string> = { ad: "product", script: "text", scenes: "video" };
const OLD_ORDER = ["product", "script", "voice", "actor", "place", "scenes", "video"];
export const cardOfPath = (part?: string) => (part ? OLD_STEPS[part] || part : null);

export const adPath = (id: string, card?: string | null) => `ads/${id}` + (card ? `/${card}` : "");

// Set by routes.tsx: the router imports the pages, which import this file.
let navigate: (to: string, opts?: { replace?: boolean }) => unknown = () => {};
export const setNavigate = (fn: typeof navigate) => { navigate = fn; };

/** Opens a screen: go("settings"), go(adPath(id, "voice")), go("") for the list of ads. */
export function go(to: string, replace = false) {
  navigate("/" + to, { replace });
}

/** The router's address of a screen, for <Link to={to("actors")}>. */
export const to = (screen: string) => "/" + screen;

/** The browser's address of a screen: /app/actors. */
export const href = (screen: string) => "/app" + (screen ? "/" + screen : "");

/** An old /app#<screen> address (from before the app used paths) as a screen, or null when there is none. */
export function fromOldHash(hash: string): string | null {
  const old = hash.replace(/^#\/?/, "").replace(/\/$/, "");
  if (!old) return null;
  const [first, n] = old.split("/");
  if (["settings", "actors", "places", "brands"].includes(first)) return old;
  return adPath(first, n ? cardOfPath(OLD_ORDER[+n - 1]) : null);
}
