// Remotion trial (#20): today's ad (as the API returns it) -> what the live preview plays. The same rules as
// the final video (backend services/assemble.py): each scene lasts its voice plus a short breath, a price
// label appears on its word, subtitles are short pieces timed by their length, then the end card.
// Not ported (yet): the label and subtitles moving away from the face, the logo on the end card, the music
// and the place sound, the trial watermark.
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
  video: string; image: string; voice: string; talking: boolean;
  frames: number; clipFrames: number;          // clipFrames: 0 when unknown or no clip
  overlay: string; overlayAt: number; captions: Caption[];
};
export type PEnd = { still: string; brand: string; offer: string; cta: string; frames: number; fade: number };
export type PAd = { scenes: PScene[]; end: PEnd | null };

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
  if (!sc) return { scenes: [], end: null };
  const caps = subtitles && P.captions !== false;
  const scenes: PScene[] = sc.scenes.map((s) => {
    const line = s.line != null ? sc.lines[s.line] : null;
    const fromTake = !!line && (line.recording || "").includes("_rec_take");
    const secs = line && line.converted ? line.duration + (fromTake ? 0 : VOICE_BLOCK_GAP) : Number(s.duration) || 3;
    const n = frames(secs);
    const text = line ? line.text : "";
    return {
      video: s.clip ? file(s.clip) : "", image: s.image ? file(s.image) : "", voice: line && line.converted ? file(line.converted) : "",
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
    const last = sc.scenes[sc.scenes.length - 1];
    end = {
      still: last.image ? file(last.image) : "", brand: P.brand || "",
      cta: [...shown].reverse().find((o) => !/\d/.test(o)) || END_CARD_CTA,
      offer: [...shown].reverse().find((o) => /\d/.test(o)) || "",
      frames: frames(END_CARD_SECS), fade: frames(END_FADE),
    };
  }
  return { scenes, end };
}

/** The whole ad's length in frames: the scenes, then the end card (which fades in over the last scene). */
export const totalFrames = (ad: PAd) =>
  Math.max(1, ad.scenes.reduce((n, s) => n + s.frames, 0) + (ad.end ? ad.end.frames : 0));
