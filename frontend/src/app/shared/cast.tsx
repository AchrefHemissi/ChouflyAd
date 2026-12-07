// Casting: actors and places with a meaning. Each shows its name and a few tags ("Amine · man"), can be
// filtered, and opens full size. The same pieces build the Actors and Places steps and the My actors /
// My places pages (web/js/app.js: castCard, chips, leadCard).
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { t } from "../../lib/i18n";
import { LOCALE } from "./format";

export type CastKind = "actors" | "places";
export type CastItem = {
  id: number | string; name?: string; created?: number; gender?: string; shared?: boolean; mine?: boolean;
  tags?: string[]; prompt?: string; description?: string; src?: string;
};

export const castDate = (x: CastItem) =>
  x.created ? new Date(x.created * 1000).toLocaleDateString(LOCALE(), { day: "numeric", month: "short", year: "numeric" }) : "";
export const castName = (x: CastItem, kind: CastKind) =>
  x.name || t(kind === "places" ? "cast_place_default" : "cast_actor_default", { d: castDate(x) }).trim();
export const castTags = (x: CastItem, kind: CastKind) => (kind === "actors" && x.gender ? [t("cast_" + x.gender)] : []);
export const castImg = (x: CastItem, kind: CastKind) => `/api/${kind}/${x.id}/image`;

const Check = () => (
  <span className="cast-check" aria-hidden="true"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg></span>
);

type CardProps = { x: CastItem; kind: CastKind; sel?: boolean; bare?: boolean } & ButtonHTMLAttributes<HTMLButtonElement> & Record<`data-${string}`, unknown>;

export function CastCard({ x, kind, sel = false, bare = false, ...attrs }: CardProps) {
  const tags = castTags(x, kind);
  if (bare) return (
    <button className={`cast bare ${sel ? "sel" : ""}`} {...attrs} aria-label={castName(x, kind)} aria-pressed={sel}>
      <span className="cast-pic"><img src={x.src || castImg(x, kind)} alt="" loading="lazy" />{sel ? <Check /> : null}</span>
    </button>
  );
  return (
    <button className={`cast ${sel ? "sel" : ""}`} {...attrs} aria-pressed={sel}>
      <span className="cast-pic"><img src={castImg(x, kind)} alt="" loading="lazy" />{sel ? <span className="cast-check"><i className="ti-check-mark" aria-hidden="true">✓</i></span> : null}
        {kind === "actors" && x.shared ? <span className="gal-tag">{t("lib_ready")}</span> : null}</span>
      <span className="cast-meta"><b>{castName(x, kind)}</b>{tags.length ? <span>{tags.join(" · ")}</span> : null}</span>
    </button>
  );
}

export const NewCard = ({ label, id, onClick }: { label: string; id: string; onClick: () => void }) => (
  <button className="cast new bare" id={id} onClick={onClick}><span className="cast-pic"><span className="plus">+</span><span>{label}</span></span></button>
);

// The filters that have something behind them; the chosen one is kept per kind while the app is open.
type Filter = [string, (x: CastItem) => boolean];
function castFilters(kind: CastKind, list: CastItem[]): Filter[] {
  const f: Filter[] = [["all", () => true]];
  if (kind === "actors") {
    if (list.some((x) => x.mine) && list.some((x) => x.shared)) f.push(["mine", (x) => !!x.mine], ["ready", (x) => !!x.shared]);
    if (list.some((x) => x.gender === "man") && list.some((x) => x.gender === "woman")) f.push(["men", (x) => x.gender === "man"], ["women", (x) => x.gender === "woman"]);
  } else {
    const has = (tg: string) => list.some((x) => (x.tags || []).includes(tg));
    if (has("outdoor") && has("indoor")) f.push(["outdoor", (x) => (x.tags || []).includes("outdoor")], ["indoor", (x) => (x.tags || []).includes("indoor")]);
  }
  return f;
}
export const castFilter: Record<CastKind, string> = { actors: "all", places: "all" };

/** The filter chips (none when only "all" makes sense) and the rule for which items to show. */
export function chips(kind: CastKind, list: CastItem[], redraw: () => void): { el: ReactNode; keep: (x: CastItem) => boolean } {
  const f = castFilters(kind, list);
  if (!f.some(([k]) => k === castFilter[kind])) castFilter[kind] = "all";
  const keep = (f.find(([k]) => k === castFilter[kind]) || f[0])[1];
  const el = f.length > 1 ? (
    <div className="chips" role="group" aria-label={t("cast_filter")}>
      {f.map(([k]) => (
        <button key={k} className={`chip ${castFilter[kind] === k ? "on" : ""}`} data-chip={k} aria-pressed={castFilter[kind] === k}
          onClick={() => { castFilter[kind] = k; redraw(); }}>{t("cast_f_" + k)}</button>
      ))}
    </div>
  ) : null;
  return { el, keep };
}
