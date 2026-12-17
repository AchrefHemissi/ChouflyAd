// The Scenario card (#50; the "action" layer): what we see and what happens in the chosen scene (the mood
// is no longer shown). The AI fills it when it plans (phase 1); the person changes it if they like. Then the AI turns it into
// the picture's and the video's prompts (phase 2, prompts.english). Saved with the scenes like the Text card's
// changes. Warns when there is more action than the scene's seconds can show.
import { t } from "../../../lib/i18n";
import { sceneSecs, type Scene } from "../model";
import { studioCur, useAd } from "../store";
import { useSession } from "../../session";

/** One action per about 2.5 seconds: a clip can't show more. */
export const SECS_PER_ACTION = 2.5;
/** The movements in a scenario: its parts between "then" and full stops. Commas no longer count: a scenario
 * also says where we are and how it feels ("By the window, smiling, he turns"). */
export const actionsIn = (text: string) =>
  text.split(/[.\n]|\s(?:then|puis|ensuite|ثم|وبعد|و بعد|w ba3d|ba3d)\s/i).map((x) => x.trim()).filter(Boolean).length;

export function Action() {
  const draft = useAd((s) => s.draft);
  const limits = (useSession((x) => x.cfg) || {}).limits || {};      // the size caps (#72)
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
          <textarea data-act="text" rows={3} dir="auto" maxLength={limits.scenario_chars || 1000} placeholder={t(talking ? "act_free_ph" : "act_free_ph_broll")} value={text}
            onChange={(e) => { const v = e.currentTarget.value; change((x) => { x.motion_prompt = v; }); }} /></label>
        {n > most ? <p className="warn small" role="status">{t("act_too_much", { n, s: secs, m: most })}</p>
          : <p className="muted small">{t("act_fits", { s: secs, m: most })}</p>}
        <label>{t("act_note")}
          <textarea data-act="note" rows={2} dir="auto" maxLength={limits.note_chars || 500} placeholder={t("act_note_ph")} value={s.note || ""}
            onChange={(e) => { const v = e.currentTarget.value; change((x) => { x.note = v; }); }} /></label>
        <p className="muted small">{t("act_note_sub")}</p>
      </section>
    </div>
  );
}
