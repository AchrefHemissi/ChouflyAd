// Remotion trial (#20): today's ad (as the API returns it) -> what the live preview plays. The same rules as
// the final video (backend services/assemble.py): each scene lasts its voice plus a short breath, a price
// label appears on its word, subtitles are short pieces timed by their length, then the end card.
// The label and the subtitles keep off the face as on the server (places()), with the face band the server
// measured (preview.prepare); each voice gets the server's loudness gain; the place sound and the music play
// under the voice at the server's volumes; the end card shows the brand's logo; trial ads show the watermark.
import type { Project } from "../model";

export const FPS = 30;
export const W = 1080;
export const H = 1920;
const VOICE_BLOCK_GAP = 0.12;       // config.VOICE_BLOCK_GAP
const END_CARD_SECS = 1.0;          // config.END_CARD_SECS
const END_FADE = 0.35;              // the one soft transition: into the end card
const END_CARD_CTA = "Commandi tawa";

export type Caption = { text: string; from: number; to: number };   // frames, from the scene's start
export type PScene = {
  video: string; image: string; voice: string; volume: number; talking: boolean;
  frames: number; clipFrames: number;          // clipFrames: 0 when unknown or no clip
  overlay: string; overlayAt: number; captions: Caption[];
  labelY: number; captionY: number;            // fractions of the frame's height (assemble.places)
};
export type PEnd = { brand: string; logo: string; offer: string; cta: string; frames: number; fade: number };
export type PBed = { src: string; volume: number; fadeIn: number };   // a sound under the whole ad
export type PAd = { scenes: PScene[]; end: PEnd | null; beds: PBed[]; watermark: boolean };

// ---- where the label (a price) and the subtitles go: assemble.places(), the same numbers
const LABEL_H = 0.075, CAPTION_H = 0.05, CAPTION_Y = 0.70, CAPTION_LOW = 0.78, TOP_SAFE = 0.07, BOTTOM_SAFE = 0.84, GAP = 0.015;
const clear = (y: number, h: number, busy: [number, number][]) =>
  y >= TOP_SAFE && y + h <= BOTTOM_SAFE && busy.every(([a, b]) => y + h + GAP <= a || y >= b + GAP);
const r3 = (x: number) => Math.round(x * 1000) / 1000;

/** (label top, subtitle top): never on the face, never on each other, never under the app's own buttons. */
export function places(band: [number, number] | null, talking: boolean): [number, number] {
  if (!band && talking) band = [0.08, 0.32];        // no face found in a talking scene: the usual place
  const face: [number, number][] = band ? [band] : [];
  const caption = [CAPTION_Y, CAPTION_LOW].find((y) => clear(y, CAPTION_H, face)) ?? CAPTION_LOW;
  const busy: [number, number][] = [...face, [caption, caption + CAPTION_H]];
  const spots = [0.10];
  if (band) spots.push(band[1] + GAP * 2, band[0] - LABEL_H - GAP * 2);
  spots.push(caption - LABEL_H - GAP * 2);
  for (const y of spots) if (clear(y, LABEL_H, busy)) return [r3(y), caption];
  return [clear(0.10, LABEL_H, [[caption, caption + CAPTION_H]]) ? 0.10 : r3(TOP_SAFE), caption];
}

const frames = (secs: number) => Math.ceil(secs * FPS - 1e-6);

/** assemble.caption_chunks: a line cut into short subtitles, each shown for its share of the letters. */
export function captionChunks(text: string, secs: number, maxWords = 4, maxChars = 21): [string, number, number][] {
  const words: string[] = [];
  for (const w of text.split(/\s+/).filter(Boolean)) {      // a price stays in one piece: "49 DT"
    if (words.length && /^(dt|tnd|dinars?|د\.?ت|دينار)[.,!?]*$/i.test(w) && /^\d+([.,]\d+)?$/.test(words[words.length - 1])) words[words.length - 1] += ` ${w}`;
    else words.push(w);
  }
  const chunks: string[] = [];
  let cur: string[] = [];
  for (const w of words) {
    const ends = ".!?؟,،:;".includes(w.slice(-1));
    if (cur.length && (cur.length >= maxWords + (ends ? 1 : 0) || [...cur, w].join(" ").length > maxChars + (ends ? 8 : 0))) {
      chunks.push(cur.join(" ")); cur = [];
    }
    cur.push(w);
    if (ends && cur.length >= 2) { chunks.push(cur.join(" ")); cur = []; }
  }
  if (cur.length) chunks.push(cur.join(" "));
  const total = chunks.reduce((n, c) => n + c.length, 0) || 1;
  let t = 0;
  const out: [string, number, number][] = [];
  for (const c of chunks) {
    const dur = (secs * c.length) / total;
    out.push([c.replace(/^[ ,،.;:]+|[ ,،.;:]+$/g, ""), t, t + dur]);
    t += dur;
  }
  return out.filter((c) => c[0]);
}

/** assemble.cue_time: when the word `cue` is said, so a price label appears on the price. */
export function cueTime(text: string, cue: string, secs: number): number {
  const c = (cue || "").trim().toLowerCase();
  const at = c ? (text || "").toLowerCase().indexOf(c) : -1;
  if (at <= 0) return 0;
  return Math.min(secs * 0.8, (secs * at) / Math.max(1, text.length));
}

/** The ad, ready to play. `file` turns a stored path into a URL; `clipSecs` gives each clip's real length. */
export function fromAd(P: Project, file: (rel?: string | null) => string, subtitles: boolean,
                       clipSecs: Record<string, number> = {}): PAd {
  const sc = P.script;
  if (!sc) return { scenes: [], end: null, beds: [], watermark: false };
  const caps = subtitles && P.captions !== false;
  const info = P.preview;
  // the voices' gains as the server applies them; a browser can't play louder than the file, so everything is
  // lowered by the biggest boost: the balance between voices, music and place sound stays the same
  const gains = sc.lines.map((l) => (l.gain && l.gain.of === l.converted ? l.gain.db : 0));
  const top = Math.max(0, ...gains);
  const vol = (db: number) => Math.pow(10, (db - top) / 20);
  const scenes: PScene[] = sc.scenes.map((s) => {
    const line = s.line != null ? sc.lines[s.line] : null;
    const fromTake = !!line && (line.recording || "").includes("_rec_take");
    const secs = line && line.converted ? line.duration + (fromTake ? 0 : VOICE_BLOCK_GAP) : Number(s.duration) || 3;
    const n = frames(secs);
    const text = line ? line.text : "";
    const shown = s.clip || s.image;
    const band = s.face && s.face.of === shown ? s.face.band : null;
    const [labelY, captionY] = places(band, s.type === "talking");
    return {
      video: s.clip ? file(s.clip) : "", image: s.image ? file(s.image) : "", voice: line && line.converted ? file(line.converted) : "",
      volume: s.line != null ? vol(gains[s.line] || 0) : 1, labelY, captionY,
      talking: s.type === "talking", frames: n,
      clipFrames: s.clip && clipSecs[s.clip] ? Math.max(1, Math.floor(clipSecs[s.clip] * FPS)) : 0,
      overlay: (s.overlay || "").trim(), overlayAt: Math.round(cueTime(text, s.cue || "", secs) * FPS),
      captions: caps && s.subtitles !== false && text.trim()
        ? captionChunks(text, secs).map(([t, a, b]) => ({ text: t, from: Math.round(a * FPS), to: Math.round(b * FPS) })) : [],
    };
  });
  let end: PEnd | null = null;
  if (P.end_card !== false && scenes.length) {
    const shown = sc.scenes.map((s) => (s.overlay || "").trim()).filter(Boolean);
    end = {
      brand: (info && info.brand) || P.brand || "", logo: (info && info.logo) || "",
      cta: [...shown].reverse().find((o) => !/\d/.test(o)) || END_CARD_CTA,
      offer: [...shown].reverse().find((o) => /\d/.test(o)) || "",
      frames: frames(END_CARD_SECS), fade: frames(END_FADE),
    };
  }
  const beds: PBed[] = [];
  if (info && info.music) beds.push({ src: info.music, volume: info.music_volume * vol(0), fadeIn: 0 });
  if (info && info.ambience) beds.push({ src: info.ambience, volume: info.ambience_volume * vol(0), fadeIn: Math.round(0.4 * FPS) });
  return { scenes, end, beds, watermark: !!(info && info.watermark) };
}

/** The whole ad's length in frames: the scenes, then the end card (which fades in over the last frame). */
export const totalFrames = (ad: PAd) =>
  Math.max(1, ad.scenes.reduce((n, s) => n + s.frames, 0) + (ad.end ? ad.end.frames : 0));
