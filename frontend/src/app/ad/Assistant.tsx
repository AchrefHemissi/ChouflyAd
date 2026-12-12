// The assistant's chat (#54): the seller talks, the AI learns the idea (or the speech) and the length, makes the
// scenes and fills the cards (phase 1). Its changes land at once (the timeline and the cards follow), with one
// Undo. Pictures and clips cost credits: the AI asks, as a button with its price, and they start when the seller
// taps it. The chat is free, with a daily limit. A message can be about any scene, or the whole ad.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { buttonVariants } from "../../components/ui/button";
import { api, post, postJSON, quiet } from "../../lib/api";
import { currentLang, t } from "../../lib/i18n";
import { PRICE, cr } from "../shared/format";
import { clipPrice, clone, hasProduct, type Project } from "./model";
import { flashScenes, leaveTo, needProduct, paid, render, saveScript, setOpen, setP, useAd } from "./store";
import { toast } from "../../lib/toast";
import { ActBtn, CopilotMark, useView } from "./ui";

type Offer = { action: "pictures" | "clips" } | { action: "picture" | "clip"; scene: number };
type Msg = { role: "user" | "ai"; text: string; chips?: string[]; offer?: Offer | null; done?: string[]; undone?: boolean; refused?: string; scene?: number | null };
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
  const body = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const S = (P.script && P.script.scenes) || [];

  useEffect(() => { setChat(null); quiet(async () => setChat(await api<Chat>(`/api/projects/${P.id}/assistant`)))(); }, [P.id]);
  useLayoutEffect(() => { body.current?.scrollTo({ top: body.current.scrollHeight }); }, [chat, busy, folded]);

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
  const files = useRef<HTMLInputElement>(null);
  const addPhotos = quiet(async (list: FileList | null) => {
    if (!list || !list.length) return;
    const fd = new FormData(); [...list].forEach((f) => fd.append("photos", f));
    setP(await api<Project>(`/api/projects/${P.id}/photos`, { method: "POST", body: fd })); render(); toast(t("photos_added"));
    if (files.current) files.current.value = "";
    input.current?.focus();
  });
  const pick = () => files.current?.click();
  const send = (text: string) => quiet(async () => {
    text = text.trim();
    if (!text || busy) return;
    const s = useAd.getState();
    if (s.dirty && !(await saveScript())) return;              // the AI works on the ad as the seller left it
    setChat((c) => ({ messages: [...(c?.messages || []), { role: "user", text }], can_undo: !!c?.can_undo }));
    if (input.current) { input.current.value = ""; input.current.style.height = "auto"; }
    setBusy(true);
    try { const c = await postJSON<Chat>(`/api/projects/${P.id}/assistant`, { message: text, lang: currentLang() }); land(c); glow(c); }
    catch (e) { setChat(await api<Chat>(`/api/projects/${P.id}/assistant`, {}, true).catch(() => chat)); throw e; }
    finally { setBusy(false); }
  })();
  const undo = quiet(async () => land(await post<Chat>(`/api/projects/${P.id}/assistant/undo`)));

  // what an offer costs, in the same numbers as the cards
  const nOpt = (cfg.credits && cfg.credits.image_options) || 1;
  const picPrice = ((cfg.credits && cfg.credits.scene_image) || PRICE().image || 0) * nOpt;
  const priceOf = (o: Offer): number => {
    if (o.action === "picture") return picPrice;
    if (o.action === "clip") return S[o.scene - 1] ? clipPrice(P, cfg, o.scene - 1) : 0;
    if (o.action === "pictures") return S.filter((s) => !s.image).length * picPrice;
    return S.reduce((n, s, j) => n + (s.image && !s.clip ? clipPrice(P, cfg, j) : 0), 0);
  };
  const labelOf = (o: Offer) => "scene" in o ? t(o.action === "picture" ? "as_do_picture" : "as_do_clip", { n: o.scene })
    : t(o.action === "pictures" ? "as_do_pictures" : "as_do_clips");
  const run = (o: Offer, k: string) => paid(k, async () => {
    if (!needProduct()) return;
    if (!("scene" in o)) await post(`/api/projects/${P.id}/${o.action === "pictures" ? "images" : "clips"}/all`);
    else { setOpen(o.scene - 1); await post(`/api/projects/${P.id}/scenes/${o.scene - 1}/${o.action === "picture" ? "image" : "clip"}`); }
  });

  // what the AI changed, written by code from the changes (so it never says what didn't happen)
  const doneText = (d: string) => {
    const [what, n] = d.split(":");
    if (what === "kind" && isNaN(+n)) return t("as_done_kind_ad", { k: t("fmt_" + n) });
    if (what === "length") return t("as_done_length", { n });
    return t("as_done_" + what, { n });
  };

  // a change the AI made: tapping it opens where it is (the scene's card, the scenes, the video settings)
  const openDone = (d: string) => {
    const [what, n] = d.split(":"), j = +n - 1;
    if ((what === "kind" && isNaN(+n)) || what === "length") return leaveTo("settings");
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
      <input ref={files} type="file" accept="image/*" multiple hidden onChange={(e) => addPhotos(e.currentTarget.files)} />
      <button type="button" className="chat-attach" id="chatAttach" aria-label={t("add_product_photos")} title={t("add_product_photos")} onClick={pick}>{ICON_CLIP}</button>
      <textarea ref={input} rows={1} dir="auto" aria-label={t("ai_ph")} placeholder={t(fresh && center ? "as_ph_first" : "ai_ph")} maxLength={2000} disabled={busy}
        onInput={(e) => grow(e.currentTarget)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }} />
      <button className="chat-send" aria-label={t("ai_send")} title={t("ai_send")} disabled={busy}>{ICON_SEND}</button>
    </form>
  );
  const hero = (
    <div className="chat-hero">
      <span className="chat-hero-mark"><CopilotMark size={52} /></span>
      <h2>{t(product ? "as_hero" : "as_hero_photos")}</h2>
      <p>{t(product ? "as_hero_sub" : "as_hello_photos")}</p>
      {product ? composer : <button className={buttonVariants({ size: "sm" })} id="heroPhotos" onClick={pick}>{t("add_product_photos")}</button>}
      {product ? null : <input ref={files} type="file" accept="image/*" multiple hidden onChange={(e) => addPhotos(e.currentTarget.files)} />}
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
                {m.offer && i === msgs.length - 1 ? <ActBtn k="#chatOffer" id="chatOffer" className="pill dark sm chat-offer" onClick={run(m.offer, "#chatOffer")}>
                  {labelOf(m.offer)}{priceOf(m.offer) ? <span className="btn-price">{cr(priceOf(m.offer))}</span> : null}</ActBtn> : null}
                {m.chips && m.chips.length && i === msgs.length - 1 ? <div className="chat-chips">{m.chips.map((c) => <button key={c} type="button" className="chip" onClick={() => send(c)}>{c}</button>)}</div> : null}
              </div></div>
            ))}
            {busy ? <div className="chat-msg ai"><span className="chat-av"><CopilotMark size={26} thinking /></span><p className="chat-thinking" role="status">{t("as_thinking")}</p></div> : null}
          </div>
        </div>
        <div className="chat-foot">{composer}</div>
      </>}
    </aside>
  );
  return phone ? createPortal(box, document.body) : box;   // on a phone it covers the whole page, above the top bar
}

const ICON_CLIP = <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M20.5 11.5l-8.3 8.3a5 5 0 0 1-7.1-7.1l8.6-8.6a3.4 3.4 0 0 1 4.8 4.8l-8.6 8.6a1.7 1.7 0 0 1-2.4-2.4l7.9-7.9" /></svg>;
const ICON_SEND = <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 19V5M5.5 11.5L12 5l6.5 6.5" /></svg>;
