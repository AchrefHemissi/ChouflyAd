// The whole video's parts of the editor: Export in the top bar, the video's options (in the Ad card), the music.
// Decision 010: the live preview is always what's shown; the MP4 is built only to download it, and only when
// the last one no longer matches the ad (final.fresh).
import { useEffect, useState } from "react";
import { api, del, post, putJSON, quiet } from "../../../lib/api";
import { ErrLine } from "../../../components/ErrLine";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import type { Project } from "../model";
import { act, render, setP } from "../store";
import { buttonVariants } from "../../../components/ui/button";
import { ActBtn, ICON_AMB, ICON_CC, ICON_DOWNLOAD, ICON_END, useView } from "../ui";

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

/** Export, in the top bar: builds the MP4 on the server, then downloads it; when nothing changed since the last
 *  build, the file downloads at once. No credits, so no price. */
export function ExportButton() {
  const { P, file } = useView();
  const f = P.final;
  const [want, setWant] = useState(false);        // Export pressed: give the file once it is built
  const name = `${P.name || "ad"}.mp4`;
  const save = (rel: string) => { const a = document.createElement("a"); a.href = file(rel); a.download = name; a.click(); };
  useEffect(() => {     // the new file is there: download it once
    if (want && f.st === "done" && f.video && f.fresh) { setWant(false); save(f.video); }
  }, [want, f.st, f.video, f.fresh]);   // eslint-disable-line react-hooks/exhaustive-deps
  const scenes = (P.script && P.script.scenes) || [];
  const ready = scenes.length > 0 && scenes.every((s) => s.clip);
  const exportIt = act("#download", async () => {
    setWant(true);
    try { await post(`/api/projects/${P.id}/final`); } catch (e) { setWant(false); throw e; }   // not started: say why
  });
  const running = f.st === "running";
  return (
    <div className="export" id="export">
      {running ? <span className="muted small export-note" role="status">{t("preparing_video")}</span> : null}
      {f.video && f.fresh ? <a id="download" className={buttonVariants({ size: "sm" }) + " export-btn"} href={file(f.video)} download={name}>{ICON_DOWNLOAD}<span>{t("export")}</span></a>
        : <ActBtn k="#download" id="download" className={buttonVariants({ size: "sm" }) + " export-btn"} disabled={running || !ready} title={ready ? "" : t("export_needs_clips")} onClick={exportIt}>{ICON_DOWNLOAD}<span>{t("export")}</span></ActBtn>}
    </div>
  );
}

/** The video's options (captions, end card, the place's sound), for the Ad card. */
export function VideoOptions() {
  const { P, cfg } = useView();
  const f = P.final;
  return (
    <>
      {f.st === "error" ? <ErrLine err={f.err || "err_try_again"} /> : null}
      <div className="opt-list" role="group" aria-label={t("opt_title")}>
        {cfg.subtitles ? <OptRow P={P} k="captions" icon={ICON_CC} title={t("opt_captions")} sub={t("opt_captions_sub")} /> : null}
        <OptRow P={P} k="end_card" icon={ICON_END} title={t("opt_end_card")} sub={t("opt_end_card_sub", { brand: P.brand || t("opt_your_brand") })} />
        <OptRow P={P} k="ambience" icon={ICON_AMB} title={t("opt_ambience")} sub={t("opt_ambience_sub")} />
      </div>
      <p className="muted small">{t("label_ai")}</p>
    </>
  );
}

/** The Music card: the ad's music, under every scene. */
export function Music() {
  const { P, cfg } = useView();
  const addMusic = quiet(async (files: FileList | null) => {
    if (!files || !files[0]) return;
    const fd = new FormData(); fd.append("audio", files[0]);
    setP(await api<Project>(`/api/projects/${P.id}/music`, { method: "POST", body: fd })); render(); toast(t("music_added"));
  });
  const noMusic = quiet(async () => { setP(await del<Project>(`/api/projects/${P.id}/music`)); render(); toast(t("music_removed")); });
  if (!cfg.music) return <p className="muted">{t("music_off")}</p>;
  return (
    <div className="music">{P.music ? <><span>♪ {P.music.split("/").pop()}</span><button className="link" id="noMusic" onClick={noMusic}>{t("remove")}</button></>
      : <label className="link file-link">+ {t("add_music")}<input type="file" id="music" accept="audio/*" onChange={(e) => addMusic(e.target.files)} /></label>}
      <small className="muted">{t("music_rights")}</small></div>
  );
}
