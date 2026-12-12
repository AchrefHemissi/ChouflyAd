// 7 · Video (web/js/app.js: renderVideo): make the final video, its options, the music, download.
import { lazy, Suspense, useState } from "react";
import { api, del, post, putJSON, quiet } from "../../../lib/api";
import { ErrLine } from "../../../components/ErrLine";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import type { Project } from "../model";
import { act, render, setP } from "../store";
import { ActBtn, Badge, ICON_AMB, ICON_CC, ICON_END, useView } from "../ui";

// Remotion trial (#20): the whole ad playing live, before it is put together. Loaded only when opened.
const LivePreview = lazy(() => import("../preview/LivePreview"));

// Video options: a row with an icon, a title, one line about it, and a switch.
function OptRow({ P, k, icon, title, sub }: { P: Project; k: "captions" | "end_card" | "ambience"; icon: React.ReactNode; title: string; sub: string }) {
  return (
    <label className="opt-row">
      <span className="opt-ic">{icon}</span>
      <span className="opt-txt"><b>{title}</b><small>{sub}</small></span>
      <input type="checkbox" className="sw" role="switch" data-opt={k} defaultChecked={P[k] !== false} onChange={quiet(async (e: React.ChangeEvent<HTMLInputElement>) => {
        const x = e.currentTarget;
        x.disabled = true;
        try { setP(await putJSON<Project>(`/api/projects/${P.id}`, { [k]: x.checked })); toast(t("opt_saved")); }
        catch (_) { x.checked = !x.checked; }        // not saved: show the real state
        finally { x.disabled = false; }
      })} />
    </label>
  );
}

export function Video() {
  const { P, cfg, file } = useView();
  const f = P.final;
  const [live, setLive] = useState(false);
  const addMusic = quiet(async (files: FileList | null) => {
    if (!files || !files[0]) return;
    const fd = new FormData(); fd.append("audio", files[0]);
    setP(await api<Project>(`/api/projects/${P.id}/music`, { method: "POST", body: fd })); render(); toast(t("music_added"));
  });
  const noMusic = quiet(async () => { setP(await del<Project>(`/api/projects/${P.id}/music`)); render(); toast(t("music_removed")); });
  return (
    <div className="final">
      <div><div className="seg" role="radiogroup" aria-label={t("live_preview")} style={{ marginBottom: 10 }}>
        <button role="radio" aria-checked={!live} onClick={() => setLive(false)}>{t("final_video")}</button>
        <button role="radio" aria-checked={live} data-live-preview onClick={() => setLive(true)}>{t("live_preview")}</button></div>
      <div className="player">{live ? <Suspense fallback={<div className="frame tall"><span>…</span></div>}><LivePreview P={P} file={file} subtitles={!!cfg.subtitles} /></Suspense> : f.video ? <video src={file(f.video)} controls playsInline preload="metadata" /> : <div className="frame tall"><span>{f.st === "running" ? t("working") + "…" : t("video_here")}</span></div>}</div></div>
      <div className="final-side">
        <div className="row">
          <ActBtn k="#build" className="pill dark" id="build" disabled={f.st === "running"} onClick={act("#build", () => post(`/api/projects/${P.id}/final`))}>{f.video ? t("build_again") : t("build")}</ActBtn>
          {f.video ? <a className="pill ghost" href={file(f.video)} download={`${P.name || "ad"}.mp4`}>{t("download")}</a> : null}
          <Badge s={f.st} /></div>
        <ErrLine err={f.err} />
        <div className="opt-list" role="group" aria-label={t("opt_title")}>
          {cfg.subtitles ? <OptRow P={P} k="captions" icon={ICON_CC} title={t("opt_captions")} sub={t("opt_captions_sub")} /> : null}
          <OptRow P={P} k="end_card" icon={ICON_END} title={t("opt_end_card")} sub={t("opt_end_card_sub", { brand: P.brand || t("opt_your_brand") })} />
          <OptRow P={P} k="ambience" icon={ICON_AMB} title={t("opt_ambience")} sub={t("opt_ambience_sub")} />
        </div>
        <p className="muted opt-note">{t("opt_rebuild")}</p>
        {cfg.music ? <div className="music">{P.music ? <><span>♪ {P.music.split("/").pop()}</span><button className="link" id="noMusic" onClick={noMusic}>{t("remove")}</button></>
          : <label className="link file-link">+ {t("add_music")}<input type="file" id="music" accept="audio/*" onChange={(e) => addMusic(e.target.files)} /></label>}
          <small className="muted">{t("music_rights")}</small></div> : null}
        <p className="muted">{t("label_ai")}</p>
      </div>
    </div>
  );
}
