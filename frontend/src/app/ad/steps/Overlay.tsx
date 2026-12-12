// The On-screen text card (#50): the chosen scene's text on screen (a price, the offer, the call to action) and
// the word it appears on. Its own layer (decision 009: a scene's text[]), saved with the scenes like the Text card.
import { t } from "../../../lib/i18n";
import type { Scene } from "../model";
import { studioCur, useAd } from "../store";

/** The words of a line, to pick the one the text appears on. */
export const wordsOf = (line: string) => (line.match(/[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu) || []);

export function Overlay() {
  const draft = useAd((s) => s.draft);
  useAd((s) => s.open);
  if (!draft || !draft.scenes.length) return null;
  const j = studioCur(draft.scenes.length), s = draft.scenes[j];
  const line = s.line != null && draft.lines[s.line] ? draft.lines[s.line].text : "";
  const words = [...new Set(wordsOf(line))];
  // only this scene changes: its words and voices stay as they are
  const change = (f: (x: Scene) => void) => {
    const d = useAd.getState().draft!;
    useAd.setState({ draft: { ...d, scenes: d.scenes.map((x, k) => { if (k !== j) return x; const y = { ...x }; f(y); return y; }) }, dirty: true });
  };
  const cue = s.cue || "";
  return (
    <div className="overlay-card" data-scene={j}>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("ov_what", { n: j + 1 })}</h3></div>
        <input data-ov={j} dir="auto" aria-label={t("on_screen")} placeholder={t("ov_ph")} value={s.overlay || ""} maxLength={40}
          onChange={(e) => { const v = e.currentTarget.value; change((x) => { x.overlay = v; if (!v) x.cue = ""; }); }} />
        <p className="muted small">{t("ov_note")}</p>
      </section>
      {s.overlay && words.length ? <section className="cast-sec">
        <div className="cast-head"><h3>{t("ov_when")}</h3></div>
        <div className="chips" role="radiogroup" aria-label={t("ov_when")}>
          <button role="radio" aria-checked={!cue} className={`chip ${!cue ? "on" : ""}`} data-cue="" onClick={() => change((x) => { x.cue = ""; })}>{t("ov_start")}</button>
          {words.map((w) => {
            const on = cue.toLowerCase() === w.toLowerCase();
            return <button key={w} role="radio" aria-checked={on} dir="auto" className={`chip ${on ? "on" : ""}`} data-cue={w} onClick={() => change((x) => { x.cue = w; })}>{w}</button>;
          })}</div>
      </section> : null}
      {line ? <section className="cast-sec">
        <label className="sw-row"><span>{t("blk_subtitles")}</span>
          <input type="checkbox" className="sw" role="switch" data-subs={j} checked={s.subtitles !== false} onChange={(e) => { const v = e.currentTarget.checked; change((x) => { x.subtitles = v; }); }} /></label>
      </section> : null}
    </div>
  );
}
