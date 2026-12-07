// An ad, step by step (web/js/app.js: route, openAd, renderAd, renderFoot, drawLayout, fitTopLine).
// #<ad>/<n> opens step n; a step opens once the steps before it are done. The top bar shows the ad's name,
// the steps and, in the studio, the whole ad's actions and the layout buttons.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { putJSON, quiet, store } from "../../lib/api";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";
import { BarMid, useMain, useMainClass } from "../slots";
import { LAST_STEP, STEP_KEYS, STEP_TINT, progress, reachable, type Project } from "./model";
import { closeAd, goHome, goStep, leaveTo, openAd, render, saveScript, setP, stopRecorder, useAd } from "./store";
import { Stage, Timeline } from "./Studio";
import { Actor, Place } from "./steps/Cast";
import { Product } from "./steps/Product";
import { Scenes } from "./steps/Scenes";
import { Script } from "./steps/Script";
import { Video } from "./steps/Video";
import { Voice } from "./steps/Voice";
import { AdBarSlot, LAY_ICONS, useView } from "./ui";

export function AdPage({ id, n }: { id: string; n: number | null }) {
  // the address changed: the same ad (another step, if it can open), or another ad
  useEffect(() => {
    const s = useAd.getState();
    if (s.P && s.P.id === id) {
      const want = n !== null ? n : s.step;
      if (want !== s.step && reachable(s.P, want)) { useAd.setState({ step: want }); render(); return; }
      if (want === s.step) { render(); return; }
    }
    quiet(openAd)(id, n);
  }, [id, n]);
  useEffect(() => () => closeAd(), []);

  const ready = useAd((s) => !!s.P && s.P.id === id);
  return ready ? <Ad /> : null;
}

function layHidden(): { insp?: boolean; tl?: boolean } { try { return JSON.parse(store.get("studio_hide") || "{}"); } catch (_) { return {}; } }

function Ad() {
  const lang = useLang((s) => s.lang);
  const { P, step, key, studio } = useView();
  const rev = useAd((s) => s.rev);
  useMainClass(studio ? "ad studio-on" : "ad");
  const [hide, setHide] = useState(layHidden);
  const [adbar, setAdbar] = useState<HTMLElement | null>(null);

  // a new frame (another ad, another step, the studio turning on or off) starts at the top
  const frame = `${P.id}|${step}|${studio}`;
  useEffect(() => { stopRecorder(); window.scrollTo({ top: 0 }); }, [frame]);
  // a new language draws everything again (the step from the draft as it is now); the top bar too, where
  // "Make the video" waits for the studio to draw it
  const first = useRef(true);
  useLayoutEffect(() => { if (first.current) { first.current = false; return; } useAd.setState({ finalCta: false }); render(); }, [lang]);

  // The ad's top line (name, steps, actions): when all the step names don't fit, the steps show their number
  // only (their name on hover) and the current one its name, in the room of the widest name. Decided from the
  // bar's width and a fixed room for each side, never from the step on screen: the steps don't move.
  useLayoutEffect(() => {
    const fit = () => {
      const bar = document.getElementById("barMid"), steps = document.getElementById("steps");
      if (!bar || !steps) return;
      bar.classList.remove("tight");
      bar.classList.add("measuring");
      const widest = Math.max(0, ...[...steps.querySelectorAll<HTMLElement>(".st .l")].map((l) => l.getBoundingClientRect().width));
      const full = steps.scrollWidth;
      bar.classList.remove("measuring");
      steps.style.setProperty("--l-w", `${Math.ceil(widest)}px`);
      const css = getComputedStyle(bar);
      // the full names only when they still fit in the middle of the bar
      const side = Math.max(parseFloat(css.getPropertyValue("--title-w") || "0"), parseFloat(css.getPropertyValue("--right-w") || "0"));
      const room = bar.clientWidth - 2 * side - 2 * (parseFloat(css.columnGap) || 0);
      const over = innerWidth > 900 && full > room;
      if (over) bar.classList.add("tight");
      if (useMain.getState().tight !== over) useMain.setState({ tight: over });
    };
    const soon = () => requestAnimationFrame(fit);
    soon();
    addEventListener("resize", soon); addEventListener("fit-top-line", fit);
    return () => { removeEventListener("resize", soon); removeEventListener("fit-top-line", fit); };
  });
  useEffect(() => () => useMain.setState({ tight: false }), []);

  const toggleLay = (k: "insp" | "tl") => { const now = layHidden(); now[k] = !now[k]; store.set("studio_hide", JSON.stringify(now)); setHide(now); };
  const Body = [Product, Script, Voice, Actor, Place, Scenes, Video][step];
  // Product is drawn again from scratch like the old page (what is typed comes from the ad again)
  const body = <Body key={key === "product" ? `p${rev}` : key} />;

  return (
    <AdBarSlot.Provider value={adbar}>
      <BarMid>
        <div className="ad-title"><button className="pill ghost sm" id="backHome" onClick={goHome}>{t("my_ads")}</button>
          <AdName P={P} /></div>
        <Steps />
        <div className="bar-right"><div className="adbar" id="adbar" role="toolbar" aria-label={t("whole_ad")} ref={setAdbar} /><FinalCta />
          <div className="lay" id="lay" role="group" aria-label={t("lay_title")}>{studio ? (["insp", "tl"] as const).map((k) => {
            const label = t(hide[k] ? "lay_show_" + k : "lay_hide_" + k);
            return <button key={k} className={`lay-btn ${hide[k] ? "" : "on"}`} data-lay={k} aria-pressed={!hide[k]} title={label} aria-label={label} onClick={() => toggleLay(k)}>{LAY_ICONS[k]}</button>;
          }) : null}</div></div>
      </BarMid>
      {studio ? (
        <div className={"studio" + (hide.insp ? " no-insp" : "") + (hide.tl ? " no-tl" : "")}>
          <section className="stage" id="stage" aria-live="polite"><Stage /></section>
          <aside className="insp" id="card"><div className="insp-head"><h1>{t("title_" + key)}</h1><p>{t("intro_" + key)}</p></div>
            <div className="insp-body" id="body">{body}</div><div className="insp-foot card-foot" id="foot" /></aside>
          <div className="tlbar" id="tlbar"><div id="tlwrap"><Timeline edit={key === "script"} /></div></div>
        </div>
      ) : (
        <section className={`card tint-${STEP_TINT[step]}`} id="card">
          <div className="card-head">
            <h1>{t("title_" + key)}</h1><p>{t("intro_" + key)}</p></div>
          <div className="card-body" id="body">{body}</div>
          <div className="card-foot" id="foot"><Foot /></div>
        </section>
      )}
    </AdBarSlot.Provider>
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

function Steps() {
  const { P, step } = useView();
  const { done, busy } = progress(P);
  return (
    <nav className="steps" id="steps" aria-label={t("steps")}>{STEP_KEYS.map((k, i) => (
      <button key={k} className={`st ${done[i] ? "done" : ""} ${i === step ? "now" : ""} ${busy[i] ? "busy" : ""} ${k === "video" && !done[i] && i !== step && reachable(P, i) ? "ready" : ""}`}
        data-go={i} disabled={!reachable(P, i)} title={t("step_" + k)} onClick={() => leaveTo(i)}>
        <span className="n">{done[i] ? "✓" : i + 1}</span><span className="l">{t("step_" + k)}</span></button>
    ))}</nav>
  );
}

function FinalCta() {
  const on = useAd((s) => s.finalCta);
  return <div id="finalCta">{on ? <button className="pill dark sm final-go" id="finalGo" onClick={() => leaveTo(STEP_KEYS.indexOf("video"))}>{t("final_go")}</button> : null}</div>;
}

function Foot() {
  const { P, step, key, draft } = useView();
  const dirty = useAd((s) => s.dirty);
  const { done } = progress(P);
  const isScript = step === 1;
  const canNext = isScript ? !!(draft && draft.scenes.length) : done[step];
  const last = step === LAST_STEP;
  const next = quiet(async () => {
    if (isScript && dirty && !(await saveScript())) return;
    goStep(step + 1);
  });
  return (
    <>
      {step > 0 ? <button className="pill ghost" id="prev" onClick={() => leaveTo(step - 1)}>{t("back")}</button> : <span></span>}
      <span className="foot-hint">{!canNext && !last ? t("hint_" + key) : ""}</span>
      {last ? <button className="pill ghost" id="toHome" onClick={goHome}>{t("my_ads")}</button>
        : <button className="pill dark" id="next" disabled={!canNext} onClick={next}>{isScript && dirty ? t("save_continue") : t("continue")}</button>}
    </>
  );
}
