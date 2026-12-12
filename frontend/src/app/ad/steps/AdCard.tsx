// The Ad card (#50), opened by "Ad" in the Inspector's path: the product (photos, what you sell and its price,
// the brand, the quality), the ad's story (its kind, and a few sentences the AI writes and the seller can
// change), and the video's options.
import { putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import type { Project } from "../model";
import { setP, useAd } from "../store";
import { useView } from "../ui";
import { Product } from "./Product";
import { VideoOptions } from "./Video";

export const FORMATS = ["auto", "try_on", "review", "unboxing", "offer"];

let storyTimer: ReturnType<typeof setTimeout> | undefined;

export function AdCard() {
  const { P } = useView();
  const rev = useAd((s) => s.rev);
  const fmt = P.format || "auto";
  const setFormat = (f: string) => quiet(async () => {
    if (f === fmt) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { format: f })); toast(t("saved"));
  });
  // the story is saved a moment after typing stops
  const saveStory = (v: string) => { clearTimeout(storyTimer); storyTimer = setTimeout(quiet(async () => {
    const P0 = useAd.getState().P;
    if (!P0 || v.trim() === (P0.story || "")) return;
    setP(await putJSON<Project>(`/api/projects/${P0.id}`, { story: v })); toast(t("saved"));
  }), 600); };
  return (
    <>
      <Product key={`p${rev}`} />
      <section className="ad-story" aria-labelledby="storyTitle">
        <h3 id="storyTitle">{t("story_title")}</h3>
        <div className="formats" role="radiogroup" aria-label={t("fmt_title")}><span className="muted">{t("fmt_title")}</span>
          {FORMATS.map((f) => <button key={f} role="radio" className="fmt" aria-checked={f === fmt} data-fmt={f} title={t("fmt_" + f + "_sub")} onClick={setFormat(f)}>{t("fmt_" + f)}</button>)}</div>
        <label>{t("story_label")}
          <textarea id="story" key={`s${rev}`} rows={3} dir="auto" placeholder={t("story_ph")} defaultValue={P.story || ""} onInput={(e) => saveStory(e.currentTarget.value)} /></label>
      </section>
      <section className="ad-opts" aria-labelledby="optTitle">
        <h3 id="optTitle">{t("opt_title")}</h3>
        <VideoOptions />
      </section>
    </>
  );
}
