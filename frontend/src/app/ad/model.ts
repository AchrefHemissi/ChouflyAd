// An ad as the API returns it (GET /api/projects/<id>, backend services/projects.view) and the rules the
// editor computes from it: prices, the script's cards.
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
  note?: string;                          // what the forms don't say (from the chat): the prompts follow it
  image?: string; clip?: string; options?: string[]; st_image?: St; st_clip?: St; err?: Err;
  made_from?: { actor?: number | null; place?: number | string | null };
  face?: { of: string; band: [number, number] | null };   // where the face is in `of` (the clip, else the picture)
  check?: { fr: string; en: string; ar: string } | null;   // the product is wrong in its picture: what, in each language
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
  story?: string;                          // the ad's story (a few sentences, the AI's or the seller's)
  photos: string[]; voice_id: string; format?: string; quality?: string; length?: number; speech_lang?: string; hd_ok?: boolean;
  script: Script | null; script_st: St;
  actor: { image: string; st: St; err: Err; from_actor?: number | null };
  place?: { image: string; description?: string; from_place?: number | null; st?: St };
  places?: AdPlace[];
  take?: string; take_new?: boolean; take_secs?: number;
  music: string; final: { video: string; st: St; err: Err; fresh?: boolean };
  captions?: boolean; end_card?: boolean; ambience?: boolean;
  busy: boolean;
  preview?: PreviewInfo;
};

// The editor's cards (#50): the layer clicked on the timeline chooses the card in the Inspector. "product" is the
// whole ad's product (photos, what is sold and its price, the brand, the quality); the others are one scene's layer.
export const CARDS = ["product", "settings", "text", "action", "voice", "actor", "place", "video", "music"] as const;
export type CardKey = (typeof CARDS)[number];
export const isCard = (k: unknown): k is CardKey => CARDS.includes(k as CardKey);
// the cards that edit the scenes as a draft (saved when leaving them)
export const DRAFT_CARDS: CardKey[] = ["text", "action"];
// the words of the old steps' cards (title_*, intro_*), still used for these cards
export const CARD_TEXT: Record<CardKey, string> = { product: "product", settings: "settings", text: "script", action: "action", voice: "voice", actor: "actor", place: "place", video: "scenes", music: "music" };

/** Scenes come after the product: an ad needs at least one product photo first. */
export const hasProduct = (P: Project | null) => !!P && P.photos.length > 0;

export const adPlaces = (P: Project): AdPlace[] =>
  P.places || (P.place && P.place.image ? [{ image: P.place.image, description: P.place.description || "", from_place: P.place.from_place }] : []);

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

/** What "make every picture" and "make every clip" cost, by the server's rules (credits.waits_for_clip,
 *  anchor / shares_anchor): a product shot after a talking scene waits for that scene's video and starts from its
 *  end; a talking scene in the anchor's place shares its picture (free). Used by the Scenes card and Copilot. */
export function batchCosts(P: Project, cfg: Record<string, any>) {
  const S = (P.script && P.script.scenes) || [];
  const chain = cfg.chain_product_shots !== false;
  const waits = (j: number) => chain && j > 0 && S[j].type === "broll" && S[j - 1].type === "talking" && !S[j].image && !S[j - 1].clip;
  const A = Math.max(0, S.findIndex((s) => s.type === "talking"));
  const shares = (j: number) => S[j].type === "talking" && j !== A && !(S[j].image_prompt || "").trim();
  const nOpt = (cfg.credits && cfg.credits.image_options) || 1;
  const imgPrice = (j: number) => (shares(j) ? 0 : ((cfg.credits && cfg.credits.scene_image) || PRICE().image) * nOpt);
  const cp = (j: number) => clipPrice(P, cfg, j);
  const imgCost = S.reduce((n, s, j) => n + (!s.image && s.st_image !== "running" && !waits(j) ? imgPrice(j) : 0), 0);
  const clipCost = S.reduce((n, s, j) => n + (s.image && !s.clip && s.st_clip !== "running" ? cp(j) : waits(j) ? imgPrice(j) + cp(j) : 0), 0);
  return { waits, A, shares, nOpt, imgPrice, cp, imgCost, clipCost };
}

// ---- what Copilot offers to make: a button with its price, started by a tap
export type Offer = { action: "pictures" | "clips" } | { action: "picture" | "clip"; scene: number }
  | { action: "new_actor" | "new_place"; description?: string };
/** Where an offer is: still to press, being made, or done. One pressed (`used`) can be pressed again only if it
 *  failed, so nobody pays twice for it (#86). */
export function offerState(P: Project, cfg: Record<string, any>, o: Offer, used = false): "ready" | "running" | "done" {
  const S = (P.script && P.script.scenes) || [];
  const of = (st?: St) => (st === "running" ? "running" : used && st !== "error" ? "done" : "ready");
  if (o.action === "new_actor") return of(P.actor && P.actor.st);
  if (o.action === "new_place") return of(P.place && P.place.st);
  if ("scene" in o) { const s = S[o.scene - 1]; return s ? of(o.action === "picture" ? s.st_image : s.st_clip) : "done"; }
  const { waits } = batchCosts(P, cfg), clips = o.action === "clips";
  // a product shot's picture comes between two videos: making the videos isn't over while it is made
  if (S.some((s) => (clips && s.st_clip === "running") || s.st_image === "running")) return "running";
  return S.some((s, j) => (clips ? !s.clip : !s.image && !waits(j))) ? "ready" : "done";
}

/** The scenes a video is about to be made for from a picture with a warning: the seller is asked first. */
export const wrongPictures = (P: Project, js?: number[]) =>
  ((P.script && P.script.scenes) || []).map((s, j) => ({ s, j }))
    .filter(({ s, j }) => s.check && s.image && s.st_clip !== "running" && (js ? js.includes(j) : !s.clip)).map(({ j }) => j);
