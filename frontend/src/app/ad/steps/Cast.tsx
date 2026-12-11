// 4 · Actor and 5 · Places (web/js/app.js: renderActor, renderPlace). Both are picked from the person's
// library (free); "+ New" makes one in the library and comes back here. In the studio, each scene has its own.
import { useEffect, useState } from "react";
import { ErrLine } from "../../../components/ErrLine";
import { api, del, putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { libCreateFromAd } from "../../pages/Library";
import { refreshSide } from "../../session";
import { loadActors } from "../../shared/actors";
import { CastCard, castImg, castName, chips, type CastItem } from "../../shared/cast";
import { fitFirst, loadVoices, mismatch, voiceGender, type VoiceT } from "../../shared/voices";
import { adPlaces, placeIndex, type AdPlace, type Project } from "../model";
import { act, render, setP, studioCur, useAd } from "../store";
import { AdBar, useView } from "../ui";

const json = (body: unknown) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

// ---- the actor
export function Actor() {
  const { P, step, studio, file } = useView();
  const [list, setList] = useState<CastItem[] | null>(null);
  const [, redraw] = useState(0);
  useEffect(() => { let on = true; loadActors().then((l) => { if (on) setList(l); }); return () => { on = false; }; }, []);
  // the ad's voice: actors that fit it come first, and a warning when the chosen one doesn't
  const [voice, setVoice] = useState<VoiceT | null>(null);
  useEffect(() => {
    let on = true;
    if (P.voice_id) loadVoices().then((v) => { if (on) setVoice(v.find((x) => x.voice_id === P.voice_id) || null); }).catch(() => {});
    return () => { on = false; };
  }, [P.voice_id]);
  const waiting = useAd((s) => s.waiting);
  if (!list) return null;
  const a = P.actor;
  const cur = list.find((x) => x.id === a.from_actor);
  const vg = voiceGender(voice);
  const wrongVoice = voice && mismatch(cur?.gender, vg)
    ? <p className="err notice" id="voiceMismatch" role="status">{t("cast_voice_mismatch", { voice: voice.name })}</p> : null;

  if (studio) {
    // the scene: who plays it, picked from the person's actors (free). A scene with no pick of its own has the
    // ad's actor; "every scene" makes one actor play them all.
    const S = P.script!.scenes, j = studioCur(S.length), sc = S[j];
    const here = (sc.cast && sc.cast.from_actor) || a.from_actor || null;
    const setHere = (id: number | string | null, every?: boolean) => putJSON<Project>(`/api/projects/${P.id}/scenes/${j}/actor-from-library`, { actor_id: id, every: !!every });
    const pick = (x: CastItem) => quiet(async () => {
      if (x.id === here) return;
      const had = !!sc.image;
      setP(await setHere(+x.id));
      if (had) toast(t("actor_changed_redo"));
      render(); refreshSide();
    });
    const all = quiet(async () => { setP(await setHere(here, true)); toast(t("actor_all_done")); render(); refreshSide(); });
    return (
      <>
        <AdBar>{here ? <button className="pill ghost sm" id="allActor" onClick={all}>{t("actor_all_scenes")}</button> : null}</AdBar>
        <section className="cast-sec"><h3>{t("who_plays_scene", { n: j + 1 })}</h3>
          <div className="place-pick" role="radiogroup" aria-label={t("who_plays_scene", { n: j + 1 })}>
            {a.image && !cur && !(sc.cast && sc.cast.from_actor) ? <button className="place-opt on" role="radio" aria-checked="true" disabled><img src={file(a.image)} alt="" /></button> : null}
            {list.map((x) => <button key={x.id} className={`place-opt ${x.id === here ? "on" : ""}`} role="radio" aria-checked={x.id === here} data-la={x.id} aria-label={castName(x, "actors")} title={castName(x, "actors")} onClick={pick(x)}>
              <img src={castImg(x, "actors")} alt="" loading="lazy" /></button>)}
            <button className="place-opt add-opt" id="newActor" aria-label={t("libp_new_actor")} title={t("libp_new_actor")} onClick={() => libCreateFromAd("actors", P.id, step)}><span>+</span></button></div>
          <ErrLine err={a.err} /></section>
      </>
    );
  }

  const ch = chips("actors", list, () => redraw((n) => n + 1));
  // the actor of an ad that is no longer in the library still shows, chosen
  const gone = a.image && !cur ? [{ id: 0, src: file(a.image) }] : [];
  const use = (x: CastItem) => act(`[data-use="${x.id}"]`, async () => {
    if (!+x.id || x.id === a.from_actor) return;
    const had = P.script && P.script.scenes.some((sc) => sc.image);
    setP(await api<Project>(`/api/projects/${P.id}/actor/use`, json({ actor_id: +x.id })));
    toast(t(had ? "face_changed_redo" : "lib_used"));
  });
  const busy = (x: CastItem) => waiting.includes(`[data-use="${x.id}"]`);
  return (
    <>
      <ErrLine err={a.err} />
      {wrongVoice}
      <section className="cast-sec" id="gallery"><div className="cast-head"><h3>{t("cast_who")}</h3>{ch.el}<button className="pill ghost sm" id="newItem" onClick={() => libCreateFromAd("actors", P.id, step)}>+ {t("libp_new_actor")}</button></div>
        <div className="cast-grid">
          {gone.map((x) => <CastCard key="gone" x={x} kind="actors" bare sel data-use="0" disabled={busy(x)} onClick={use(x)} />)}
          {fitFirst(list.filter(ch.keep), vg).map((x) => <CastCard key={x.id} x={x} kind="actors" bare sel={x.id === a.from_actor} data-use={x.id} disabled={busy(x)} aria-busy={busy(x) || undefined} onClick={use(x)} />)}
        </div>{!list.length && !gone.length ? <div className="empty">{t("pick_empty_actor")}</div> : null}</section>
    </>
  );
}

// ---- the places (one per scene; the ad's places follow by themselves)
export function Place() {
  const { P, step, studio, file } = useView();
  const rev = useAd((s) => s.rev);
  const [list, setList] = useState<CastItem[] | null>(null);
  const [, redraw] = useState(0);
  useEffect(() => { let on = true; api<CastItem[]>("/api/places").catch(() => []).then((l) => { if (on) setList(l); }); return () => { on = false; }; }, [rev]);
  const waiting = useAd((s) => s.waiting);
  if (!list) return null;
  const pls = adPlaces(P);
  const meta = (x: AdPlace): CastItem => list.find((y) => y.id === x.from_place) || { id: 0, name: x.name || "", description: x.description, tags: [] };
  const S = (P.script && P.script.scenes) || [];
  const L = (P.script && P.script.lines) || [];
  const setHere = (scene: number, id: number | string | null) => putJSON<Project>(`/api/projects/${P.id}/scenes/${scene}/place-from-library`, { place_id: id });

  if (studio) {
    // the scene: exactly one place, picked from the person's places. A place joins the ad when a scene uses it
    // and leaves it when none does.
    const j = studioCur(S.length), sc = S[j];
    const here = pls.length ? pls[placeIndex(sc, pls.length)].from_place : null;
    const pick = (x: CastItem) => quiet(async () => {
      if (x.id === here) return;
      const had = !!sc.image;
      setP(await setHere(j, +x.id));
      if (had) toast(t("place_changed_redo"));
      render(); refreshSide();
    });
    const all = quiet(async () => {
      for (let x = 0; x < S.length; x++) if (x !== j) setP(await setHere(x, here!));
      toast(t("place_all_done")); render();
    });
    return (
      <>
        <AdBar>{pls.map((x, k) => <img key={k} className="adbar-pic" src={file(x.image)} alt="" title={castName(meta(x), "places")} />)}{"\n      "}
          {here ? <button className="pill ghost sm" id="allHere" onClick={all}>{t("place_all_scenes")}</button> : null}</AdBar>
        <section className="cast-sec"><h3>{t("pl_this_scene", { n: j + 1 })}</h3>
          <div className="place-pick" role="radiogroup" aria-label={t("pl_this_scene", { n: j + 1 })}>{list.map((x) => <button key={x.id} className={`place-opt ${x.id === here ? "on" : ""}`} role="radio" aria-checked={x.id === here} data-lp={x.id} aria-label={castName(x, "places")} title={castName(x, "places")} onClick={pick(x)}>
            <img src={castImg(x, "places")} alt="" loading="lazy" /></button>)}
            <button className="place-opt add-opt" id="newPlace" aria-label={t("libp_new_place")} title={t("libp_new_place")} onClick={() => libCreateFromAd("places", P.id, step)}><span>+</span></button></div></section>
      </>
    );
  }

  const inAd = (x: CastItem) => pls.findIndex((y) => y.from_place === x.id);
  const gone = pls.map((x, k) => [x, k] as const).filter(([x]) => !list.some((y) => y.id === x.from_place));
  const ch = chips("places", list, () => redraw((n) => n + 1));
  const removePlace = (k: number) => quiet(async () => { setP(await del<Project>(`/api/projects/${P.id}/places/${k}`)); render(); });
  const usePlace = (x: CastItem) => act(`[data-use-place="${x.id}"]`, async () => {
    setP(await api<Project>(`/api/projects/${P.id}/place/use`, json({ place_id: +x.id })));
    toast(t("pl_added"));
  });
  const setScenePlace = (j: number, k: number, on: boolean) => quiet(async () => {
    if (on) return;
    const next = await putJSON<Project>(`/api/projects/${P.id}/scenes/${j}/place`, { place: +k || null });
    setP(next);
    if (next.script!.scenes[j].image) toast(t("place_changed_redo"));
    render();
  });
  return (
    <>
      <section className="cast-sec" id="gallery"><div className="cast-head"><h3>{t("pl_choose")}</h3>{ch.el}<button className="pill ghost sm" id="newItem" onClick={() => libCreateFromAd("places", P.id, step)}>+ {t("libp_new_place")}</button></div>
        <div className="cast-grid">
          {gone.map(([x, k]) => <CastCard key={"gone" + k} x={{ id: 0, src: file(x.image) }} kind="places" bare sel data-rm-place={k} onClick={removePlace(k)} />)}
          {list.filter(ch.keep).map((x) => {
            const k = inAd(x);
            const wait = waiting.includes(`[data-use-place="${x.id}"]`);
            return k >= 0 ? <CastCard key={x.id} x={x} kind="places" bare sel data-rm-place={k} onClick={removePlace(k)} />
              : <CastCard key={x.id} x={x} kind="places" bare data-use-place={x.id} disabled={wait} aria-busy={wait || undefined} onClick={usePlace(x)} />;
          })}
        </div>{!list.length && !gone.length ? <div className="empty">{t("pick_empty_place")}</div> : null}</section>
      {pls.length && S.length ? <section className="cast-sec"><h3>{t("pl_per_scene")}</h3><p className="muted small">{t(pls.length > 1 ? "pl_per_scene_sub" : "pl_per_scene_one")}</p>
        <div className="board-strip">{S.map((sc, j) => {
          const k = placeIndex(sc, pls.length);
          const words = sc.line != null && L[sc.line] ? L[sc.line].text : "";
          return (
            <div key={j} className="shot"><div className="shot-pic"><img src={file(pls[k].image)} alt="" /><span className="n">{j + 1}</span></div>
              <span className={`chip ${sc.type}`}>{t(sc.type === "talking" ? "blk_talking" : "blk_broll")}</span>
              <p className="shot-words" dir="auto">{words.length > 60 ? words.slice(0, 60) + "…" : words}</p>
              {pls.length > 1 ? <div className="shot-places" role="radiogroup" aria-label={`${t("scene")} ${j + 1}`}>{pls.map((x, i) => (
                <button key={i} className={`sp-pic ${i === k ? "on" : ""}`} role="radio" aria-checked={i === k} data-sp={j} data-k={i} aria-label={castName(meta(x), "places")} title={castName(meta(x), "places")} onClick={setScenePlace(j, i, i === k)}><img src={file(x.image)} alt="" /></button>
              ))}</div> : null}</div>
          );
        })}</div></section> : null}
    </>
  );
}
