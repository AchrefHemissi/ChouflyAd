// Moving between the app's screens. Every screen is a path under /app ("" is the list of ads):
// "settings", "actors/new", "brands/<id>", adPath(id, step) -> "ads/<id>/voice".

/** The steps of an ad as they read in its address, in order. */
export const STEPS = ["product", "script", "voice", "actor", "place", "scenes", "video"] as const;

export const adPath = (id: string, step?: number | null) => `ads/${id}` + (step != null && STEPS[step] ? `/${STEPS[step]}` : "");

// Set by routes.tsx: the router imports the pages, which import this file.
let navigate: (to: string, opts?: { replace?: boolean }) => unknown = () => {};
export const setNavigate = (fn: typeof navigate) => { navigate = fn; };

/** Opens a screen: go("settings"), go(adPath(id, 2)), go("") for the list of ads. */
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
  return adPath(first, n ? +n - 1 : null);
}
