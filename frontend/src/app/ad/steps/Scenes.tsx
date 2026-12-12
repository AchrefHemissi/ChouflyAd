// The Video card: the chosen scene's picture (its first frame: actor, product, place), then its clip made from
// that picture; the tool bar makes every missing picture, then every missing clip.
import { post, quiet } from "../../../lib/api";
import { ErrLine } from "../../../components/ErrLine";
import { t } from "../../../lib/i18n";
import { confirmBox } from "../../confirm";
import { PRICE, cr } from "../../shared/format";
import { clipPrice, picOutdated } from "../model";
import { AdBar, ActBtn, Badge, CHECK_SM, useView } from "../ui";
import { needCast, paid, refresh, studioCur, useAd } from "../store";

export function Scenes() {
  const { P, cfg, file } = useView();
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

  // #50: no picture before the product and the actor are chosen (the click opens the card that is missing)
  const makeImg = (j: number) => { const go = paid(`[data-img="${j}"]`, () => post(`/api/projects/${P.id}/scenes/${j}/image`)); return () => { if (needCast([j])) go(); }; };
  const toMake = S.map((s, j) => (!s.image && s.st_image !== "running" && !waits(j) ? j : -1)).filter((j) => j >= 0);
  const makeAll = () => { const go = paid("#allImg", () => post(`/api/projects/${P.id}/images/all`)); return () => { if (needCast(toMake)) go(); }; };
  const makeClip = (j: number) => paid(`[data-clip="${j}"]`, () => post(`/api/projects/${P.id}/scenes/${j}/clip`));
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
          <div className="pipe-thumb" data-view="img">
            {s.image ? <img src={file(s.image)} alt={t("pipe_pic")} /> : <span>{imgRun ? t("working") + "…" : waits(j) ? t("waits_clip", { n: j }) : t("pipe_none")}</span>}</div>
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
          <div className="pipe-thumb" data-view="clip">
            {s.clip ? <video src={file(s.clip)} controls playsInline preload="metadata" aria-label={t("pipe_clip")} /> : <span>{clipRun ? t("working") + "…" : why2 || t("pipe_none")}</span>}</div>
          <ActBtn k={`[data-clip="${j}"]`} className={`pill ${s.image && !s.clip ? "dark" : "ghost"} sm pipe-btn`} data-clip={j} disabled={!s.image || clipRun || needVoice} onClick={makeClip(j)}>{t(s.clip ? "redo_clip" : "make_clip")}<span className="btn-price">{cr(cp(j))}</span></ActBtn>
        </section>
        <ErrLine err={s.err} />
      </div>
    );
  };

  // only what is left to make: the timeline already marks what is done (✓)
  const phases = missingImg || missingClip ? (
    <div className="phases">
      {missingImg ? <div className={`phase ${phase === 1 ? "now" : ""}`}><span className="pn">1</span><span className="pt">{t("phase_images")}</span>
        <ActBtn k="#allImg" className={`pill ${phase === 1 ? "dark" : "ghost"} sm`} id="allImg" onClick={makeAll()}>{t("make_n_images", { n: missingImg })}<span className="btn-price">{cr(imgCost)}</span></ActBtn></div> : null}
      {missingClip ? <div className={`phase ${phase === 2 ? "now" : ""}`}><span className="pn">2</span><span className="pt">{t("phase_clips")}</span>
        <ActBtn k="#allClip" className={`pill ${phase === 2 ? "dark" : "ghost"} sm`} id="allClip" onClick={paid("#allClip", () => post(`/api/projects/${P.id}/clips/all`))}>{t("make_n_clips", { n: missingClip })}<span className="btn-price">{cr(clipCost)}</span></ActBtn></div> : null}
    </div>
  ) : null;

  return <>{phases ? <AdBar>{phases}</AdBar> : null}{pipeline(cur)}</>;
}
