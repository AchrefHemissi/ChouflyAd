// An ad, in one editor (#50, mock-ups 1, 2 and 6 in docs/vision). No steps: the layer clicked on the timeline
// chooses the card in the Inspector (left), the live preview plays in the middle, the assistant's chat is on
// the right (its content comes with #54), the timeline is below. In Arabic the sides swap (the grid follows
// the page's direction). On a phone: the preview, the timeline, a tool bar; a card slides up.
// /app/ads/<ad>/<card> opens a card: ad, text, action, voice, actor, place, video, music.
import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { buttonVariants } from "../../components/ui/button";
import { fileOf, putJSON, quiet, store } from "../../lib/api";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";
import { BarMid, useMainClass } from "../slots";
import { CARD_TEXT, DRAFT_CARDS, hasProduct, isCard, type CardKey, type Project } from "./model";
import { closeAd, goHome, leaveTo, mustSave, openAd, render, saveScript, setP, stopRecorder, studioCur, studioGo, studioScenes, useAd } from "./store";
import { Timeline, scriptInsert } from "./Studio";
import { Action } from "./steps/Action";
import { Overlay } from "./steps/Overlay";
import { Product } from "./steps/Product";
import { Settings } from "./steps/Settings";
import { Actor, Place } from "./steps/Cast";
import { Scenes } from "./steps/Scenes";
import { Script, newScript } from "./steps/Script";
import { ExportButton, Music, PreviewOptions } from "./steps/Video";
import { Voice } from "./steps/Voice";
import { AdBarSlot, ICON_ACTION, ICON_SCREEN, ICON_FILM, ICON_MIC, ICON_PIN, ICON_PLUS, ICON_SPARK, ICON_TAG, ICON_GEAR, ICON_TEXT, ICON_USER, useView } from "./ui";

// The whole ad playing live (Remotion, decision 010), loaded with the editor only.
const LivePreview = lazy(() => import("./preview/LivePreview"));

export function AdPage({ id, card }: { id: string; card: string | null }) {
  // the address changed: the same ad (another card), or another ad
  useEffect(() => {
    const s = useAd.getState();
    if (s.P && s.P.id === id) {
      const want: CardKey = isCard(card) ? card : s.card;
      quiet(async () => {
        if (want !== s.card && mustSave(s.card, want)) await saveScript();   // back/forward from the Text card: keep its changes
        useAd.setState({ card: want }); render();
      })();
      return;
    }
    quiet(openAd)(id, isCard(card) ? card : null);
  }, [id, card]);
  useEffect(() => () => closeAd(), []);

  const ready = useAd((s) => !!s.P && s.P.id === id);
  return ready ? <Editor /> : null;
}

const BODY: Record<CardKey, () => React.ReactNode> = {
  product: Product, settings: Settings, text: Script, overlay: Overlay, action: Action, voice: Voice, actor: Actor, place: Place, video: Scenes, music: Music,
};
// the cards about one scene wait for the ad to have one
const SCENE_CARDS: CardKey[] = ["overlay", "action", "voice", "actor", "place", "video"];

/** The chat folds to an icon on a small laptop, so the preview keeps its room; the person's choice is kept. */
const chatWanted = () => { const v = store.get("chat_open"); return v === null ? innerWidth >= 1360 : v === "1"; };

function Editor() {
  const lang = useLang((s) => s.lang);
  const { P, card: asked, draft, narrow } = useView();
  const sheet = useAd((s) => s.sheet);
  const shut = useAd((s) => s.shut) && !narrow;
  const rev = useAd((s) => s.rev);   // the Product card is drawn again from the ad (what is typed comes from it)
  const dirty = useAd((s) => s.dirty);
  useMainClass("ad editor-on");
  const [chat, setChat] = useState(chatWanted);
  const [tools, setTools] = useState<HTMLElement | null>(null);
  const toggleChat = () => { const v = !chat; store.set("chat_open", v ? "1" : "0"); setChat(v); };

  // a new ad (another one opened) starts at the top
  useEffect(() => { stopRecorder(); window.scrollTo({ top: 0 }); }, [P.id]);
  // a new language draws everything again
  const first = useRef(true);
  useLayoutEffect(() => { if (first.current) { first.current = false; return; } render(); }, [lang]);

  const scenes = (DRAFT_CARDS.includes(asked) && draft ? draft : P.script)?.scenes || [];
  const card: CardKey = (!hasProduct(P) && asked !== "settings") || (SCENE_CARDS.includes(asked) && !scenes.length) ? "product" : asked;   // no product photo: only the Product card opens
  const Body = BODY[card];
  const words = CARD_TEXT[card];

  return (
    <AdBarSlot.Provider value={tools}>
      <BarMid>
        <div className="ad-title"><button className="pill ghost sm" id="backHome" onClick={goHome}>{t("my_ads")}</button>
          <AdName P={P} />
          <div className="ad-actions">
          <button className={`ad-open ${card === "product" ? "now" : ""}`} id="openAdCard" aria-pressed={card === "product"} title={t("open_ad_card")} onClick={() => leaveTo("product")}>
            {P.photos[0] ? <img src={fileOf(P.id, P.photos[0])} alt="" /> : ICON_TAG}<span>{t("tk_product")}</span></button>
          <button className={`ad-open ${card === "settings" ? "now" : ""}`} id="openSettings" aria-pressed={card === "settings"} onClick={() => leaveTo("settings")}>{ICON_GEAR}<span>{t("tk_settings")}</span></button>
          {P.script && P.script.scenes.length ? <button className="pill ghost sm" id="newScript" onClick={quiet(newScript)}>{t("new_script")}</button> : null}
          <PreviewOptions /></div></div>
        <div className="bar-right"><ExportButton /></div>
      </BarMid>
      <div className={`editor ${chat ? "chat-open" : "chat-shut"} ${narrow ? "phone" : ""} ${sheet ? "sheet-up" : ""} ${shut ? "insp-shut" : ""}`}>
        <aside className="insp" id="card" aria-label={t("title_" + words)}>
          {narrow ? <button className="sheet-grip" aria-label={t("close")} onClick={() => useAd.setState({ sheet: false })}><span /></button> : null}
          <button className="icon-btn insp-close" id="closeCard" aria-label={t("close")} title={t("close")} onClick={() => useAd.setState(narrow ? { sheet: false } : { shut: true })}>✕</button>
          <Path card={card} />
          <div className="insp-head"><h1>{t("title_" + words)}</h1><p>{t("intro_" + words)}</p></div>
          <div className="adbar" role="toolbar" aria-label={t("whole_ad")} ref={setTools} />
          <div className="insp-body" id="body"><Body key={card === "product" ? `p${rev}` : card} /></div>
          {DRAFT_CARDS.includes(card) && dirty ? (
            <div className="insp-foot"><span className="muted small">{t("unsaved")}</span>
              <button className={buttonVariants({ size: "sm" })} id="saveScenes" onClick={quiet(saveScript)}>{t("save_changes")}</button></div>
          ) : null}
        </aside>
        {narrow && sheet ? <div className="sheet-scrim" onClick={() => useAd.setState({ sheet: false })} /> : null}
        <section className="preview" id="stage" aria-label={t("preview")}><Preview /></section>
        {narrow ? null : <Assistant folded={!chat} onToggle={toggleChat} />}
        <div className="tlbar" id="tlbar"><div id="tlwrap"><Timeline /></div></div>
        {narrow ? <PhoneTools /> : null}
      </div>
    </AdBarSlot.Provider>
  );
}

// "Scene 3 › Actor" on a scene's card; the arrows choose the scene before or after.
function Path({ card }: { card: CardKey }) {
  const { P, draft } = useView();
  useAd((s) => s.open);
  const S = studioScenes({ P, draft, card }).scenes;
  const j = studioCur(S.length);
  if (card === "product" || card === "settings" || card === "music" || !S.length) return (     // a card about the whole ad
    <nav className="path" aria-label={t("path")}><span>{t("whole_ad")}</span><span className="path-sep" aria-hidden="true">›</span><b aria-current="page">{t("tk_" + card)}</b></nav>
  );
  return (
    <nav className="path" aria-label={t("path")}>
      <span className="path-scene">{t("scene_n", { n: j + 1 })}</span>
      <span className="path-sep" aria-hidden="true">›</span><b aria-current="page">{t("tk_" + card)}</b>
      <span className="path-arrows">
        <button className="path-go" aria-label={t("prev_scene")} title={t("prev_scene")} disabled={j === 0} onClick={() => studioGo(j - 1)}>‹</button>
        <button className="path-go" aria-label={t("next_scene")} title={t("next_scene")} disabled={j === S.length - 1} onClick={() => studioGo(j + 1)}>›</button></span>
    </nav>
  );
}

// The live preview, as big as its room allows (9:16), stopped at the chosen scene's start when it changes.
function Preview() {
  const { P, cfg, file } = useView();
  useAd((s) => s.open);
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const fit = () => { const r = el.getBoundingClientRect(); setW(Math.max(160, Math.floor(Math.min(r.width, (r.height * 9) / 16)))); };
    fit();
    const ro = new ResizeObserver(fit); ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const has = !!(P.script && P.script.scenes.length);
  const at = has ? studioCur(P.script!.scenes.length) : 0;
  // the video itself is laid out left to right, in every language
  return (
    <div className="preview-box" ref={box} dir="ltr">
      {!has ? <div className="preview-empty" style={{ width: w || undefined }}><span>{ICON_FILM}</span><p>{t("preview_empty")}</p></div>
        : w ? <Suspense fallback={<div className="frame tall" style={{ width: w }}><span>…</span></div>}>
          <LivePreview P={P} file={file} subtitles={!!cfg.subtitles} width={w} at={at} /></Suspense> : null}
    </div>
  );
}

// The assistant's place (#54 and #55 bring what it says): a chat with bubbles, proposals and Undo. Folded, it
// is an icon at the side.
// On a phone, "Ask" in the tool bar (coming with #54).
function Assistant({ folded, onToggle }: { folded: boolean; onToggle: () => void }) {
  if (folded) return (
    <aside className="chat folded" aria-label={t("ai_title")}>
      <button className="chat-fab" id="chatOpen" aria-label={t("ai_open")} title={t("ai_open")} aria-expanded={false} onClick={onToggle}>{ICON_SPARK}</button>
    </aside>
  );
  return (
    <aside className="chat" aria-label={t("ai_title")}>
      <div className="chat-head">{ICON_SPARK}<b>{t("ai_title")}</b><span className="chat-soon">{t("soon")}</span>
        <button className="icon-btn chat-fold" id="chatFold" aria-label={t("ai_fold")} title={t("ai_fold")} aria-expanded onClick={onToggle}>›</button></div>
      <div className="chat-body" role="log" aria-live="polite">
        <p className="chat-bubble ai">{t("ai_hello")}</p>
        <p className="chat-hint muted small">{t("ai_soon")}</p>
      </div>
      <form className="chat-input" onSubmit={(e) => e.preventDefault()}>
        <input disabled aria-label={t("ai_ph")} placeholder={t("ai_ph")} />
        <button className={buttonVariants({ size: "sm" })} disabled>{t("ai_send")}</button>
      </form>
    </aside>
  );
}

// The phone's tool bar: a new scene, then the chosen scene's layers, then the whole ad.
function PhoneTools() {
  const { P, draft, card } = useView();
  const S = studioScenes({ P, draft, card }).scenes;
  const items: [CardKey, React.ReactNode, string][] = [["text", ICON_TEXT, "tk_text"], ["overlay", ICON_SCREEN, "tk_overlay"], ["action", ICON_ACTION, "tk_action"], ["actor", ICON_USER, "tk_actor"],
    ["place", ICON_PIN, "tk_place"], ["voice", ICON_MIC, "tk_voice"], ["video", ICON_FILM, "tk_video"], ["product", ICON_TAG, "tk_product"], ["settings", ICON_GEAR, "tk_settings"]];
  return (
    <nav className="phone-tools" aria-label={t("tools")}>
      <button className="pt-btn add" onClick={() => scriptInsert(S.length, "talking")}>{ICON_PLUS}<span>{t("pt_scene")}</span></button>
      {items.map(([k, ico, label]) => (
        <button key={k} className={`pt-btn ${card === k ? "on" : ""}`} data-card={k} disabled={k !== "product" && k !== "settings" && (!hasProduct(P) || (k !== "text" && !S.length))}
          aria-pressed={card === k} onClick={() => leaveTo(k)}>{ico}<span>{t(label)}</span></button>
      ))}
      <button className="pt-btn" disabled title={t("soon")}>{ICON_SPARK}<span>{t("pt_ask")}</span></button>
    </nav>
  );
}

// The name: saved when the field is left (a change event), shown again from the ad unless being typed in.
function AdName({ P }: { P: Project }) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { const el = ref.current; if (el && document.activeElement !== el) el.value = P.name; });
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const onChange = quiet(async () => { setP(await putJSON<Project>(`/api/projects/${useAd.getState().P!.id}`, { name: el.value })); toast(t("name_saved")); });
    el.addEventListener("change", onChange);
    return () => el.removeEventListener("change", onChange);
  }, []);
  return <input id="adName" className="ad-name" aria-label={t("ad_name")} ref={ref} />;
}
