// The Video settings card (#50): the kind of ad (the AI plans the scenes for it) and the video quality.
import { putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { quality, type Project } from "../model";
import { render, setP } from "../store";
import { useView } from "../ui";

const FORMATS = ["auto", "try_on", "review", "unboxing", "offer"];

export function Settings() {
  const { P, cfg } = useView();
  const fmt = P.format || "auto";
  const q = quality(P, cfg);

  const setFormat = (f: string) => quiet(async () => {
    if (f === fmt) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { format: f })); render();
  });
  const pickQuality = (v: string, locked: boolean) => quiet(async () => {
    if (q === v || locked) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { quality: v })); render(); toast(t("saved"));
  });

  return (
    <>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("plan_kind")}</h3></div>
        <div className="chips" role="radiogroup" aria-label={t("plan_kind")}>
          {FORMATS.map((f) => <button key={f} role="radio" className={`chip ${f === fmt ? "on" : ""}`} aria-checked={f === fmt} data-fmt={f} title={t("fmt_" + f + "_sub")} onClick={setFormat(f)}>{t("fmt_" + f)}</button>)}</div>
        <p className="muted small">{t("fmt_" + fmt + "_sub")}</p>
      </section>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("q_title")}</h3></div>
        <div className="choices quality" role="radiogroup" aria-label={t("q_title")}>{["standard", "hd"].map((v) => {
          const locked = v === "hd" && P.hd_ok === false;
          return (
            <button key={v} className={`choice ${q === v ? "on" : ""} ${locked ? "locked" : ""}`} role="radio" aria-checked={q === v} data-q={v} aria-disabled={locked ? true : undefined} onClick={pickQuality(v, locked)}>
              <b>{t("q_" + v)}{locked ? <span className="q-lock">{t("q_paid")}</span> : null}</b><span>{t("q_" + v + "_sub")}</span></button>
          ); })}</div>
        <p className="muted small">{P.hd_ok === false ? <>{t("q_free_note")} <a className="link" href="/#pricing">{t("see_plans")}</a></> : t("q_note")}</p>
      </section>
    </>
  );
}
