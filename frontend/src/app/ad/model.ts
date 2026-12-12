// An ad as the API returns it (GET /api/projects/<id>, backend services/projects.view) and the rules the
// wizard computes from it. Same rules as web/js/app.js: progress, prices, the script's cards.
import { PRICE } from "../shared/format";

export type St = "idle" | "running" | "done" | "error" | string;
export type Err = string | { code: string; params?: Record<string, unknown>; ref?: string } | "";

export type Line = {
  text: string; recording?: string; converted?: string; duration: number; rec_secs?: number;
  st?: St; err?: Err;
  gain?: { of: string; db: number };      // the dB the final video adds to this voice (measured for the preview)
};
export type Cast = { image?: string; from_actor?: number | null };
export type Scene = {
  id?: string;                            // the scene's id (decision 009): what was made follows it when it moves
  type: "talking" | "broll"; line: number | null;
  image_prompt: string; motion_prompt: string; overlay: string; duration: number;
  meaning?: string; emotion?: string; shot?: string; cue?: string; camera?: string; setting?: string;
  subtitles?: boolean; place?: number | null; cast?: Cast;
  image?: string; clip?: string; options?: string[]; st_image?: St; st_clip?: St; err?: Err;
  made_from?: { actor?: number | null; place?: number | string | null };
  face?: { of: string; band: [number, number] | null };   // where the face is in `of` (the clip, else the picture)
  outdated?: { picture: boolean; video: boolean; credits: number } | null;   // made before the scene changed (#49)
};
export type Sheet = { wardrobe?: string; place?: string; light?: string; ambience?: string };
export type Script = { actor_prompt: string; sheet?: Sheet; lines: Line[]; scenes: Scene[]; story?: string };
export type AdPlace = { image: string; description?: string; from_place?: number | null; name?: string };
// what the live preview plays besides the ad (backend services/preview.info)
export type PreviewInfo = {
  ambience: string; ambience_volume: number; music: string; music_volume: number;
  brand: string; logo: string; watermark: boolean;
};
export type Project = {
  id: string; name: string; brand: string; brand_id?: number; info: string; created: number;
  photos: string[]; voice_id: string; format?: string; quality?: string; hd_ok?: boolean;
  script: Script | null; script_st: St;
  actor: { image: string; st: St; err: Err; from_actor?: number | null };
  place?: { image: string; description?: string; from_place?: number | null };
  places?: AdPlace[];
  take?: string; take_new?: boolean; take_secs?: number;
  music: string; final: { video: string; st: St; err: Err; fresh?: boolean };
  captions?: boolean; end_card?: boolean; ambience?: boolean;
  busy: boolean;
  preview?: PreviewInfo;
};

export const STEP_KEYS = ["product", "script", "voice", "actor", "place", "scenes", "video"] as const;
export type StepKey = (typeof STEP_KEYS)[number];
export const STEP_TINT = ["sand", "lavender", "peach", "mint", "sky", "lavender", "rose"];
export const LAST_STEP = STEP_KEYS.length - 1;
// Script, Voice, Actors, Places and Scenes share one screen, the studio
export const STUDIO_KEYS: StepKey[] = ["script", "voice", "actor", "place", "scenes"];

export const adPlaces = (P: Project): AdPlace[] =>
  P.places || (P.place && P.place.image ? [{ image: P.place.image, description: P.place.description || "", from_place: P.place.from_place }] : []);

export function progress(P: Project) {
  const sc = P.script;
  const done = [
    P.photos.length > 0,
    !!sc,
    !!sc && sc.lines.length > 0 && sc.lines.every((l) => l.converted),
    !!P.actor.image,
    adPlaces(P).length > 0 || ((P.script && P.script.scenes) || []).some((s) => s.image),   // required (older ads made without one stay open)
    !!sc && sc.scenes.length > 0 && sc.scenes.every((s) => s.clip),
    !!P.final.video,
  ];
  const busy = [false, P.script_st === "running", !!sc && sc.lines.some((l) => l.st === "running"), P.actor.st === "running", false,
    !!sc && sc.scenes.some((s) => s.st_image === "running" || s.st_clip === "running"), P.final.st === "running"];
  return { done, busy, first: done.findIndex((d) => !d) };
}
// a step opens once the steps before it are done; Places is optional, so it never locks the steps after it
export const reachable = (P: Project, i: number) => progress(P).done.slice(0, i).every(Boolean);

// same rule as the server: per started 10 seconds of recording, at least the price of one
export const voicePrice = (secs?: number) => Math.max(PRICE().voice_line || 1, Math.ceil((secs || 0) / 10) * (PRICE().voice_line || 1));
export const quality = (P: Project | null, cfg: Record<string, any>) =>
  P && (P.quality === "standard" || P.quality === "hd") ? P.quality : cfg.quality || "hd";
// The same rule as the server (services/credits.py): talking clips by the second, product shots 5 or 10 s.
export function clipPrice(P: Project, cfg: Record<string, any>, j: number) {
  const s = P.script!.scenes[j], line = s.line !== null ? P.script!.lines[s.line] : null;
  const q = quality(P, cfg), c = cfg.credits || {}, p = (c.clip && c.clip[q]) || PRICE();
  if (s.type === "talking") {   // same rule as the server: a short line is billed as the model's minimum
    const secs = Math.max((line && line.duration) || 3, (c.talking_min && c.talking_min[q]) || c.talking_min_secs || 0);
    return Math.max(p.talking_per_sec, Math.ceil(secs * p.talking_per_sec));
  }
  const need = line && line.converted ? line.duration : s.duration;
  return need > 7.0 ? p.broll_10 : p.broll_5;
}

// ---- the script as cards: one per scene, with its words
export const SCENE_SECS = { talking: 12, broll: 10 };
export const secsOf = (txt: string) => Math.round((txt || "").trim().split(/\s+/).filter(Boolean).length / 2.6);
export type Card = { s: Scene; text: string };
export const cardsOf = (d: Script): Card[] =>
  (d.scenes || []).map((s) => ({ s: { ...s }, text: s.line != null && d.lines[s.line] ? d.lines[s.line].text : "" }));
// cards -> the script the server stores: one line per scene that has words, in the order of the scenes
export function fromCards(cards: Card[], draft: Script | null): Script {
  const lines: Line[] = [], scenes: Scene[] = [];
  for (const c of cards) {
    const s = { ...c.s };
    if (s.type === "talking" || c.text.trim()) { lines.push({ text: c.text } as Line); s.line = lines.length - 1; }
    else s.line = null;                                   // a silent product shot
    scenes.push(s);
  }
  return { actor_prompt: draft ? draft.actor_prompt || "" : "", sheet: draft ? draft.sheet || {} : {}, lines, scenes };
}
export const blankScene = (type: Scene["type"]): Scene => ({ type, line: null, image_prompt: "", motion_prompt: "", overlay: "", duration: 3, meaning: "", emotion: "", shot: "", cue: "", camera: "", setting: "", subtitles: true });
export const CAMERAS = ["", "static", "slow push-in", "slow pull-out", "slow orbit", "slow pan", "handheld", "tracking"];

/** A scene's length on the timeline, in seconds. */
export function sceneSecs(S: Scene[], L: Line[], j: number) {
  const x = S[j], l = x.line != null ? L[x.line] : null;
  return Math.max(1, Math.round((l && l.duration) || (l && l.text.trim() ? secsOf(l.text) : 0) || x.duration || 3));
}
export const placeIndex = (sc: Scene, n: number) => (Number.isInteger(sc.place) && (sc.place as number) < n ? (sc.place as number) : 0);

// A scene's picture made before the scene changed: the server compares what it was made from with the scene's
// layers (outdated, #49); older pictures still use the actor and place they were made with.
export function picOutdated(P: Project, sc: Scene) {
  if (sc && sc.image && sc.outdated?.picture) return true;
  const m = sc && sc.image && sc.made_from;
  if (!m) return false;
  const pls = adPlaces(P), here = pls[placeIndex(sc, pls.length)];
  const actor = (sc.cast && sc.cast.from_actor) || (P.actor && P.actor.from_actor) || null;
  const place = here ? here.from_place || here.image || null : null;
  return (m.actor ?? null) !== actor || (m.place ?? null) !== place;
}

export const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
