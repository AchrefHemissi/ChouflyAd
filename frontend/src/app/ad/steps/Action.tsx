// The Scenario card (#50; the "action" layer): what we see and what happens in the chosen scene, and a mood.
// The AI fills them when it plans (phase 1); the person changes them if they like. Then the AI turns them into
// the picture's and the video's prompts (phase 2, prompts.english). Saved with the scenes like the Text card's
// changes. Warns when there is more action than the scene's seconds can show.
import { t } from "../../../lib/i18n";
import { sceneSecs, type Scene } from "../model";
import { studioCur, useAd } from "../store";

const MOODS = ["happy", "confident", "calm", "excited", "surprised"];
/** One action per about 2.5 seconds: a clip can't show more. */
export const SECS_PER_ACTION = 2.5;
/** The actions in a text: its parts between commas, full stops and "then". */
export const actionsIn = (text: string) =>
  text.split(/[,،;.\n]|\s(?:then|puis|ensuite|ثم|وبعد|و بعد)\s/i).map((x) => x.trim()).filter(Boolean).length;

export function Action() {
  const draft = useAd((s) => s.draft);
  useAd((s) => s.open);
  if (!draft || !draft.scenes.length) return null;
  const j = studioCur(draft.scenes.length), s = draft.scenes[j];
  const secs = sceneSecs(draft.scenes, draft.lines, j);
  const talking = s.type === "talking";
  // only this scene changes: its words and voices stay as they are
  const change = (f: (x: Scene) => void) => {
    const d = useAd.getState().draft!;
    useAd.setState({ draft: { ...d, scenes: d.scenes.map((x, k) => { if (k !== j) return x; const y = { ...x }; f(y); return y; }) }, dirty: true });
  };
  const text = s.motion_prompt || "";
  const n = actionsIn(text), most = Math.max(1, Math.floor(secs / SECS_PER_ACTION));

  return (
    <div className="action-card" data-scene={j}>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("act_what", { n: j + 1 })}</h3></div>
        <label>{t("act_free")}
          <textarea data-act="text" rows={3} dir="auto" placeholder={t(talking ? "act_free_ph" : "act_free_ph_broll")} value={text}
            onChange={(e) => { const v = e.currentTarget.value; change((x) => { x.motion_prompt = v; }); }} /></label>
        {n > most ? <p className="warn small" role="status">{t("act_too_much", { n, s: secs, m: most })}</p>
          : <p className="muted small">{t("act_fits", { s: secs, m: most })}</p>}
      </section>
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("act_mood")}</h3></div>
        <div className="chips" role="radiogroup" aria-label={t("act_mood")}>
          {MOODS.map((m) => {
            const w = t("mood_" + m), on = (s.emotion || "") === w;
            return <button key={m} role="radio" aria-checked={on} className={`chip ${on ? "on" : ""}`} data-mood={m}
              onClick={() => change((x) => { x.emotion = on ? "" : w; })}>{w}</button>;
          })}</div>
        <input data-act="mood" dir="auto" aria-label={t("act_mood")} placeholder={t("act_mood_ph")} value={s.emotion || ""}
          onChange={(e) => { const v = e.currentTarget.value; change((x) => { x.emotion = v; }); }} />
      </section>
    </div>
  );
}
