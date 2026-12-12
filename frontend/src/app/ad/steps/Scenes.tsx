// 6 · Scenes (web/js/app.js: renderScenes): each scene's picture (its first frame: actor, product, place),
// then its clip made from that picture. In the studio the right panel shows the chosen scene's two steps; on a
// phone the timeline sits above the open scene.
import { post, quiet } from "../../../lib/api";
import { ErrLine } from "../../../components/ErrLine";
import { t } from "../../../lib/i18n";
import { confirmBox } from "../../confirm";
import { PRICE, cr } from "../../shared/format";
import { clipPrice, picOutdated } from "../model";
import { AdBar, ActBtn, Badge, CHECK_SM, ICON_PLAY, useView } from "../ui";
import { paid, refresh, render, studioCur, studioGo, useAd } from "../store";
import { Timeline } from "../Studio";

export function Scenes() {
  const { P, studio, cfg, file } = useView();
  const stageView = useAd((s) => s.stageView);
  useAd((s) => s.open);
  const L = P.script!.lines, S = P.script!.scenes;
  // same rule as the server (credits.waits_for_clip): a product shot after a talking scene starts from the
  // end of that scene's video, so its picture comes by itself once that video is made
  const chain = cfg.chain_product_shots !== false;
  const waits = (j: number) => chain && j > 0 && S[j].type === "broll" && S[j - 1].type === "talking" && !S[j].image && !S[j - 1].clip;
  const missingImg = S.filter((s, j) => !s.image && s.st_image !== "running" && !waits(j)).length;
  const missingClip = S.filter((s) => s.image && !s.clip && s.st_clip !== "running").length;
  const phase = S.every((s, j) => s.image || waits(j)) ? 2 : 1;
  // same rules as the server (credits.anchor / shares_anchor)
  const A = Math.max(0, S.findIndex((s) => s.type === "talking"));
  const shares = (j: number) => S[j].type === "talking" && j !== A && !(S[j].image_prompt || "").trim();
  const nOpt = (cfg.credits && cfg.credits.image_options) || 1;
  const imgPrice = (j: number) => (shares(j) ? 0 : ((cfg.credits && cfg.credits.scene_image) || PRICE().image) * nOpt);
  const cp = (j: number) => clipPrice(P, cfg, j);
  const imgCost = S.reduce((n, s, j) => n + (!s.image && s.st_image !== "running" && !waits(j) ? imgPrice(j) : 0), 0);
  const clipCost = S.reduce((n, s, j) => n + (s.image && !s.clip && s.st_clip !== "running" ? cp(j) : waits(j) ? imgPrice(j) + cp(j) : 0), 0);
  const cur = studioCur(S.length);

  const makeImg = (j: number) => paid(`[data-img="${j}"]`, () => post(`/api/projects/${P.id}/scenes/${j}/image`));
  const makeClip = (j: number) => paid(`[data-clip="${j}"]`, () => post(`/api/projects/${P.id}/scenes/${j}/clip`));
  const setView = (v: "img" | "clip") => { useAd.setState({ stageView: v }); render(); };
  const pick = (j: number, k: number, on: boolean) => quiet(async () => {
    if (on) return;
    const s = P.script!.scenes[j];
    if (s.clip && !(await confirmBox(t("pick_q"), t("pick_text"), t("pick_ok")))) return;
    await post(`/api/projects/${P.id}/scenes/${j}/pick/${k}`); await refresh();
  });
  const pickRow = (j: number, disabled: boolean) => {
    const s = S[j];
    return (s.options || []).length > 1 ? <div className="pick-row" role="radiogroup" aria-label={t("pick_image")}>
      <span className="muted pick-label">{t("pick_image")}</span>
      {s.options!.map((o, k) => <button key={k} role="radio" className="pick-opt" aria-checked={o === s.image} data-pick={j} data-k={k} disabled={disabled} aria-label={t("option_n", { n: k + 1 })} onClick={pick(j, k, o === s.image)}>
        <img src={file(o)} alt="" /></button>)}</div> : null;
  };

  // a phone: the open scene, with its picture and clip side by side
  const scene = (j: number) => {
    const s = S[j];
    const line = s.line !== null ? L[s.line] : null;
    const needVoice = s.type === "talking" && !(line && line.converted);
    return (
      <article className="scene open">
        <div className="sc-top"><b>{t("scene_n_of", { n: j + 1, m: S.length })}</b><span className={`kind ${s.type}`}>{s.type === "talking" ? t("talking") : t("broll")}</span>
          <span className="spacer" /><button className="icon-btn" data-scene-go="-1" disabled={j === 0} aria-label={t("prev_scene")} onClick={() => studioGo(cur - 1)}>‹</button><button className="icon-btn" data-scene-go="1" disabled={j === S.length - 1} aria-label={t("next_scene")} onClick={() => studioGo(cur + 1)}>›</button></div>
        <p className="said" dir="auto">{line ? line.text : <span className="muted">{t("no_voice")}, {s.duration} s</span>}</p>
        <div className="media">
          <div className="frame">{s.image ? <img src={file(s.image)} alt={`${t("scene")} ${j + 1}`} /> : <span>{s.st_image === "running" ? t("working") + "…" : waits(j) ? t("waits_clip", { n: j }) : t("image")}</span>}</div>
          <div className="frame">{s.clip ? <video src={file(s.clip)} controls muted playsInline preload="metadata" /> : <span>{s.st_clip === "running" ? t("working") + "…" : t("clip")}</span>}</div>
        </div>
        {pickRow(j, s.st_image === "running" || s.st_clip === "running")}
        <div className="sc-acts">
          <span>{shares(j) && s.image ? <span className="muted">{t("same_as_anchor", { n: A + 1 })}</span> :
            <ActBtn k={`[data-img="${j}"]`} className="link" data-img={j} disabled={s.st_image === "running" || (j !== A && !S[A].image)}
              title={j !== A && !S[A].image ? t("err_anchor_first", { n: A + 1 }) : ""} onClick={makeImg(j)}>
              {shares(j) ? t("use_anchor", { n: A + 1 }) : <>{nOpt > 1 ? t(s.image ? "redo_images_n" : "make_images_n", { n: nOpt }) : (s.image ? t("redo_image") : t("make_image"))}<small className="price">{cr(imgPrice(j))}</small></>}</ActBtn>}<Badge s={s.st_image} /></span>
          <span><ActBtn k={`[data-clip="${j}"]`} className="link" data-clip={j} disabled={!s.image || s.st_clip === "running" || needVoice}
            title={!s.image ? t("need_image") : needVoice ? t("need_voice") : ""} onClick={makeClip(j)}>{s.clip ? t("redo_clip") : t("make_clip")}<small className="price">{cr(cp(j))}</small></ActBtn><Badge s={s.st_clip} /></span>
        </div>
        <ErrLine err={s.err} /></article>
    );
  };

  // the studio's panel for one scene: 1, its picture (the first frame: actor, product, place); 2, its clip,
  // made from that picture. Each with what it is, where it is, and one clear button.
  const pipeline = (j: number) => {
    const s = S[j];
    const line = s.line !== null ? L[s.line] : null;
    const needVoice = s.type === "talking" && !(line && line.converted);
    const imgRun = s.st_image === "running", clipRun = s.st_clip === "running";
    const anchorFirst = j !== A && !S[A].image && !shares(j);
    const imgLabel = shares(j) ? t("use_anchor", { n: A + 1 }) : nOpt > 1 ? t(s.image ? "redo_images_n" : "make_images_n", { n: nOpt }) : t(s.image ? "redo_image" : "make_image");
    const st1 = s.image ? "done" : "now", st2 = s.clip ? "done" : s.image ? "now" : "locked";
    const why2 = !s.image ? t("pipe_needs_pic") : needVoice ? t("need_voice") : "";
    const fail = <span className="pn fail" title={t("st_error")} aria-label={t("st_error")}>✕</span>;
    return (
      <div className="pipe">
        <section className={`pipe-step ${st1}`}>
          <div className="pipe-head">{s.st_image === "error" ? fail : <span className="pn">{s.image ? CHECK_SM : "1"}</span>}<b>{t("pipe_pic")}</b>{s.st_image === "error" ? null : <Badge s={s.st_image} />}</div>
          {picOutdated(P, s) ? <p className="pipe-old">{t("pic_outdated")}</p> : null}
          <p className="pipe-sub">{t(s.type === "talking" ? "pipe_pic_sub" : "pipe_pic_sub_broll")}</p>
          <button className={`pipe-thumb ${stageView === "img" ? "on" : ""}`} data-view="img" disabled={!s.image} aria-label={t("view_picture")} onClick={() => setView("img")}>
            {s.image ? <img src={file(s.image)} alt="" /> : <span>{imgRun ? t("working") + "…" : waits(j) ? t("waits_clip", { n: j }) : t("pipe_none")}</span>}</button>
          {pickRow(j, imgRun || clipRun)}
          {shares(j) && s.image ? <p className="muted small">{t("same_as_anchor", { n: A + 1 })}</p>
            : waits(j) ? null : <>
              <ActBtn k={`[data-img="${j}"]`} className={`pill ${s.image ? "ghost" : "dark"} sm pipe-btn`} data-img={j} disabled={imgRun || anchorFirst} onClick={makeImg(j)}>{imgLabel}{imgPrice(j) ? <span className="btn-price">{cr(imgPrice(j))}</span> : null}</ActBtn>
              {anchorFirst ? <p className="muted small">{t("err_anchor_first", { n: A + 1 })}</p> : null}</>}
        </section>
        <div className="pipe-arrow" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 4v15M6 13l6 6 6-6" /></svg>{t("pipe_then")}</div>
        <section className={`pipe-step ${st2}`}>
          <div className="pipe-head">{s.st_clip === "error" ? fail : <span className="pn">{s.clip ? CHECK_SM : "2"}</span>}<b>{t("pipe_clip")}</b>{s.st_clip === "error" ? null : <Badge s={s.st_clip} />}</div>
          {s.outdated?.video && !picOutdated(P, s) ? <p className="pipe-old">{t("clip_outdated")}</p> : null}
          <p className="pipe-sub">{t(s.type === "talking" ? "pipe_clip_sub" : "pipe_clip_sub_broll")}</p>
          <button className={`pipe-thumb ${stageView === "clip" ? "on" : ""}`} data-view="clip" disabled={!s.clip} aria-label={t("view_clip")} onClick={() => setView("clip")}>
            {s.clip ? <><video src={file(s.clip)} muted playsInline preload="metadata" /><span className="pipe-play">{ICON_PLAY}</span></> : <span>{clipRun ? t("working") + "…" : why2 || t("pipe_none")}</span>}</button>
          <ActBtn k={`[data-clip="${j}"]`} className={`pill ${s.image && !s.clip ? "dark" : "ghost"} sm pipe-btn`} data-clip={j} disabled={!s.image || clipRun || needVoice} onClick={makeClip(j)}>{t(s.clip ? "redo_clip" : "make_clip")}<span className="btn-price">{cr(cp(j))}</span></ActBtn>
        </section>
        <ErrLine err={s.err} />
      </div>
    );
  };

  const phases = (
    <div className="phases">
      <div className={`phase ${phase === 1 ? "now" : "done"}`}><span className="pn">{phase === 1 ? "1" : CHECK_SM}</span><span className="pt">{t("phase_images")}</span>
        <ActBtn k="#allImg" className={`pill ${phase === 1 ? "dark" : "ghost"} sm`} id="allImg" disabled={!missingImg} onClick={paid("#allImg", () => post(`/api/projects/${P.id}/images/all`))}>{missingImg ? <>{t("make_n_images", { n: missingImg })}<span className="btn-price">{cr(imgCost)}</span></> : t("all_images_done")}</ActBtn></div>
      <div className={`phase ${phase === 2 ? "now" : ""}`}><span className="pn">2</span><span className="pt">{t("phase_clips")}</span>
        <ActBtn k="#allClip" className={`pill ${phase === 2 ? "dark" : "ghost"} sm`} id="allClip" disabled={!missingClip} onClick={paid("#allClip", () => post(`/api/projects/${P.id}/clips/all`))}>{missingClip ? <>{t("make_n_clips", { n: missingClip })}<span className="btn-price">{cr(clipCost)}</span></> : S.every((x) => x.clip) ? t("all_clips_done") : t("make_clips_after")}</ActBtn></div>
    </div>
  );

  if (studio) return <><AdBar>{phases}</AdBar>{pipeline(cur)}</>;
  return (
    <>
      {phases}
      <p className="muted">{phase === 1 ? t("check_product") : t("clips_slow")}</p>
      <div className="tlbar" id="tlbar"><div id="tlwrap"><Timeline edit={false} /></div></div>
      <div className="tl-open">{scene(cur)}</div>
    </>
  );
}
