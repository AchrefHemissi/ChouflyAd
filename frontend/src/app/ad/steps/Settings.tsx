// The Video settings card (#50): the kind of ad, the length and the language it is spoken in (the AI plans the
// scenes for them), and the video quality.
import { putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { quality, type Project } from "../model";
import { render, setP } from "../store";
import { useView } from "../ui";

const FORMATS = ["auto", "try_on", "review", "unboxing", "offer"];
const LENGTHS = [15, 30, 60];
const SPOKEN = ["derja", "french", "arabic", "english"];

export function Settings() {
  const { P, cfg } = useView();
  const fmt = P.format || "auto";
  const q = quality(P, cfg);

  const setFormat = (f: string) => quiet(async () => {
    if (f === fmt) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { format: f })); render();
  });
  const setLength = (n: number) => quiet(async () => {
    if (n === P.length) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { length: n })); render();
  });
  const setSpoken = (v: string) => quiet(async () => {
    if (v === P.speech_lang) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { speech_lang: v })); render();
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
        <div className="cast-head"><h3>{t("len_title")}</h3></div>
        <div className="chips" role="radiogroup" aria-label={t("len_title")}>
          {LENGTHS.map((n) => <button key={n} role="radio" className={`chip ${n === P.length ? "on" : ""}`} aria-checked={n === P.length} data-len={n} onClick={setLength(n)}>{t("len_s", { n })}</button>)}</div>
        <p className="muted small">{t("len_note")}</p>
      </section>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("sp_title")}</h3></div>
        <div className="chips" role="radiogroup" aria-label={t("sp_title")}>
          {SPOKEN.map((v) => <button key={v} role="radio" className={`chip ${v === P.speech_lang ? "on" : ""}`} aria-checked={v === P.speech_lang} data-spoken={v} onClick={setSpoken(v)}>{t("sp_" + v)}</button>)}</div>
        <p className="muted small">{t("sp_note")}</p>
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
