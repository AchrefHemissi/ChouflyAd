// The actors the person can pick (their own and the shared ones), kept while the app is open, as ACTORS in
// web/js/app.js. Anything that changes an actor drops the copy so the next screen loads it again.
import { api } from "../../lib/api";
import type { CastItem } from "./cast";

let ACTORS: CastItem[] | null = null;

export async function loadActors(force = false): Promise<CastItem[]> {
  if (!ACTORS || force) { try { ACTORS = await api<CastItem[]>("/api/actors"); } catch (_) { ACTORS = []; } }
  return ACTORS;
}
export const setActors = (list: CastItem[] | null) => { ACTORS = list; };
/** The list as it is now, without loading it (null: not loaded, or dropped since). */
export const peekActors = () => ACTORS;
