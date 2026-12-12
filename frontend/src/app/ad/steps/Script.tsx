// 2 · Script = the scenes (web/js/app.js: renderScript). The person pastes their text, the AI plans it into
// scenes (said to the camera, or a product shot with the voice over it) with the words of each. The person
// then shapes the flow: words, type, order, split, merge, add, delete. How each scene is directed stays hidden
// from customers; admins see it to tune it.
//
// Like the old page, the cards are drawn from the draft as it was when the step was last drawn (useAd.rev):
// typing changes the draft (and the studio and the footer follow), the card itself is drawn again only after
// a change of type, order, a split, a merge, a new or deleted scene.
import { Fragment, useEffect, useLayoutEffect, useRef } from "react";
import { api, putJSON, quiet } from "../../../lib/api";
import { currentLang, t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { confirmBox } from "../../confirm";
import { adPath, go } from "../../nav";
import { PRICE, cr } from "../../shared/format";
import { FieldErr, useNeed } from "../../shared/forms";
import { openSheet } from "../dialogs";
import { CAMERAS, SCENE_SECS, blankScene, hasProduct, cardsOf, fromCards, secsOf, type Card, type Line, type Project, type Scene, type Script as ScriptT, type Sheet } from "../model";
import { leaveTo, needProduct, paid, render, setOpen, setP, useAd } from "../store";
import { focusSayLater, takeFocusSay } from "../Studio";
import { ActBtn, AdBar, useView } from "../ui";

const EMPTY: ScriptT = { actor_prompt: "", lines: [], scenes: [] };
const draftNow = () => useAd.getState().draft || EMPTY;
const FORMATS = ["auto", "try_on", "review", "unboxing", "offer"];
const AMBIENCES = ["", "street", "market", "shop", "cafe", "gym", "home", "beach", "none"];

// every change goes through the cards, then back into the draft
function commit(cards: Card[], again = true) {
  useAd.setState({ draft: fromCards(cards, useAd.getState().draft), dirty: true });
  if (again) render();          // drawn again; otherwise only the studio and the footer follow
}
const pick = (j: number) => setOpen(Math.max(0, j));
let focusPaste = false;

/** "New script", in the top bar: after a yes, the Text card opens on an empty script (pasting a text). */
export async function newScript() {
  if (!needProduct()) return;
  if (!(await confirmBox(t("new_script_q"), t("new_script_text"), t("new_script_ok")))) return;
  const { P, card } = useAd.getState();
  if (!P) return;
  useAd.setState({ draft: { actor_prompt: draftNow().actor_prompt || "", lines: [], scenes: [] }, dirty: true, shut: false, card: "text" });
  if (card !== "text") go(adPath(P.id, "text"));
  focusPaste = true; render();
}

export function Script() {
  const { P, studio, me } = useView();
  const rev = useAd((s) => s.rev);
  const open = useAd((s) => s.open);
  // the step is drawn again after rev goes up, and when the screen turns into the studio or back
  const snap = useRef<{ rev: number; studio: boolean; d: ScriptT; open: number } | null>(null);
  if (!snap.current || snap.current.rev !== rev || snap.current.studio !== studio) snap.current = { rev, studio, d: draftNow(), open };
  const d = snap.current.d;
  const cards = cardsOf(d);
  // the hints follow the words as they are typed (the fields themselves keep the drawing's first values)
  const now = cardsOf(useAd((s) => s.draft) || EMPTY);
  const words = (j: number) => (now[j] || cards[j]).text;
  const cur = Math.min(Math.max(0, snap.current.open), Math.max(0, cards.length - 1));
  const has = cards.length > 0;
  const admin = !!(me && me.is_admin);
  const fmt = P.format || "auto";
  const need = useNeed();
  const cursor = useRef<Record<number, number>>({});

  useEffect(() => { need.reset(); cursor.current = {}; }, [rev, studio]);   // a fresh drawing has no field messages
  useLayoutEffect(() => {
    const j = takeFocusSay();
    if (j !== null) (document.querySelector(`[data-say='${j}']`) as HTMLElement | null)?.focus();
    if (focusPaste) { focusPaste = false; document.getElementById("pasteText")?.focus(); }
  }, [rev, studio]);

  // the live cards: what the handlers change
  const live = () => cardsOf(draftNow());
  const setText = (j: number, v: string) => { const c = live(); c[j].text = v; commit(c, false); };
  const setField = (j: number, f: keyof Scene, v: unknown) => { const c = live(); (c[j].s as Record<string, unknown>)[f] = v; commit(c, false); };

  const setFormat = (f: string) => quiet(async () => {
    if (f === (P.format || "auto")) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { format: f }));
  });
  const plan = paid("#planText", async () => {
    if (!needProduct()) return;
    const paste = document.getElementById("pasteText") as HTMLTextAreaElement | null;
    if (!paste || !paste.value.trim()) { need.set("pasteText", t("need_script_text")); return; }
    toast(t("plan_wait"));
    const sc = await api<{ lines: Line[]; scenes: Scene[]; seconds: number; sheet?: Sheet; story?: string }>(`/api/projects/${P.id}/script/plan`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: paste.value, lang: currentLang() }) });
    // the plan's directions are in the seller's language; its sheet and story are saved with the scenes
    useAd.setState({ draft: { actor_prompt: draftNow().actor_prompt || "", sheet: sc.sheet, story: sc.story, lines: sc.lines, scenes: sc.scenes }, dirty: true });
    pick(0); render();
    toast(t("plan_done", { n: sc.scenes.length, s: Math.round(sc.seconds) }));
  });
  const setType = (j: number, v: Scene["type"]) => {
    const c = live(); if (c[j].s.type === v) return;
    c[j].s.type = v; c[j].s.image_prompt = ""; c[j].s.motion_prompt = ""; c[j].s.shot = "";   // a new kind of shot: our defaults
    commit(c);
  };
  const remove = (j: number) => { const c = live(); c.splice(j, 1); pick(Math.min(j, c.length - 1)); commit(c); };
  const add = (type: Scene["type"]) => { const c = live(); c.push({ s: blankScene(type), text: "" }); pick(c.length - 1); focusSayLater(c.length - 1); commit(c); };
  // split where the cursor is (or at the sentence nearest the middle), merge with the next scene
  const split = (j: number) => {
    const c = live(), card = c[j], txt = card.text;
    let at = cursor.current[j] ?? -1;
    if (!(at > 0 && at < txt.length)) {
      const marks = [...txt.matchAll(/[.!?؟,،;:]\s/g)].map((m) => m.index! + 1);
      const spaces = [...txt.matchAll(/\s/g)].map((m) => m.index!);
      const pool = marks.length ? marks : spaces;
      at = pool.reduce((best, k) => (Math.abs(k - txt.length / 2) < Math.abs(best - txt.length / 2) ? k : best), pool[0] || 0);
    }
    const a = txt.slice(0, at).trim().replace(/[\s,،;:]+$/, ""), z = txt.slice(at).trim();
    if (!a || !z) return;
    const second = { ...card.s, image_prompt: "", overlay: "", cue: "" };
    if (card.s.cue && z.toLowerCase().includes(card.s.cue.toLowerCase())) { second.overlay = card.s.overlay; second.cue = card.s.cue; card.s.overlay = ""; card.s.cue = ""; }
    card.text = a; c.splice(j + 1, 0, { s: second, text: z }); commit(c);
  };
  const merge = (j: number) => {
    const c = live(), a = c[j], n = c[j + 1];
    a.text = [a.text.trim(), n.text.trim()].filter(Boolean).join(" ");
    if (!a.s.overlay && n.s.overlay) { a.s.overlay = n.s.overlay; a.s.cue = n.s.cue; }
    c.splice(j + 1, 1); commit(c);
  };

  // two to-the-camera scenes in a row that fit in one clip: suggest making them one (one take, smoother)
  const joinable = (j: number) => j < cards.length - 1 && cards[j].s.type === "talking" && cards[j + 1].s.type === "talking"
    && secsOf(words(j) + " " + words(j + 1)) <= SCENE_SECS.talking;
  const card = (c: Card, j: number) => {
    const text = words(j);
    const secs = text.trim() ? secsOf(text) : 0;
    const long = secs > SCENE_SECS[c.s.type];
    const silent = c.s.type === "broll" && !text.trim();
    const keepCur = (e: React.SyntheticEvent<HTMLTextAreaElement>) => { cursor.current[j] = e.currentTarget.selectionStart; };
    return (
      <div key={j} className={`scene-card ${c.s.type}`} data-card={j}>
        <div className="sc-top"><span className="n">{j + 1}</span>
          <div className="seg" role="radiogroup" aria-label={t("scene_type")}>
            <button role="radio" aria-checked={c.s.type === "talking"} data-type={j} data-v="talking" onClick={() => setType(j, "talking")}>{t("blk_talking")}</button>
            <button role="radio" aria-checked={c.s.type === "broll"} data-type={j} data-v="broll" onClick={() => setType(j, "broll")}>{t("blk_broll")}</button></div>
</div>
        <label className="sr-only" htmlFor={`say${j}`}>{t("sc_words")}</label>
        <textarea id={`say${j}`} className="derja" data-say={j} rows={2} dir="auto" placeholder={t(c.s.type === "talking" ? "sc_words_ph" : "sc_voiceover_ph")} defaultValue={c.text}
          onInput={(e) => setText(j, e.currentTarget.value)} onKeyUp={keepCur} onClick={keepCur} onSelect={keepCur} />
        {long ? <p className="warn small">{t("sc_too_long", { n: SCENE_SECS[c.s.type] })}</p> : null}
        {joinable(j) ? <p className="hint small">{t("sc_join_hint")} <button className="link" data-merge={j} onClick={() => merge(j)}>{t("sc_merge")}</button></p> : null}
        <div className="sc-row">
          {silent ? <label className="sc-label">{t("seconds")}<input data-dur={j} type="number" step="0.5" min="1" max="10" defaultValue={(now[j] || c).s.duration ?? 3} onInput={(e) => setField(j, "duration", +e.currentTarget.value || 3)} /></label> : null}
          <span className="spacer" />
          <button className="link" data-split={j} disabled={text.trim().split(/\s+/).length < 4} onClick={() => split(j)}>{t("sc_split")}</button>
          {j < cards.length - 1 && !joinable(j) ? <button className="link" data-merge={j} onClick={() => merge(j)}>{t("sc_merge")}</button> : null}
          <button className="link danger" data-del={j} aria-label={`${t("delete_scene")} ${j + 1}`} onClick={() => remove(j)}>{t("delete_scene")}</button></div>
        {admin ? <details className="direction"><summary>{t("sc_direction")}</summary>
          <label>{t("blk_meaning")}<textarea data-f="meaning" data-c={j} rows={1} dir="ltr" defaultValue={c.s.meaning || ""} onInput={(e) => setField(j, "meaning", e.currentTarget.value)} /></label>
          <label>{t(c.s.type === "broll" ? "how_moves" : "how_acts")}<textarea data-f="motion_prompt" data-c={j} rows={2} dir="ltr" placeholder={t("prompt_auto")} defaultValue={c.s.motion_prompt} onInput={(e) => setField(j, "motion_prompt", e.currentTarget.value)} /></label>
          <label>{t("what_we_see")}<textarea data-f="image_prompt" data-c={j} rows={2} dir="ltr" placeholder={t("prompt_auto")} defaultValue={c.s.image_prompt} onInput={(e) => setField(j, "image_prompt", e.currentTarget.value)} /></label>
          <div className="two"><label>{t("blk_emotion")}<input data-f="emotion" data-c={j} defaultValue={c.s.emotion || ""} dir="ltr" onInput={(e) => setField(j, "emotion", e.currentTarget.value)} /></label>
            <label>{t("blk_shot")}<select data-f="shot" data-c={j} defaultValue={c.s.shot || ""} onChange={(e) => setField(j, "shot", e.currentTarget.value)}>{["", "medium", "full", "close"].map((v) => <option key={v} value={v}>{v ? t("shot_" + v) : t("shot_auto")}</option>)}</select></label>
            <label>{t("blk_cue")}<input data-f="cue" data-c={j} defaultValue={c.s.cue || ""} dir="auto" onInput={(e) => setField(j, "cue", e.currentTarget.value)} /></label></div>
          <div className="two"><label>{t("blk_camera")}<select data-f="camera" data-c={j} defaultValue={c.s.camera || ""} onChange={(e) => setField(j, "camera", e.currentTarget.value)}>{CAMERAS.map((v) => <option key={v} value={v}>{v || t("shot_auto")}</option>)}</select></label>
            <label>{t("blk_setting")}<input data-f="setting" data-c={j} defaultValue={c.s.setting || ""} dir="ltr" onInput={(e) => setField(j, "setting", e.currentTarget.value)} /></label></div>
          <label className="sw-row"><span>{t("blk_subtitles")}</span><input type="checkbox" className="sw" role="switch" data-subs={j} defaultChecked={c.s.subtitles !== false} onChange={(e) => setField(j, "subtitles", e.currentTarget.checked)} /></label></details> : null}
      </div>
    );
  };
  const newBtn = <button className="pill ghost sm" id="newScript" onClick={newScript}>{t("new_script")}</button>;

  return (
    <Fragment key={`${rev}-${studio}`}>
      {has && studio && admin ? <AdBar>{admin ? <button className="pill ghost sm" id="sheetBtn" onClick={() => openSheet(t("sheet_title"), <div className="sheet-form"><SheetFields /></div>, false)}>{t("sheet_title")}</button> : null}</AdBar> : null}
      {has && studio ? <div className="scene-list">{card(cards[cur], cur)}</div>
        : has ? <>
          <div className="new-script">{newBtn}</div>
          <div className="scene-list">{cards.map(card)}</div>
          <div className="row add-row"><button className="pill ghost sm" data-add="talking" onClick={() => add("talking")}>+ {t("add_talking")}</button>
            <button className="pill ghost sm" data-add="broll" onClick={() => add("broll")}>+ {t("add_broll")}</button></div>
          {admin ? <details className="direction"><summary>{t("sheet_title")}</summary><SheetFields /></details> : null}
        </>
        : <div className="plan-form">
          {!hasProduct(P) ? <p className="warn small plan-need">{t("need_product_first")} <button className="link" onClick={() => leaveTo("product")}>{t("add_product_photos")}</button></p> : null}
          <section className="cast-sec">
            <div className="cast-head"><h3>{t("plan_kind")}</h3></div>
            <div className="chips" role="radiogroup" aria-label={t("plan_kind")}>
              {FORMATS.map((f) => <button key={f} role="radio" className={`chip ${f === fmt ? "on" : ""}`} aria-checked={f === fmt} data-fmt={f} title={t("fmt_" + f + "_sub")} onClick={setFormat(f)}>{t("fmt_" + f)}</button>)}</div>
            <p className="muted small">{t("fmt_" + fmt + "_sub")}</p>
          </section>
          <section className="cast-sec">
            <div className="cast-head"><h3>{t("plan_text")}</h3></div>
            <textarea id="pasteText" rows={9} dir="auto" placeholder={t("paste_ph")} className={need.msg("pasteText") ? "bad" : undefined} onInput={() => need.clear("pasteText")} />
            <FieldErr msg={need.msg("pasteText")} />
            <ActBtn k="#planText" className="pill dark plan-go" id="planText" disabled={!hasProduct(P)} onClick={plan}>{t("plan_ai", { n: cr(PRICE().plan || 2) })}</ActBtn>
          </section>
        </div>}
    </Fragment>
  );
}

// The whole ad's direction (admins): who the actor is, the wardrobe, the place, the light, the ambience.
function SheetFields() {
  const rev = useAd((s) => s.rev);
  const d = draftNow(), sh = d.sheet || {};
  const setPrompt = (v: string) => useAd.setState({ draft: { ...draftNow(), actor_prompt: v }, dirty: true });
  const setSheet = (k: string, v: string) => { const cur = draftNow(); useAd.setState({ draft: { ...cur, sheet: { ...(cur.sheet || {}), [k]: v } }, dirty: true }); };
  return (
    <Fragment key={rev}>
      <label>{t("actor_desc")}<textarea data-k="actor_prompt" rows={2} dir="auto" placeholder={t("prompt_auto")} defaultValue={d.actor_prompt} onInput={(e) => setPrompt(e.currentTarget.value)} /></label>
      {(["wardrobe", "place"] as const).map((k) => <label key={k}>{t("sheet_" + k)}<textarea data-sheet={k} rows={1} dir="auto" placeholder={t("prompt_auto")} defaultValue={sh[k] || ""} onInput={(e) => setSheet(k, e.currentTarget.value)} /></label>)}
      <label>{t("sheet_ambience")}<select data-sheet="ambience" defaultValue={sh.ambience || ""} onChange={(e) => setSheet("ambience", e.currentTarget.value)}>{AMBIENCES.map((v) => <option key={v} value={v}>{v || t("shot_auto")}</option>)}</select></label>
    </Fragment>
  );
}
