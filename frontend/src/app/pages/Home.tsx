// Home: the person's ads as reels (web/js/app.js: renderHome). A finished ad plays by itself with the sound
// off (the speaker button turns it on), and a click opens it big with its sound and the player's controls;
// an unfinished one opens its next step.
import { useEffect, useRef, useState } from "react";
import { api, fileOf, quiet } from "../../lib/api";
import { t } from "../../lib/i18n";
import type { AdSummary } from "../../lib/types";
import { useLang } from "../../lib/useLang";
import { adPath, go } from "../nav";
import { refreshSide } from "../session";
import { deleteAd, newAd } from "../shared/ads";
import { day } from "../shared/format";
import { openViewer } from "../shared/Viewer";
import { useMainClass } from "../slots";
import { SkelTiles } from "../shared/Skeleton";

const Speaker = ({ on }: { on: boolean }) => (
  <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />{on ? <path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" /> : <path d="M16 9.5l5 5M21 9.5l-5 5" />}
  </svg>
);
const Play = () => <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>;

export function Home() {
  useLang();
  useMainClass("home");
  const [list, setList] = useState<AdSummary[] | null>(null);

  const load = async () => {
    const l = await api<AdSummary[]>("/api/projects");
    refreshSide(l);
    setList(l);
  };
  useEffect(() => { quiet(load)(); }, []);

  const remove = async (a: AdSummary) => { if (await deleteAd(a.id, a.name)) await load().catch(() => {}); };

  return (
    <>
      <section className="hero">
        <h1>{t("home_title")}</h1>
        <p>{t("home_sub")}</p>
        <div className="hero-actions"><button className="pill dark" id="newAd" onClick={quiet(newAd)}>+ {t("new_ad")}</button></div>
      </section>
      <section className="ads"><h2>{t("your_ads")}</h2>
        {list ? <div className="reel-grid" id="adGrid">
          {list.length ? list.map((a) => <Reel key={a.id} a={a} onDelete={() => remove(a)} />) : <div className="empty">{t("no_ads")}</div>}
        </div> : <SkelTiles id="adGrid" />}
      </section>
    </>
  );
}

// The tiles on screen play (sound off); the others wait, so a long list stays light. Calm screen: none play.
const calm = () => document.documentElement.dataset.motion === "off";
let io: IntersectionObserver | null = null;
const watch = () => io ??= "IntersectionObserver" in window
  ? new IntersectionObserver((es) => es.forEach((e) => { const v = e.target as HTMLVideoElement; if (e.isIntersecting && !calm()) v.play().catch(() => {}); else v.pause(); }), { threshold: 0.6 })
  : null;

function Reel({ a, onDelete }: { a: AdSummary; onDelete: () => void }) {
  const n = a.done.filter(Boolean).length;
  const next = a.done.findIndex((d) => !d);
  const ready = !!a.video;                      // a finished video plays, even if a step was reopened since
  const vid = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(true);
  const [time, setTime] = useState("");

  useEffect(() => {
    const v = vid.current, o = watch();
    if (!v || !o) return;
    o.observe(v);
    return () => o.unobserve(v);
  }, []);

  const open = () => {
    if (!ready) { go(adPath(a.id)); return; }
    vid.current?.pause();
    openViewer([{ video: fileOf(a.id, a.video), title: a.name, lines: [a.brand, day(a.created)],
      actions: [{ label: t("open_ad"), dark: true, run: () => { go(adPath(a.id, a.done.length - 1)); } },
                { label: t("download"), run: () => { const l = document.createElement("a"); l.href = fileOf(a.id, a.video); l.download = `${a.name}.mp4`; l.click(); return true; } }] }]);
  };

  return (
    <article className={`reel ${ready ? "ready" : ""}` + (playing ? " playing" : "")} data-open={a.id} tabIndex={0} aria-label={a.name}
      onClick={(e) => { if (!(e.target as HTMLElement).closest("[data-del],[data-snd]")) open(); }}
      onKeyDown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) open(); }}>
      <div className="reel-media">{a.video
        ? <video ref={vid} src={`${fileOf(a.id, a.video)}#t=0.1`} muted={muted} loop playsInline preload="metadata"
            onLoadedMetadata={(e) => { const s = Math.round(e.currentTarget.duration || 0); if (s) setTime(`${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`); }}
            onPlaying={() => setPlaying(true)} onPause={() => setPlaying(false)} />
        : a.thumb ? <img src={fileOf(a.id, a.thumb)} alt="" loading="lazy" /> : <span className="reel-none">{t("no_preview")}</span>}</div>
      {ready ? <span className="reel-chip reel-time" hidden={!time}>{time}</span> : <span className="reel-chip">{t("step_of", { n: next + 1 })}</span>}
      {ready ? <>
        <span className="reel-play" aria-hidden="true"><Play /></span>
        <button className="reel-btn reel-snd" data-snd aria-label={t(muted ? "sound_on" : "sound_off")} onClick={(e) => {
          e.stopPropagation(); const v = vid.current!; const m = !muted; v.muted = m; setMuted(m); if (!m) v.play().catch(() => {});
        }}><Speaker on={!muted} /></button>
      </> : null}
      <button className="reel-btn reel-del" data-del={a.id} data-name={a.name} title={t("delete_ad")} aria-label={t("delete_ad")} onClick={onDelete}>✕</button>
      <div className="reel-foot"><h3>{a.name}</h3>
        {a.brand ? <p>{a.brand}</p> : null}<p className="reel-date">{day(a.created)}</p>
        {ready ? null : <div className="reel-steps" title={`${n}/${a.done.length}`}>{a.done.map((d, i) => <i key={i} className={d ? "on" : ""} />)}</div>}</div>
    </article>
  );
}
