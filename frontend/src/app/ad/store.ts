// The ad being edited and what the wizard does with it (web/js/app.js: P, draft, dirty, step, openAd,
// refresh, poll, act, paid, leaveTo, saveScript, studioGo). One ad is open at a time, like the old globals.
import { flushSync } from "react-dom";
import { create } from "zustand";
import { api, putJSON, quiet } from "../../lib/api";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { adPath, go, href } from "../nav";
import { refreshSide } from "../session";
import { grace } from "../shared/grace";
import { LAST_STEP, STEP_KEYS, clone, progress, reachable, type Project, type Script } from "./model";

type AdState = {
  P: Project | null;
  draft: Script | null;        // the script being edited on Script (saved when leaving it)
  dirty: boolean;              // the draft has changes not saved yet
  step: number;
  /** Goes up each time the old app drew the step again from scratch (renderAd): screens that keep
   *  what is typed in their fields start fresh from the draft then, as the old innerHTML did. */
  rev: number;
  open: number;                // the chosen scene, as remembered in sessionStorage (scene_open_<ad>)
  stageView: "auto" | "img" | "clip";
  play: { j: number | null } | null;   // playing the ad from the timeline
  finalCta: boolean;           // "Make the video" in the top bar, as the studio last drew it
  waves: number;               // a voice's shape was read: draw again
  waiting: string[];           // buttons waiting for the server (act)
  rec: { key: number | "take"; start: number } | null;   // recording
};

export const useAd = create<AdState>(() => ({
  P: null, draft: null, dirty: false, step: 0, rev: 0, open: 0, stageView: "auto", play: null,
  finalCta: false, waves: 0, waiting: [], rec: null,
}));
const set = useAd.setState, get = useAd.getState;

export const render = () => set((s) => ({ rev: s.rev + 1 }));
export const setP = (P: Project) => set({ P });
export const stepKey = () => STEP_KEYS[get().step];

const session = {
  get: (k: string) => { try { return sessionStorage.getItem(k); } catch (_) { return null; } },
  set: (k: string, v: string) => { try { sessionStorage.setItem(k, v); } catch (_) { /* blocked */ } },
};

// ---- the recorder and the player, kept outside React like the old globals
export const REC: { recorder: MediaRecorder | null } = { recorder: null };
export const stopRecorder = () => { if (REC.recorder) REC.recorder.stop(); };

type Play = { j: number | null; timer?: ReturnType<typeof setTimeout>; audio?: HTMLAudioElement | null; video?: HTMLVideoElement | null };
export const PLAY: { now: Play | null } = { now: null };
export function stopPlay() {
  const p = PLAY.now;
  if (!p) return;
  clearTimeout(p.timer);
  if (p.audio) p.audio.pause();
  if (p.video) { p.video.onended = null; p.video.pause(); }
  PLAY.now = null;
  set({ play: null });
}

// ---- the scenes and the chosen one
/** The scenes the studio shows: the unsaved draft while on Script, the saved ones elsewhere. */
export function studioScenes(s: Pick<AdState, "P" | "draft" | "step"> = get()): Script {
  return (STEP_KEYS[s.step] === "script" && s.draft ? s.draft : s.P && s.P.script) || { actor_prompt: "", lines: [], scenes: [] };
}
export const clampCur = (open: number, n: number) => Math.min(Math.max(0, open), Math.max(0, n - 1));
export const studioCur = (n: number) => clampCur(get().open, n);
export function setOpen(j: number) {
  const P = get().P; if (!P) return;
  session.set("scene_open_" + P.id, String(j));
  set({ open: j });
}
export function studioGo(j: number, focus?: boolean) {
  const S = studioScenes().scenes;
  if (j < 0 || j >= S.length || j === studioCur(S.length)) return;
  flushSync(() => { set({ stageView: "auto" }); setOpen(j); render(); });
  const seg = document.querySelector<HTMLElement>(`[data-seg="${j}"]`);
  const still = document.documentElement.dataset.motion === "off" || matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (seg) { seg.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest", inline: "nearest" }); if (focus) seg.focus({ preventScroll: true }); }
}

// ---- opening, refreshing and polling
let timer: ReturnType<typeof setTimeout> | undefined;
let opening = 0;

export async function openAd(id: string, n: number | null) {
  stopRecorder();
  const mine = ++opening;
  const P = await api<Project>(`/api/projects/${id}`);
  if (mine !== opening) return;
  const { first } = progress(P);
  const last = first === -1 ? LAST_STEP : first;
  let step = n ?? last;
  if (step < 0 || step > LAST_STEP || !reachable(P, step)) step = last;
  set((s) => ({ P, draft: P.script ? clone(P.script) : null, dirty: false, step, open: +(session.get("scene_open_" + P.id) || 0) || 0,
    finalCta: false, rev: s.rev + 1 }));
  if (location.pathname !== href(adPath(P.id, step))) go(adPath(P.id, step), true);
  poll(); refreshSide();
}

export async function refresh() {
  const s0 = get();
  if (!s0.P) return;
  const pid = s0.P.id, wasScript = s0.P.script_st === "running";
  const fresh = await api<Project>(`/api/projects/${pid}`);
  const s = get();
  if (!s.P || s.P.id !== pid) return;
  const draft = (wasScript && fresh.script_st !== "running") || !s.dirty ? (fresh.script ? clone(fresh.script) : null) : s.draft;
  // a refresh does not draw Product again (what is being typed stays), nor Script with changes, nor Voice while recording
  const keep = s.step === 0 || (s.step === 1 && s.dirty) || (s.step === 2 && !!REC.recorder);
  set({ P: fresh, draft, rev: keep ? s.rev : s.rev + 1 });
  poll(); refreshSide();
}

export function poll() { clearTimeout(timer); if (get().P?.busy) timer = setTimeout(quiet(refresh), 2500); }

/** The ad page is left: forget the ad, as the old app set P = null. */
export function closeAd() {
  clearTimeout(timer); opening++;
  stopRecorder(); stopPlay();
  set({ P: null, draft: null, dirty: false, waiting: [], rec: null });
}

// ---- moving between steps
export function goStep(i: number) { stopPlay(); const P = get().P; if (P) go(adPath(P.id, i)); }
export function goHome() { stopPlay(); stopRecorder(); go(""); }
// leaving Script with unsaved changes saves them first, so every tool works on the same scenes
export async function leaveTo(i: number) {
  const s = get();
  if (i === s.step) return;
  if (STEP_KEYS[s.step] === "script" && s.dirty && !(await saveScript())) return;
  goStep(i);
}

export async function saveScript() {
  const { P, draft } = get();
  if (!P || !draft) return false;
  const sh = draft.sheet || {};
  const clean = { actor_prompt: draft.actor_prompt, story: draft.story, sheet: { wardrobe: sh.wardrobe || "", place: sh.place || "", light: sh.light || "", ambience: sh.ambience || "" },
    lines: draft.lines.map((l) => ({ text: l.text })),
    scenes: draft.scenes.map((s) => ({ id: s.id, type: s.type, line: s.line, image_prompt: s.image_prompt, motion_prompt: s.motion_prompt, overlay: s.overlay, duration: s.duration,
      meaning: s.meaning || "", emotion: s.emotion || "", shot: s.shot || "", cue: s.cue || "", camera: s.camera || "", setting: s.setting || "", subtitles: s.subtitles !== false,
      place: Number.isInteger(s.place) && (s.place as number) > 0 ? s.place : null })) };
  try {
    const saved = await putJSON<Project>(`/api/projects/${P.id}/script`, clean);
    set({ P: saved, draft: clone(saved.script!), dirty: false }); toast(t("script_saved")); return true;
  } catch (_) { return false; }
}

// ---- action buttons
// act: the button is greyed out from the click until the server answers; the next draw keeps it greyed
// while the job runs. A second click meanwhile does nothing. Then the ad is loaded again.
const waiting = (key: string, on: boolean) => set((s) => ({ waiting: on ? [...s.waiting, key] : s.waiting.filter((k) => k !== key) }));
export const act = (key: string | null, fn: () => Promise<unknown>) => quiet(async () => {
  if (key && get().waiting.includes(key)) return;
  if (key) waiting(key, true);
  try { await fn(); } finally {
    if (key) waiting(key, false);
    await refresh();
  }
});
// paid: act after the time to cancel (a click on the button meanwhile drops it)
export const paid = (key: string, fn: () => Promise<unknown>) => () => {
  if (get().waiting.includes(key)) return;
  grace(key, async () => { act(key, fn)(); }).catch(() => {});
};
