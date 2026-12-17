// The assistant's chat (#54, #80): the seller talks; Copilot fills the Product and Video settings cards first
// (asking for what's missing), then asks which saved actors and places to use (picked here, under its question),
// then writes every scene complete. Its changes land at once (the timeline and the cards follow), with one Undo.
// Paid things (pictures, clips, a new actor or place) are a button with its price, started only by a tap. The chat
// is free, with a daily limit. A message can be about any scene, or the whole ad.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { buttonVariants } from "../../components/ui/button";
import { api, post, postJSON, postStream, quiet } from "../../lib/api";
import { currentLang, t } from "../../lib/i18n";
import { cr } from "../shared/format";
import { batchCosts, clone, hasProduct, offerState, type Offer, type Project } from "./model";
import { flashScenes, leaveTo, pickProductPhotos, needProduct, okToFilm, paid, render, saveScript, setOpen, setP, useAd } from "./store";
import { ActBtn, CopilotMark, useView } from "./ui";

type Saved = { id: number; name: string; image: string };
type Pick = { actors?: Saved[]; places?: Saved[] };
type Cast = { actors?: number[] | "new"; places?: number[] | "new" };
type Msg = { role: "user" | "ai"; text: string; chips?: string[]; offer?: Offer | null; used?: boolean; done?: string[]; undone?: boolean; refused?: string;
  scene?: number | null; pick?: Pick };
type Chat = { messages: Msg[]; can_undo: boolean; project?: Project };

/** The ad as the server has it now: the timeline and every card follow (nothing is left unsaved). */
function landProject(P: Project) {
  setP(P);
  useAd.setState({ draft: P.script ? clone(P.script) : null, dirty: false });
  render();
}

/** `center`: an ad with no scenes yet, on a computer: the chat takes the middle of the editor (no preview yet). */
export function Assistant({ folded, onToggle, phone, center }: { folded: boolean; onToggle: () => void; phone?: boolean; center?: boolean }) {
  const { P, cfg } = useView();
  const [chat, setChat] = useState<Chat | null>(null);
  const [busy, setBusy] = useState(false);
  const [live, setLive] = useState("");                 // the reply while the AI writes it
  const [hearing, setHearing] = useState(false);        // the mic is on
  const ear = useRef<SpeechRec | null>(null);
  const body = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const S = (P.script && P.script.scenes) || [];

  useEffect(() => { setChat(null); quiet(async () => setChat(await api<Chat>(`/api/projects/${P.id}/assistant`)))(); }, [P.id]);
  useLayoutEffect(() => { body.current?.scrollTo({ top: body.current.scrollHeight }); }, [chat, busy, folded, live]);
  useEffect(() => () => ear.current?.abort(), []);

  const land = (c: Chat) => { setChat({ messages: c.messages, can_undo: c.can_undo }); if (c.project) landProject(c.project); };
  /** The scenes a reply changed glow on the timeline. */
  const glow = (c: Chat) => {
    const m = c.messages[c.messages.length - 1];
    const js = new Set<number>();
    for (const d of (m && m.role === "ai" && m.done) || []) {
      const [what, n] = d.split(":");
      if (what === "scenes") for (let j = 0; j < +n; j++) js.add(j);
      else if (what !== "delete" && what !== "length" && !isNaN(+n)) js.add(+n - 1);
    }
    if (js.size) flashScenes([...js]);
  };
  // 📎: product photos added from the chat, without leaving it
  const pick = () => { pickProductPhotos().then(() => input.current?.focus()); };
  const send = (text: string, cast?: Cast) => quiet(async () => {
    text = text.trim();
    if (!text || busy) return;
    const s = useAd.getState();
    if (s.dirty && !(await saveScript())) return;              // the AI works on the ad as the seller left it
    setChat((c) => ({ messages: [...(c?.messages || []), { role: "user", text }], can_undo: !!c?.can_undo }));
    if (input.current) { input.current.value = ""; input.current.style.height = "auto"; }
    ear.current?.stop();
    setBusy(true);
    setLive("");
    try {
      const c = await postStream<Chat>(`/api/projects/${P.id}/assistant/stream`, { message: text, lang: currentLang(), cast },
        (line) => { if (line.t === "text") setLive(line.text); });
      land(c); glow(c);
    }
    catch (e) { setChat(await api<Chat>(`/api/projects/${P.id}/assistant`, {}, true).catch(() => chat)); throw e; }
    finally { setBusy(false); setLive(""); }
  })();
  // 🎤: the seller talks, the words land in the box (they check them, then send)
  const listen = () => {
    if (ear.current) { ear.current.stop(); return; }
    const Rec = speechRec();
    const el = input.current;
    if (!Rec || !el) return;
    const rec = new Rec();
    const before = el.value ? el.value.replace(/\s*$/, " ") : "";
    rec.lang = SPEECH_LANG[currentLang()] || "fr-FR";
    rec.interimResults = true;
    rec.continuous = true;
    rec.onresult = (e) => {
      let said = "";
      for (let k = 0; k < e.results.length; k++) said += e.results[k][0].transcript;
      el.value = before + said.trim();
      grow(el);
    };
    rec.onend = () => { ear.current = null; setHearing(false); el.focus(); };
    rec.onerror = () => { ear.current = null; setHearing(false); };
    ear.current = rec;
    setHearing(true);
    rec.start();
  };
  const undo = quiet(async () => land(await post<Chat>(`/api/projects/${P.id}/assistant/undo`)));

  // what an offer costs: the same numbers as the Scenes card (model.ts: batchCosts, the server's rules)
  const priceOf = (o: Offer): number => {
    if (o.action === "new_actor" || o.action === "new_place") {
      const c = cfg.credits || {};
      return ((c.price && c.price.image) || 0) * (c[o.action === "new_actor" ? "actor_options" : "place_options"] || 1);
    }
    const b = batchCosts(P, cfg);
    if (o.action === "picture") return S[o.scene - 1] ? b.imgPrice(o.scene - 1) : 0;
    if (o.action === "clip") return S[o.scene - 1] ? b.cp(o.scene - 1) : 0;
    return o.action === "pictures" ? b.imgCost : b.clipCost;
  };
  const labelOf = (o: Offer) => "scene" in o ? t(o.action === "picture" ? "as_do_picture" : "as_do_clip", { n: o.scene })
    : t("as_do_" + o.action);
  const run = (o: Offer, k: string) => async () => {
    if ((o.action === "clips" || o.action === "clip") && !(await okToFilm("scene" in o ? [o.scene - 1] : undefined))) return;
    start(o, k)();
  };
  const start = (o: Offer, k: string) => paid(k, async () => {
    if (!needProduct()) return;
    if (o.action === "new_actor" || o.action === "new_place") {     // made as faces or places to choose from, in its card
      const what = o.action === "new_actor" ? "actor" : "place";
      await postJSON(`/api/projects/${P.id}/${what}`, o.description ? { description: o.description } : {});
      leaveTo(what);
    }
    else if (!("scene" in o)) await post(`/api/projects/${P.id}/${o.action === "pictures" ? "images" : "clips"}/all`);
    else { setOpen(o.scene - 1); await post(`/api/projects/${P.id}/scenes/${o.scene - 1}/${o.action === "picture" ? "image" : "clip"}`); }
    setChat((c) => c && { ...c, messages: c.messages.map((m, i) => (i === c.messages.length - 1 && m.offer === o ? { ...m, used: true } : m)) });
  });
  const offerBtn = (m: Msg, o: Offer) => {
    const st = offerState(P, cfg, o, m.used);
    if (st === "done") return <p className="chat-made small" role="status"><span className="chat-check" aria-hidden="true">✓</span>{labelOf(o)} · {t("as_offer_done")}</p>;
    if (st === "running") return <button type="button" className="pill dark sm chat-offer" id="chatOffer" disabled aria-busy="true">{t("working")}…</button>;
    return <ActBtn k="#chatOffer" id="chatOffer" className="pill dark sm chat-offer" onClick={run(o, "#chatOffer")}>
      {labelOf(o)}{priceOf(o) ? <span className="btn-price">{cr(priceOf(o))}</span> : null}</ActBtn>;
  };

  // what the AI changed, written by code from the changes (so it never says what didn't happen)
  const doneText = (d: string) => {
    const [what, n] = d.split(":");
    if (what === "kind" && isNaN(+n)) return t("as_done_kind_ad", { k: t("fmt_" + n) });
    if (what === "quality") return t("as_done_quality", { q: n === "hd" ? "HD" : "Standard" });
    if (what === "speech") return t("as_done_speech", { l: t("sp_" + n) });
    if (what === "length") return t("as_done_length", { n });
    return t("as_done_" + what, { n });
  };

  // a change the AI made: tapping it opens where it is (the scene's card, the scenes, the video settings)
  const openDone = (d: string) => {
    const [what, n] = d.split(":"), j = +n - 1;
    if ((what === "kind" && isNaN(+n)) || what === "length" || what === "quality" || what === "speech") return leaveTo("settings");
    if (what === "approved") return leaveTo("text");
    if (what === "about" || what === "brand") return leaveTo("product");
    if (what === "actor" || what === "place") { setOpen(j); return leaveTo(what); }
    if (what === "delete") return;
    if (what === "scenes") { setOpen(0); return leaveTo("text"); }
    setOpen(Math.max(0, j));
    leaveTo(what === "scenario" || what === "note" ? "action" : "text");
  };

  if (folded) return (
    <aside className="chat folded" aria-label={t("ai_title")}>
      <button className="chat-fab" id="chatOpen" aria-label={t("ai_open")} title={t("ai_open")} aria-expanded={false} onClick={onToggle}><CopilotMark size={26} /></button>
    </aside>
  );
  const msgs = chat ? chat.messages : [];
  const lastDone = msgs.reduce((k, m, i) => (m.role === "ai" && m.done && m.done.length && !m.undone ? i : k), -1);
  const product = hasProduct(P);
  const fresh = !!chat && !msgs.length;
  const grow = (el: HTMLTextAreaElement) => { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 168) + "px"; };
  const submit = () => { const el = input.current; if (!el) return; send(el.value); };
  const composer = (
    <form className="chat-input" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <button type="button" className="chat-attach" id="chatAttach" aria-label={t("add_product_photos")} title={t("add_product_photos")} onClick={pick}>{ICON_CLIP}</button>
      <textarea ref={input} rows={1} dir="auto" aria-label={t("ai_ph")} placeholder={t(fresh && center ? "as_ph_first" : "ai_ph")} maxLength={(cfg.limits && cfg.limits.chat_chars) || 2000} disabled={busy}
        onInput={(e) => grow(e.currentTarget)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }} />
      {speechRec() ? <button type="button" className={`chat-mic ${hearing ? "on" : ""}`} id="chatMic" aria-pressed={hearing} disabled={busy}
        aria-label={t(hearing ? "as_mic_stop" : "as_mic")} title={t(hearing ? "as_mic_stop" : "as_mic")} onClick={listen}>{ICON_MIC}</button> : null}
      <button className="chat-send" aria-label={t("ai_send")} title={t("ai_send")} disabled={busy}>{ICON_SEND}</button>
    </form>
  );
  const hero = (
    <div className="chat-hero">
      <span className="chat-hero-mark"><CopilotMark size={52} /></span>
      <h2>{t(product ? "as_hero" : "as_hero_photos")}</h2>
      <p>{t(product ? "as_hero_sub" : "as_hello_photos")}</p>
      {product ? composer : <button className={buttonVariants({ size: "sm" })} id="heroPhotos" onClick={pick}>{t("add_product_photos")}</button>}
    </div>
  );
  const box = (
    <aside className={`chat ${phone ? "chat-phone" : ""} ${center ? "chat-center" : ""} ${center && fresh ? "chat-fresh" : ""}`} aria-label={t("ai_title")}>
      {center ? null : <div className="chat-head"><CopilotMark size={22} /><b>{t("ai_title")}</b>
        <button className="icon-btn chat-fold" id="chatFold" aria-label={t(phone ? "close" : "ai_fold")} title={t(phone ? "close" : "ai_fold")} aria-expanded onClick={onToggle}>{phone ? "✕" : "›"}</button></div>}
      {center && fresh ? hero : <>
        <div className="chat-body" role="log" aria-live="polite" ref={body}>
          <div className="chat-thread">
            {fresh ? <div className="chat-msg ai"><span className="chat-av"><CopilotMark size={26} /></span><div className="chat-ai">
              <p className="chat-text">{t(product ? "as_hello" : "as_hello_photos")}</p>
              {product ? null : <button className={buttonVariants({ size: "sm" })} onClick={pick}>{t("add_product_photos")}</button>}
            </div></div> : null}
            {msgs.map((m, i) => m.role === "user" ? (
              <div key={i} className="chat-msg user"><p className="chat-bubble" dir="auto">{m.text}</p></div>
            ) : (
              <div key={i} className="chat-msg ai"><span className="chat-av"><CopilotMark size={26} /></span><div className="chat-ai">
                <p className="chat-text" dir="auto">{m.text}</p>
                {m.done && m.done.length ? <div className={`chat-changes ${m.undone ? "undone" : ""}`}>
                  {m.done.map((d) => <button key={d} type="button" className="chat-change" disabled={m.undone || d.startsWith("delete")} onClick={() => openDone(d)}>
                    <span className="chat-check" aria-hidden="true">✓</span>{doneText(d)}</button>)}
                  {i === lastDone && chat!.can_undo ? <button type="button" className="chat-undo" id="chatUndo" onClick={undo}>{t("as_undo")}</button> : null}
                </div> : null}
                {m.undone ? <p className="muted small">{t("as_undone")}</p> : null}
                {m.refused ? <p className="warn small">{t("as_refused")}</p> : null}
                {m.offer && i === msgs.length - 1 ? offerBtn(m, m.offer) : null}
                {m.pick && i === msgs.length - 1 && !busy ? <CastPick pick={m.pick} onDone={send} /> : null}
                {m.chips && m.chips.length && i === msgs.length - 1 ? <div className="chat-chips">{m.chips.map((c) => <button key={c} type="button" className="chip" onClick={() => send(c)}>{c}</button>)}</div> : null}
              </div></div>
            ))}
            {busy ? <div className="chat-msg ai"><span className="chat-av"><CopilotMark size={26} thinking /></span>
              {live ? <div className="chat-ai"><p className="chat-text chat-live" dir="auto">{live}</p></div>
                : <p className="chat-thinking" role="status">{t("as_thinking")}</p>}</div> : null}
          </div>
        </div>
        <div className="chat-foot">{composer}</div>
      </>}
    </aside>
  );
  return phone ? createPortal(box, document.body) : box;   // on a phone it covers the whole page, above the top bar
}

/** Under Copilot's question (#80): the seller's saved actors and places to pick (one or several), or new ones.
 * Sent with a short message saying what was picked; the scenes are written from it. */
function CastPick({ pick, onDone }: { pick: Pick; onDone: (text: string, cast: Cast) => void }) {
  const groups = (["actors", "places"] as const).filter((k) => pick[k]);
  const [sel, setSel] = useState<Cast>({});
  const toggle = (k: "actors" | "places", id: number | "new") => setSel((c) => {
    const now = c[k];
    if (id === "new") return { ...c, [k]: now === "new" ? undefined : "new" };
    const ids = Array.isArray(now) ? now : [];
    const next = ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id];
    return { ...c, [k]: next.length ? next : undefined };
  });
  const ready = groups.every((k) => sel[k]);
  const say = () => groups.map((k) => {
    const v = sel[k];
    const names = v === "new" ? t("as_pick_new") : (v || []).map((id) => (pick[k] || []).find((x) => x.id === id)?.name || `#${id}`).join(", ");
    return `${t(k === "actors" ? "as_pick_actors" : "as_pick_places")}: ${names}`;
  }).join(" · ");
  return (
    <div className="chat-pick" id="chatPick">
      {groups.map((k) => (
        <div key={k} className="chat-pick-group" role="group" aria-label={t(k === "actors" ? "as_pick_actors" : "as_pick_places")}>
          <b>{t(k === "actors" ? "as_pick_actors" : "as_pick_places")}</b>
          <div className="chat-pick-row">
            {(pick[k] || []).map((x) => {
              const on = Array.isArray(sel[k]) && (sel[k] as number[]).includes(x.id);
              return <button key={x.id} type="button" className={`chat-pick-tile ${on ? "on" : ""}`} data-pick={`${k}:${x.id}`} aria-pressed={on} onClick={() => toggle(k, x.id)}>
                <img src={x.image} alt="" /><span>{x.name || `#${x.id}`}</span></button>;
            })}
            <button type="button" className={`chat-pick-tile new ${sel[k] === "new" ? "on" : ""}`} data-pick={`${k}:new`} aria-pressed={sel[k] === "new"} onClick={() => toggle(k, "new")}>
              <span className="plus" aria-hidden="true">+</span><span>{t("as_pick_new")}</span></button>
          </div>
        </div>
      ))}
      <button type="button" className={buttonVariants({ size: "sm" })} id="chatPickGo" disabled={!ready} onClick={() => onDone(say(), sel)}>{t("as_pick_go")}</button>
    </div>
  );
}

const ICON_CLIP = <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M20.5 11.5l-8.3 8.3a5 5 0 0 1-7.1-7.1l8.6-8.6a3.4 3.4 0 0 1 4.8 4.8l-8.6 8.6a1.7 1.7 0 0 1-2.4-2.4l7.9-7.9" /></svg>;
const ICON_SEND = <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 19V5M5.5 11.5L12 5l6.5 6.5" /></svg>;
const ICON_MIC = <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" /></svg>;

// The browser's speech-to-text (Chrome, Edge, Safari; none in Firefox: no mic button there).
type SpeechRec = { lang: string; interimResults: boolean; continuous: boolean; start(): void; stop(): void; abort(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null; onend: (() => void) | null; onerror: (() => void) | null };
const speechRec = (): (new () => SpeechRec) | undefined => {
  const w = window as unknown as Record<string, (new () => SpeechRec) | undefined>;
  return w.SpeechRecognition || w.webkitSpeechRecognition;
};
const SPEECH_LANG: Record<string, string> = { fr: "fr-FR", en: "en-US", ar: "ar-TN" };
