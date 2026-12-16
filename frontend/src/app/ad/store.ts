// The ad being edited and what the editor does with it: the ad, the draft of its scenes, the card open in the
// Inspector, the chosen scene; opening, refreshing, polling, act, paid, leaveTo, saveScript, studioGo.
// One ad is open at a time.
import { flushSync } from "react-dom";
import { create } from "zustand";
import { api, post, putJSON, quiet } from "../../lib/api";
import { currentLang, t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { confirmBox } from "../confirm";
import { adPath, go, href } from "../nav";
import { refreshSide } from "../session";
import { grace } from "../shared/grace";
import { DRAFT_CARDS, clone, wrongPictures, type CardKey, type Project, type Script } from "./model";

type AdState = {
  P: Project | null;
  draft: Script | null;        // the script being edited on Script (saved when leaving it)
  dirty: boolean;              // the draft has changes not saved yet
  card: CardKey;               // the card in the Inspector: the layer clicked, or the whole ad
  sheet: boolean;              // on a phone: the card is slid up over the editor
  shut: boolean;               // the card's panel is closed (any layer opens it again)
  /** Goes up each time the old app drew the step again from scratch (renderAd): screens that keep
   *  what is typed in their fields start fresh from the draft then, as the old innerHTML did. */
  rev: number;
  open: number;                // the chosen scene, as remembered in sessionStorage (scene_open_<ad>)
  waves: number;               // a voice's shape was read: draw again
  waiting: string[];           // buttons waiting for the server (act)
  rec: { key: number | "take"; start: number } | null;   // recording
  flash: number[];             // scenes Copilot just changed: they glow a moment on the timeline
};

export const useAd = create<AdState>(() => ({
  P: null, draft: null, dirty: false, card: "product", sheet: false, shut: false, rev: 0, open: 0, waves: 0, waiting: [], rec: null, flash: [],
}));
const set = useAd.setState, get = useAd.getState;

export const render = () => set((s) => ({ rev: s.rev + 1 }));
let flashTimer = 0;
/** The scenes Copilot just changed glow on the timeline for a moment. */
export function flashScenes(js: number[]) {
  clearTimeout(flashTimer);
  set({ flash: [] });                                     // a glow already running starts again
  requestAnimationFrame(() => set({ flash: js }));
  flashTimer = window.setTimeout(() => set({ flash: [] }), 2400);
}
export const setP = (P: Project) => set({ P });

const session = {
  get: (k: string) => { try { return sessionStorage.getItem(k); } catch (_) { return null; } },
  set: (k: string, v: string) => { try { sessionStorage.setItem(k, v); } catch (_) { /* blocked */ } },
};

// ---- the recorder and the player, kept outside React like the old globals
export const REC: { recorder: MediaRecorder | null } = { recorder: null };
export const stopRecorder = () => { if (REC.recorder) REC.recorder.stop(); };

// ---- the scenes and the chosen one
/** The scenes the editor shows: the unsaved draft on the cards that edit it, the saved ones elsewhere. */
export function studioScenes(s: Pick<AdState, "P" | "draft" | "card"> = get()): Script {
  return (DRAFT_CARDS.includes(s.card) && s.draft ? s.draft : s.P && s.P.script) || { actor_prompt: "", lines: [], scenes: [] };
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
  flushSync(() => { setOpen(j); render(); });
  const seg = document.querySelector<HTMLElement>(`[data-seg="${j}"]`);
  const still = document.documentElement.dataset.motion === "off" || matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (seg) { seg.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest", inline: "nearest" }); if (focus) seg.focus({ preventScroll: true }); }
}

// ---- opening, refreshing and polling
let timer: ReturnType<typeof setTimeout> | undefined;
let opening = 0;

/** An ad opens on the card in its address; else on its scenes' clips, or on the whole ad while it has none. */
export async function openAd(id: string, want: CardKey | null) {
  stopRecorder();
  const mine = ++opening;
  const P = await api<Project>(`/api/projects/${id}`);
  if (mine !== opening) return;
  const card = want || (P.script && P.script.scenes.length ? "video" : "product");
  set((s) => ({ P, draft: P.script ? clone(P.script) : null, dirty: false, card, sheet: false, open: +(session.get("scene_open_" + P.id) || 0) || 0,
    rev: s.rev + 1 }));
  if (location.pathname !== href(adPath(P.id, card))) go(adPath(P.id, card), true);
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
  // a refresh does not draw the Ad card again (what is being typed stays), nor the scenes with changes, nor Voice while recording
  const keep = s.card === "product" || (DRAFT_CARDS.includes(s.card) && s.dirty) || (s.card === "voice" && !!REC.recorder);
  set({ P: fresh, draft, rev: keep ? s.rev : s.rev + 1 });
  poll(); refreshSide();
}

export function poll() { clearTimeout(timer); if (get().P?.busy) timer = setTimeout(quiet(refresh), 2500); }

/** The ad page is left: forget the ad, as the old app set P = null. */
export function closeAd() {
  clearTimeout(timer); opening++;
  stopRecorder();
  set({ P: null, draft: null, dirty: false, waiting: [], rec: null });
}

// ---- moving between cards
export function goHome() { stopRecorder(); go(""); }
/** Leaving the cards that edit the scenes saves their changes first, so every card works on the same scenes. */
export const mustSave = (from: CardKey, to: CardKey) => DRAFT_CARDS.includes(from) && !DRAFT_CARDS.includes(to) && get().dirty;
/** Opens a card (on a phone, slid up). */
export async function leaveTo(card: CardKey) {
  const s = get();
  set(narrowNow() ? { sheet: true, shut: false } : { shut: false });
  if (card === s.card || !s.P) return;
  if (mustSave(s.card, card) && !(await saveScript())) return;
  go(adPath(s.P.id, card));
}
/** No product photo yet: say so and open the Product card. Returns true when the ad has one. */
/** "Add product photos": the file picker opens right away, and the photos are added to the ad (wherever the button
 * is: the timeline, the chat). Resolves once they are added. */
export function pickProductPhotos(): Promise<void> {
  return new Promise((done) => {
    const P = get().P; if (!P) return done();
    const el = document.createElement("input");
    el.type = "file"; el.accept = "image/*"; el.multiple = true;
    el.onchange = quiet(async () => {
      if (!el.files || !el.files.length) return done();
      const fd = new FormData(); [...el.files].forEach((f) => fd.append("photos", f));
      try { setP(await api<Project>(`/api/projects/${P.id}/photos`, { method: "POST", body: fd })); render(); toast(t("photos_added")); }
      finally { done(); }
    });
    el.click();
  });
}
/** Opens the assistant's chat, ready to type (the chat is where the scenes are made). */
export const openChat = () => window.dispatchEvent(new Event("ad:chat"));

/** Before a video is paid: a picture where the product looks wrong asks first. `js`: these scenes, or all still to film. */
export async function okToFilm(js?: number[]): Promise<boolean> {
  const P = get().P;
  const bad = P ? wrongPictures(P, js) : [];
  if (!P || !bad.length) return true;
  const what = bad.map((j) => `${t("scene_n", { n: j + 1 })} : ${P.script!.scenes[j].check![currentLang() as "fr" | "en" | "ar"]}`).join(" ");
  if (!(await confirmBox(t("check_q"), what, t("check_ok")))) return false;
  for (const j of bad) await post(`/api/projects/${P.id}/scenes/${j}/keep`);
  return true;
}
export function needProduct() {
  const P = get().P;
  if (P && P.photos.length) return true;
  toast(t("need_product_first"));
  leaveTo("product");
  return false;
}
/** A layer of scene j was clicked: that scene, that layer's card. */
export function openLayer(card: CardKey, j: number) {
  const S = studioScenes().scenes;
  if (j >= 0 && j < S.length && j !== studioCur(S.length)) studioGo(j);
  leaveTo(card);
}
const narrowNow = () => typeof innerWidth === "number" && innerWidth < 760;

export async function saveScript() {
  const { P, draft } = get();
  if (!P || !draft) return false;
  const sh = draft.sheet || {};
  const clean = { actor_prompt: draft.actor_prompt, story: draft.story, sheet: { wardrobe: sh.wardrobe || "", place: sh.place || "", light: sh.light || "", ambience: sh.ambience || "" },
    lines: draft.lines.map((l) => ({ text: l.text })),
    scenes: draft.scenes.map((s) => ({ id: s.id, type: s.type, line: s.line, image_prompt: s.image_prompt, motion_prompt: s.motion_prompt, overlay: s.overlay, duration: s.duration,
      meaning: s.meaning || "", emotion: s.emotion || "", shot: s.shot || "", cue: s.cue || "", camera: s.camera || "", setting: s.setting || "", note: s.note || "", subtitles: s.subtitles !== false,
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
