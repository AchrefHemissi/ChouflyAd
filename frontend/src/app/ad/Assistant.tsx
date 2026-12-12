// The assistant's chat (#54): the seller talks, the AI fills the ad. Its changes land at once (the timeline and
// the cards follow), with one Undo. What costs credits (cutting a text into scenes, pictures, clips) is never
// done by the AI: it offers it, as a button with its price, and the seller taps it. The chat is free, with a
// daily limit. A message is about the selected scene unless the seller takes that off.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { buttonVariants } from "../../components/ui/button";
import { api, post, postJSON, quiet } from "../../lib/api";
import { currentLang, t } from "../../lib/i18n";
import { PRICE, cr } from "../shared/format";
import { clipPrice, clone, hasProduct, type Line, type Project, type Scene, type Sheet } from "./model";
import { leaveTo, needProduct, paid, render, saveScript, setOpen, setP, studioCur, useAd } from "./store";
import { ActBtn, ICON_SPARK, useView } from "./ui";

type Offer = { action: "plan"; text: string } | { action: "pictures" | "clips" } | { action: "picture" | "clip"; scene: number };
type Msg = { role: "user" | "ai"; text: string; chips?: string[]; offer?: Offer | null; done?: string[]; undone?: boolean; refused?: string; scene?: number | null };
type Chat = { messages: Msg[]; can_undo: boolean; project?: Project };

/** The ad as the server has it now: the timeline and every card follow (nothing is left unsaved). */
function landProject(P: Project) {
  setP(P);
  useAd.setState({ draft: P.script ? clone(P.script) : null, dirty: false });
  render();
}

export function Assistant({ folded, onToggle, phone }: { folded: boolean; onToggle: () => void; phone?: boolean }) {
  const { P, cfg } = useView();
  useAd((s) => s.open);                               // the selected scene
  const [chat, setChat] = useState<Chat | null>(null);
  const [busy, setBusy] = useState(false);
  const [about, setAbout] = useState(true);          // the message is about the selected scene
  const body = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const S = (P.script && P.script.scenes) || [];
  const cur = studioCur(S.length);

  useEffect(() => { setChat(null); quiet(async () => setChat(await api<Chat>(`/api/projects/${P.id}/assistant`)))(); }, [P.id]);
  useLayoutEffect(() => { body.current?.scrollTo({ top: body.current.scrollHeight }); }, [chat, busy, folded]);

  const land = (c: Chat) => { setChat({ messages: c.messages, can_undo: c.can_undo }); if (c.project) landProject(c.project); };
  const send = (text: string) => quiet(async () => {
    text = text.trim();
    if (!text || busy) return;
    const s = useAd.getState();
    if (s.dirty && !(await saveScript())) return;              // the AI works on the ad as the seller left it
    const scene = about && S.length ? cur + 1 : null;
    setChat((c) => ({ messages: [...(c?.messages || []), { role: "user", text, scene }], can_undo: !!c?.can_undo }));
    if (input.current) input.current.value = "";
    setBusy(true);
    try { land(await postJSON<Chat>(`/api/projects/${P.id}/assistant`, { message: text, scene, lang: currentLang() })); }
    catch (e) { setChat(await api<Chat>(`/api/projects/${P.id}/assistant`, {}, true).catch(() => chat)); throw e; }
    finally { setBusy(false); }
  })();
  const undo = quiet(async () => land(await post<Chat>(`/api/projects/${P.id}/assistant/undo`)));

  // what an offer costs, in the same numbers as the cards
  const nOpt = (cfg.credits && cfg.credits.image_options) || 1;
  const picPrice = ((cfg.credits && cfg.credits.scene_image) || PRICE().image || 0) * nOpt;
  const priceOf = (o: Offer): number => {
    if (o.action === "plan") return PRICE().plan || 2;
    if (o.action === "picture") return picPrice;
    if (o.action === "clip") return S[o.scene - 1] ? clipPrice(P, cfg, o.scene - 1) : 0;
    if (o.action === "pictures") return S.filter((s) => !s.image).length * picPrice;
    return S.reduce((n, s, j) => n + (s.image && !s.clip ? clipPrice(P, cfg, j) : 0), 0);
  };
  const labelOf = (o: Offer) => o.action === "plan" ? t("as_do_plan")
    : "scene" in o ? t(o.action === "picture" ? "as_do_picture" : "as_do_clip", { n: o.scene })
    : t(o.action === "pictures" ? "as_do_pictures" : "as_do_clips");
  const run = (o: Offer, k: string) => paid(k, async () => {
    if (!needProduct()) return;
    if (o.action === "plan") {           // the existing plan: its scenes are saved at once, then shown
      const sc = await postJSON<{ lines: Line[]; scenes: Scene[]; sheet?: Sheet; story?: string }>(`/api/projects/${P.id}/script/plan`, { text: o.text, lang: currentLang() });
      useAd.setState({ draft: { actor_prompt: "", sheet: sc.sheet, story: sc.story, lines: sc.lines, scenes: sc.scenes }, dirty: true });
      await saveScript(); setOpen(0); render(); return;
    }
    if (!("scene" in o)) await post(`/api/projects/${P.id}/${o.action === "pictures" ? "images" : "clips"}/all`);
    else { setOpen(o.scene - 1); await post(`/api/projects/${P.id}/scenes/${o.scene - 1}/${o.action === "picture" ? "image" : "clip"}`); }
  });

  // what the AI changed, written by code from the changes (so it never says what didn't happen)
  const doneText = (d: string) => {
    const [what, n] = d.split(":");
    return what === "kind" && isNaN(+n) ? t("as_done_kind_ad", { k: t("fmt_" + n) }) : t("as_done_" + what, { n });
  };

  if (folded) return (
    <aside className="chat folded" aria-label={t("ai_title")}>
      <button className="chat-fab" id="chatOpen" aria-label={t("ai_open")} title={t("ai_open")} aria-expanded={false} onClick={onToggle}>{ICON_SPARK}</button>
    </aside>
  );
  const msgs = chat ? chat.messages : [];
  const lastDone = msgs.reduce((k, m, i) => (m.role === "ai" && m.done && m.done.length && !m.undone ? i : k), -1);
  const hello = !hasProduct(P) ? [] : [t("as_chip_for_me"), t("as_chip_my_text"), t("fmt_try_on"), t("fmt_review"), t("fmt_offer")];
  const box = (
    <aside className={`chat ${phone ? "chat-phone" : ""}`} aria-label={t("ai_title")}>
      <div className="chat-head">{ICON_SPARK}<b>{t("ai_title")}</b>
        <button className="icon-btn chat-fold" id="chatFold" aria-label={t(phone ? "close" : "ai_fold")} title={t(phone ? "close" : "ai_fold")} aria-expanded onClick={onToggle}>{phone ? "✕" : "›"}</button></div>
      <div className="chat-body" role="log" aria-live="polite" ref={body}>
        {chat && !msgs.length ? <div className="chat-msg ai">
          <p className="chat-bubble ai">{t(hasProduct(P) ? "as_hello" : "as_hello_photos")}</p>
          {hasProduct(P) ? <div className="chat-chips">{hello.map((c) => <button key={c} className="chip" onClick={() => send(c)}>{c}</button>)}</div>
            : <button className={buttonVariants({ size: "sm" })} onClick={() => leaveTo("product")}>{t("add_product_photos")}</button>}
        </div> : null}
        {msgs.map((m, i) => (
          <div key={i} className={`chat-msg ${m.role}`}>
            {m.role === "user" && m.scene ? <span className="chat-about">{t("as_about", { n: m.scene })}</span> : null}
            <p className={`chat-bubble ${m.role}`} dir="auto">{m.text}</p>
            {m.done && m.done.length ? <ul className={`chat-done ${m.undone ? "undone" : ""}`}>{m.done.map((d) => <li key={d}>{doneText(d)}</li>)}</ul> : null}
            {m.undone ? <p className="muted small">{t("as_undone")}</p> : null}
            {m.refused ? <p className="warn small">{t("as_refused")}</p> : null}
            {i === lastDone && chat!.can_undo ? <button className="link" id="chatUndo" onClick={undo}>{t("as_undo")}</button> : null}
            {m.offer && i === msgs.length - 1 ? <ActBtn k="#chatOffer" id="chatOffer" className="pill dark sm chat-offer" onClick={run(m.offer, "#chatOffer")}>
              {labelOf(m.offer)}{priceOf(m.offer) ? <span className="btn-price">{cr(priceOf(m.offer))}</span> : null}</ActBtn> : null}
            {m.chips && m.chips.length && i === msgs.length - 1 ? <div className="chat-chips">{m.chips.map((c) => <button key={c} className="chip" onClick={() => send(c)}>{c}</button>)}</div> : null}
          </div>
        ))}
        {busy ? <p className="chat-bubble ai chat-typing" aria-label={t("working")}><span /><span /><span /></p> : null}
      </div>
      {S.length && about ? <div className="chat-ctx"><span>{t("as_about", { n: cur + 1 })}</span>
        <button className="icon-btn" aria-label={t("as_about_off")} title={t("as_about_off")} onClick={() => setAbout(false)}>✕</button></div>
        : S.length ? <div className="chat-ctx off"><button className="link" onClick={() => setAbout(true)}>{t("as_about_on", { n: cur + 1 })}</button></div> : null}
      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(input.current?.value || ""); }}>
        <input ref={input} dir="auto" aria-label={t("ai_ph")} placeholder={t("ai_ph")} maxLength={2000} disabled={busy} />
        <button className={buttonVariants({ size: "sm" })} disabled={busy}>{t("ai_send")}</button>
      </form>
    </aside>
  );
  return phone ? createPortal(box, document.body) : box;   // on a phone it covers the whole page, above the top bar
}
