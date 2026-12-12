// 7 · Video (web/js/app.js: renderVideo): the ad playing live, its options, the music, download.
// Decision 010: the live preview is always what's shown; the MP4 is built only to download it, and only when
// the last one no longer matches the ad (final.fresh).
import { lazy, Suspense, useEffect, useState } from "react";
import { api, del, post, putJSON, quiet } from "../../../lib/api";
import { ErrLine } from "../../../components/ErrLine";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import type { Project } from "../model";
import { act, render, setP } from "../store";
import { ActBtn, Badge, ICON_AMB, ICON_CC, ICON_END, useView } from "../ui";

// The whole ad playing live (Remotion), before it is put together. Loaded with this step only.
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
  const [want, setWant] = useState(false);        // Download pressed: give the file once it is built
  const name = `${P.name || "ad"}.mp4`;
  const save = (rel: string) => { const a = document.createElement("a"); a.href = file(rel); a.download = name; a.click(); };
  useEffect(() => {     // the new file is there: download it once
    if (want && f.st === "done" && f.video && f.fresh) { setWant(false); save(f.video); }
  }, [want, f.st, f.video, f.fresh]);   // eslint-disable-line react-hooks/exhaustive-deps
  const download = act("#download", async () => {
    setWant(true);
    try { await post(`/api/projects/${P.id}/final`); } catch (e) { setWant(false); throw e; }   // not started: say why
  });
  const addMusic = quiet(async (files: FileList | null) => {
    if (!files || !files[0]) return;
    const fd = new FormData(); fd.append("audio", files[0]);
    setP(await api<Project>(`/api/projects/${P.id}/music`, { method: "POST", body: fd })); render(); toast(t("music_added"));
  });
  const noMusic = quiet(async () => { setP(await del<Project>(`/api/projects/${P.id}/music`)); render(); toast(t("music_removed")); });
  return (
    <div className="final">
      <div className="player"><Suspense fallback={<div className="frame tall"><span>…</span></div>}><LivePreview P={P} file={file} subtitles={!!cfg.subtitles} /></Suspense></div>
      <div className="final-side">
        <div className="row">
          {f.video && f.fresh ? <a className="pill dark" id="download" href={file(f.video)} download={name}>{t("download")}</a>
            : <ActBtn k="#download" className="pill dark" id="download" disabled={f.st === "running"} onClick={download}>{t("download")}</ActBtn>}
          {f.st === "running" ? <span className="muted">{t("preparing_video")}</span> : null}
          {f.st === "error" ? <Badge s={f.st} /> : null}</div>
        <ErrLine err={f.err} />
        <div className="opt-list" role="group" aria-label={t("opt_title")}>
          {cfg.subtitles ? <OptRow P={P} k="captions" icon={ICON_CC} title={t("opt_captions")} sub={t("opt_captions_sub")} /> : null}
          <OptRow P={P} k="end_card" icon={ICON_END} title={t("opt_end_card")} sub={t("opt_end_card_sub", { brand: P.brand || t("opt_your_brand") })} />
          <OptRow P={P} k="ambience" icon={ICON_AMB} title={t("opt_ambience")} sub={t("opt_ambience_sub")} />
        </div>
        {cfg.music ? <div className="music">{P.music ? <><span>♪ {P.music.split("/").pop()}</span><button className="link" id="noMusic" onClick={noMusic}>{t("remove")}</button></>
          : <label className="link file-link">+ {t("add_music")}<input type="file" id="music" accept="audio/*" onChange={(e) => addMusic(e.target.files)} /></label>}
          <small className="muted">{t("music_rights")}</small></div> : null}
        <p className="muted">{t("label_ai")}</p>
      </div>
    </div>
  );
}
