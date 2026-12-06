// The studio (web/js/app.js: drawStudio). Script, Voice, Actors, Places and Scenes share one screen: the
// chosen scene playing in the middle (the stage), the tool's settings on the right, every scene on a timeline
// at the bottom. The chosen scene is the same for every tool, so "re-record scene 2" then "redo scene 2's
// picture" is two clicks. On a phone, Scenes shows the same timeline above the open scene.
import { Fragment, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { flushSync } from "react-dom";
import { fileOf } from "../../lib/api";
import { t } from "../../lib/i18n";
import { useLang } from "../../lib/useLang";
import { loadActors, peekActors } from "../shared/actors";
import { STEP_KEYS, adPlaces, blankScene, cardsOf, fromCards, picOutdated, placeIndex, reachable, sceneSecs, type Scene } from "./model";
import { PLAY, leaveTo, render, setOpen, stopPlay, studioCur, studioGo, studioScenes, useAd } from "./store";
import { CHECK_SM, ICON_FILM, ICON_MIC, ICON_NOTE, ICON_PAUSE, ICON_PIN, ICON_PLAY, ICON_PLAY_L, ICON_TAG, ICON_TEXT, ICON_USER, useView } from "./ui";

// ---- the stage: the clip if there is one, else the picture, else what it will start from
export function Stage() {
  const { P, key: mode, cfg, file } = useView();
  const draft = useAd((s) => s.draft);
  const stageView = useAd((s) => s.stageView);
  useAd((s) => s.open);
  const { scenes: S, lines: L } = studioScenes({ P, draft, step: useAd.getState().step });
  const cur = studioCur(S.length), s = S[cur];
  if (!s) return null;
  const line = s.line != null ? L[s.line] : null;
  const words = line ? line.text : "";
  const pls = adPlaces(P);
  const place = pls.length ? pls[placeIndex(s, pls.length)] : null;
  const actorPic = P.actor && P.actor.image ? file(P.actor.image) : "";
  const face = s.cast && s.cast.image ? file(s.cast.image) : actorPic;
  const view = stageView === "img" && s.image ? "img" : stageView === "clip" && s.clip ? "clip" : s.clip ? "clip" : "img";
  const media = view === "clip" ? { kind: "video", src: file(s.clip), hint: false } : s.image ? { kind: "img", src: file(s.image), hint: false }
    : s.type === "talking" && P.actor.image ? { kind: "img", src: file(P.actor.image), hint: true }
    : P.photos[0] ? { kind: "img", src: file(P.photos[0]), hint: true } : null;
  // drawn again only when what it shows changes: a refresh while a job runs keeps the clip playing
  const sig = [P.id, mode, cur, media && media.src, s.overlay, words, S.length, !!s.image, !!s.clip, face,
    place && place.image, line && line.converted, line && line.duration].join("|");
  const boardWords = words.trim() ? <p className="board-words" dir="auto">{words}</p> : <p className="board-empty">{t(mode === "voice" ? "no_words_scene" : "st_silent")}</p>;
  const phone = mode === "script" ? <div className="phone board">{s.overlay ? <span className="phone-ov">{s.overlay}</span> : null}{boardWords}</div>
    : mode === "voice" ? <div className="phone board">{boardWords}</div>
    : mode === "actor" ? <div className="phone">{face ? <img src={face} alt="" /> : <span className="phone-empty">{t("st_no_actor")}</span>}</div>
    : mode === "place" ? <div className="phone">{place ? <img src={file(place.image)} alt="" /> : <span className="phone-empty">{t("st_no_place")}</span>}</div>
    : null;
  const goBy = (d: number) => { stopPlay(); studioGo(cur + d); };
  const setView = (v: "img" | "clip") => { useAd.setState({ stageView: v }); render(); };
  return (
    <Fragment key={sig}>
      <div className="stage-head">
        <span className="spacer" />
        {mode === "scenes" && s.image ? <div className="seg" role="radiogroup" aria-label={t("view_what")}>
          <button role="radio" aria-checked={view === "img"} data-sv="img" onClick={() => setView("img")}>{t("pipe_pic")}</button>
          <button role="radio" aria-checked={view === "clip"} data-sv="clip" disabled={!s.clip} onClick={() => setView("clip")}>{t("pipe_clip")}</button></div> : null}
      </div>
      <div className="stage-view"><button className="stage-arrow" data-stage-go="-1" disabled={cur === 0} aria-label={t("prev_scene")} title={t("prev_scene")} onClick={() => goBy(-1)}>‹</button>
        {phone || <div className="phone">
          {media ? media.kind === "video" ? <video src={media.src} controls playsInline preload="metadata" /> : <img src={media.src} alt="" className={media.hint ? "hint" : ""} /> : <span className="phone-empty">{t("image")}</span>}
          {media && media.hint ? <span className="phone-note">{t("stage_not_made")}</span> : null}
          {s.overlay ? <span className="phone-ov">{s.overlay}</span> : null}
          {cfg.subtitles && words && view !== "clip" ? <span className="phone-words" dir="auto">{words.length > 90 ? words.slice(0, 90) + "…" : words}</span> : null}
        </div>}
        <button className="stage-arrow" data-stage-go="1" disabled={cur === S.length - 1} aria-label={t("next_scene")} title={t("next_scene")} onClick={() => goBy(1)}>›</button></div>
    </Fragment>
  );
}

// ---- playing the ad from the timeline: each scene's voice in turn (Voice), each clip in turn (Scenes; a
// product shot plays muted under its voice, a scene with no clip yet shows its picture while its voice plays)
function playAt(j: number) {
  const p = PLAY.now;
  if (!p) return;
  const st = useAd.getState(), P = st.P!;
  const { scenes: S, lines: L } = studioScenes();
  clearTimeout(p.timer);
  if (p.audio) { p.audio.onended = null; p.audio.pause(); p.audio = null; }
  if (p.video) { p.video.onended = null; p.video = null; }
  if (j >= S.length) { stopPlay(); return; }
  p.j = j;
  if (j === studioCur(S.length)) flushSync(() => useAd.setState({ play: { j } }));
  else { useAd.setState({ play: { j } }); studioGo(j); }
  const s = S[j], l = s.line != null ? L[s.line] : null;
  const next = () => { if (PLAY.now && PLAY.now.j === j) playAt(j + 1); };
  const fail = () => { if (PLAY.now && PLAY.now.j === j) PLAY.now.timer = setTimeout(next, sceneSecs(S, L, j) * 1000); };
  const v = STEP_KEYS[st.step] === "scenes" && s.clip ? document.querySelector<HTMLVideoElement>("#stage video") : null;
  const voice = l && l.converted ? new Audio(fileOf(P.id, l.converted)) : null;
  if (v) {
    p.video = v; v.currentTime = 0;
    if (s.type === "talking" || !voice) { v.muted = false; v.onended = next; v.play().catch(fail); }
    else { v.muted = true; v.play().catch(() => {}); p.audio = voice; voice.onended = next; voice.play().catch(fail); }
  } else if (voice) { p.audio = voice; voice.onended = next; voice.play().catch(fail); }
  else p.timer = setTimeout(next, sceneSecs(S, L, j) * 1000);
}

// ---- the shape of a voice, drawn from the audio itself (read once per file, then kept)
const WAVES = new Map<string, number[] | null>();
let WAVE_CTX: AudioContext | null = null;
function Wave({ url }: { url: string }) {
  useAd((s) => s.waves);
  if (!WAVES.has(url)) {
    WAVES.set(url, null);
    fetch(url).then((r) => r.arrayBuffer()).then((buf) => {
      WAVE_CTX = WAVE_CTX || new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
      return WAVE_CTX.decodeAudioData(buf);
    }).then((audio) => {
      const d = audio.getChannelData(0), n = 60, step = Math.floor(d.length / n) || 1, out: number[] = [];
      for (let i = 0; i < n; i++) { let m = 0; for (let k = i * step; k < (i + 1) * step && k < d.length; k += 16) m = Math.max(m, Math.abs(d[k])); out.push(m); }
      const top = Math.max(...out, 0.01);
      WAVES.set(url, out.map((v) => v / top));
      useAd.setState((s) => ({ waves: s.waves + 1 }));
    }).catch(() => WAVES.set(url, []));
  }
  const p = WAVES.get(url);
  if (!p || !p.length) return <span className="tk-wave-flat" />;
  return <svg className="tk-wave" viewBox={`0 0 ${p.length * 3} 20`} preserveAspectRatio="none" aria-hidden="true">{p.map((v, i) => { const h = Math.max(1.5, v * 18); return <rect key={i} x={i * 3} y={(20 - h) / 2} width="2" height={h} rx="1" />; })}</svg>;
}

// ---- Script on the timeline: a + between scenes adds one exactly there; dragging a scene moves it
let focusSay: number | null = null;
export const takeFocusSay = () => { const j = focusSay; focusSay = null; return j; };
/** After the next drawing, put the cursor in scene j's words. */
export const focusSayLater = (j: number) => { focusSay = j; };
function scriptInsert(at: number, type: Scene["type"]) {
  const { draft } = useAd.getState();
  const cards = cardsOf(draft!);
  cards.splice(at, 0, { s: blankScene(type), text: "" });
  useAd.setState({ draft: fromCards(cards, draft), dirty: true });
  setOpen(at);
  focusSay = at;
  render();
}
function scriptMove(from: number, to: number) {
  if (from === to) return;
  const { draft } = useAd.getState();
  const cards = cardsOf(draft!);
  const [c] = cards.splice(from, 1);
  cards.splice(to, 0, c);
  useAd.setState({ draft: fromCards(cards, draft), dirty: true });
  setOpen(to);
  render();
}

type Run = { k: string; j: number; n: number };
let actorsAsked = false;

/** The timeline as an editor's tracks: one column per scene, as wide as its seconds, and a track per layer. */
export function Timeline({ edit }: { edit: boolean }) {
  useLang();
  const { P, step, key: mode, cfg, file } = useView();
  const draft = useAd((s) => s.draft);
  const play = useAd((s) => s.play);
  useAd((s) => s.open);
  const [, actorsLoaded] = useState(0);
  const [menuAt, setMenuAt] = useState<number | null>(null);
  const [drag, setDrag] = useState<{ from: number; over?: number; after?: boolean } | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const tlRef = useRef<HTMLDivElement>(null);

  const { scenes: S, lines: L } = studioScenes({ P, draft, step });
  const cur = studioCur(S.length);
  const canPlay = mode === "voice" || mode === "scenes";
  useEffect(() => { if (!canPlay && PLAY.now) stopPlay(); }, [canPlay]);
  // the actors' names: the timeline loads the list once per page (the old drawStudio.loading flag was never
  // reset), then shows whatever list the app holds, which is dropped when an actor or place is made
  useEffect(() => { if (peekActors() === null && !actorsAsked) { actorsAsked = true; loadActors().then(() => actorsLoaded((n) => n + 1)); } }, []);
  const actors = peekActors();

  const pls = adPlaces(P);
  const placeOf = (j: number) => pls.length ? pls[placeIndex(S[j], pls.length)] : null;
  const lineOf = (j: number) => S[j].line != null ? L[S[j].line!] : null;
  const actorPic = P.actor && P.actor.image ? file(P.actor.image) : "";
  const faceOf = (j: number) => S[j].cast && S[j].cast!.image ? file(S[j].cast!.image) : actorPic;
  const secs = (j: number) => sceneSecs(S, L, j);
  const starts = S.reduce<number[]>((a, _, j) => (a.push(j ? a[j - 1] + secs(j - 1) : 0), a), []);
  const total = S.length ? starts[S.length - 1] + secs(S.length - 1) : 0;
  const clock = (n: number) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
  const col = (j: number) => edit ? 3 + 2 * j : 2 + j;                       // the grid column of scene j
  const cols = `84px ${S.map((_, j) => `${edit ? "18px " : ""}minmax(72px,${secs(j)}fr)`).join(" ")}${edit ? " 56px" : ""}`;
  const TRACKS: [string, ReactNode, number][] = [["text", ICON_TEXT, 2], ["video", ICON_FILM, 3], ["actor", ICON_USER, 4], ["place", ICON_PIN, 5], ["voice", ICON_MIC, 6], ...(cfg.music ? [["music", ICON_NOTE, 7] as [string, ReactNode, number]] : [])];
  const STEP_OF: Record<string, number> = { text: 1, video: 5, actor: 3, place: 4, voice: 2, music: 6 };
  const lit = (k: string) => (k === "text" && mode === "script") || (k === "video" && (mode === "scenes" || mode === "script")) || k === mode;
  const at = (r: number, c: number, span?: number): CSSProperties => ({ gridRow: r, gridColumn: span ? `${c} / span ${span}` : c });
  // runs: neighbouring scenes with the same actor (or place) show as one block
  const runs = (key: (j: number) => string) => S.reduce<Run[]>((out, _, j) => {
    const k = key(j), last = out[out.length - 1];
    if (last && last.k === k) last.n++; else out.push({ k, j, n: 1 });
    return out;
  }, []);
  const span = (r: Run) => edit ? 2 * r.n - 1 : r.n;
  const actorName = (j: number) => { const id = (S[j].cast && S[j].cast!.from_actor) || P.actor.from_actor; const a = (actors || []).find((x) => x.id === id); return a && a.name ? a.name : ""; };
  const sceneDone = (j: number) => { const x = S[j], l = lineOf(j);
    return !!(x.clip && x.image && !picOutdated(P, x) && faceOf(j) && placeOf(j) && (!l || l.converted)); };
  const allDone = S.length > 0 && S.every((_, j) => sceneDone(j));
  const finalCta = allDone && mode !== "video";
  useEffect(() => { useAd.setState({ finalCta }); });

  // the scene on the video track: select it (and move it, on Script); a block on another track: that tool, that scene
  const open = (track: string, j: number) => {
    stopPlay();
    const i = STEP_OF[track];
    if (i === step || (track === "video" && mode === "script") || !reachable(P, i)) { studioGo(j); return; }
    setOpen(j);
    leaveTo(i);
  };
  const togglePlay = () => {
    if (PLAY.now) { stopPlay(); return; }
    PLAY.now = { j: null };
    useAd.setState({ play: { j: null } });
    playAt(cur);
  };

  // the + menu: placed above the + that opened it, closed by Escape or a click elsewhere
  useLayoutEffect(() => {
    const menu = menuRef.current, bar = document.getElementById("tlbar");
    if (menuAt === null || !menu || !bar) return;
    const b = document.querySelector<HTMLElement>(`[data-ins="${menuAt}"]`); if (!b) return;
    const r = b.getBoundingClientRect(), base = bar.getBoundingClientRect();
    const left = Math.min(Math.max(8, r.left - base.left + r.width / 2 - menu.offsetWidth / 2), base.width - menu.offsetWidth - 8);
    menu.style.left = left + "px"; menu.style.top = (r.top - base.top - menu.offsetHeight - 8) + "px";
    menu.querySelector("button")!.focus();
  }, [menuAt]);
  useEffect(() => {
    if (menuAt === null) return;
    const onClick = (e: MouseEvent) => { if (!menuRef.current?.contains(e.target as Node)) setMenuAt(null); };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, [menuAt]);

  const blk = (track: string, j: number, cls: string, style: CSSProperties, inner: ReactNode, label: string, key: string | number = j) => (
    <button key={`${track}-${key}`} className={`tk-b tk-${track} ${lit(track) ? "on" : ""} ${cls}`} style={style} data-track={track} data-j={j} aria-label={label}
      onClick={() => open(track, j)}>{inner}</button>
  );

  const onDrop = (j: number) => {
    if (!drag) return;
    const after = !!(drag.over === j && drag.after);
    let to = after ? j + 1 : j;
    if (drag.from < to) to -= 1;
    const f = drag.from; setDrag(null);
    scriptMove(f, Math.max(0, Math.min(S.length - 1, to)));
  };

  const rows = `20px 26px 46px 28px 28px 28px${cfg.music ? " 20px" : ""}`;
  return (
    <>
      <div className={`tl tk ${edit ? "editing" : ""}`} id="tl" ref={tlRef} role="listbox" aria-label={t("scenes_timeline")} tabIndex={0}
        onKeyDown={(e) => {
          const rtl = document.dir === "rtl";
          if (e.key === "ArrowRight") { e.preventDefault(); studioGo(cur + (rtl ? -1 : 1), true); }
          if (e.key === "ArrowLeft") { e.preventDefault(); studioGo(cur + (rtl ? 1 : -1), true); }
        }}>
        <div className="tk-grid" style={{ gridTemplateColumns: cols, gridTemplateRows: rows }}>
          {canPlay ? <button className={`tl-play ${play ? "on" : ""}`} id="tlPlay" style={at(1, 1)} aria-label={t(play ? "stop_play" : "play_ad")} title={t(play ? "stop_play" : "play_ad")} onClick={togglePlay}>{play ? ICON_PAUSE : ICON_PLAY_L}</button> : null}
          <div className="tk-col" style={{ gridRow: "2 / -1", gridColumn: col(cur) }} />
          {S.map((_, j) => sceneDone(j) ? <div key={"d" + j} className="tk-done" style={{ gridRow: "2 / -1", gridColumn: col(j) }} /> : null)}
          {S.map((_, j) => <span key={"t" + j} className="tk-t" style={at(1, col(j))}><span>{clock(starts[j])}{sceneDone(j) ? <i className="tk-done-mark" title={t("scene_all_done")} aria-label={t("scene_all_done")}>{CHECK_SM}</i> : null}</span>{j === S.length - 1 ? <em>{clock(total)}</em> : null}</span>)}
          {TRACKS.map(([k, ico, r]) => <button key={"h" + k} className={`tk-h ${lit(k) ? "on" : ""}`} style={at(r, 1)} data-tk={k} title={t("tk_" + k)} onClick={() => open(k, cur)}>{ico}<span>{t("tk_" + k)}</span></button>)}
          {S.map((x, j) => { const l = lineOf(j), w = l ? l.text : "";
            return blk("text", j, w || x.overlay ? "" : "empty", at(2, col(j)), <>{x.overlay ? <b>{x.overlay}</b> : null}<span dir="auto">{w.slice(0, 80)}</span></>, `${t("tk_text")} ${j + 1}`); })}
          {S.map((x, j) => {
            const run = x.st_image === "running" || x.st_clip === "running", bad = x.st_image === "error" || x.st_clip === "error" || !!x.err;
            const pic = x.image ? file(x.image) : "", old = picOutdated(P, x);
            const dropCls = drag && drag.over === j ? (drag.after ? "drop-after" : "drop-before") : "";
            return (
              <button key={"v" + j} className={`tl-seg tk-b tk-video ${lit("video") ? "lit" : ""} ${j === cur ? "sel" : ""} ${pic ? "has-pic" : "todo"} ${old ? "old" : ""} ${bad ? "error" : ""} ${play && play.j === j ? "playing" : ""} ${drag && drag.from === j ? "dragging" : ""} ${dropCls}`}
                title={old ? t("pic_outdated") : undefined}
                style={{ ...at(3, col(j)), ["--d" as string]: secs(j), ...(pic ? { backgroundImage: `url('${pic}')` } : {}) }}
                data-seg={j} draggable={edit ? true : undefined} role="option" aria-selected={j === cur}
                aria-label={`${t("scene")} ${j + 1}, ${x.type === "talking" ? t("talking") : t("broll")}, ${secs(j)} s`}
                onClick={() => open("video", j)}
                onDragStart={edit ? (e) => { setDrag({ from: j }); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(j)); } : undefined}
                onDragEnd={edit ? () => setDrag(null) : undefined}
                onDragOver={edit ? (e) => {
                  if (!drag) return; e.preventDefault();
                  const r = e.currentTarget.getBoundingClientRect(), after = (e.clientX - r.left) > r.width / 2;
                  if (drag.over !== j || drag.after !== after) setDrag({ ...drag, over: j, after });
                } : undefined}
                onDragLeave={edit ? () => { if (drag && drag.over === j) setDrag({ from: drag.from }); } : undefined}
                onDrop={edit ? (e) => { e.preventDefault(); onDrop(j); } : undefined}>
                <span className="tl-n">{j + 1}</span><span className="tk-kind">{x.type === "talking" ? ICON_MIC : ICON_TAG}</span>
                {run ? <span className="tl-run" aria-label={t("working")} /> : old ? <span className="tk-old" aria-label={t("pic_outdated")}>!</span> : x.clip ? <span className="tk-clip">{ICON_PLAY}</span> : null}</button>
            );
          })}
          {edit ? [...S.map((_, j) => j), S.length].map((k) => (
            <button key={"i" + k} className={`tl-ins ${k === S.length ? "end" : ""} ${menuAt === k ? "open" : ""}`} style={{ gridRow: "2 / -1", gridColumn: 2 + 2 * k }} data-ins={k}
              aria-label={t("add_scene_here", { n: k + 1 })} title={t("add_scene_here", { n: k + 1 })}
              onClick={(e) => { e.stopPropagation(); setMenuAt(menuAt === k ? null : k); }}><span>+</span></button>
          )) : null}
          {runs((j) => faceOf(j) || "none").map((r) => blk("actor", r.j, r.k === "none" ? "empty" : "", at(4, col(r.j), span(r)),
            r.k === "none" ? <span>{t("st_no_actor")}</span> : <><img src={r.k} alt="" />{actorName(r.j) ? <span>{actorName(r.j)}</span> : null}</>, `${t("tk_actor")} ${r.j + 1}`))}
          {runs((j) => { const p = placeOf(j); return p ? p.image : "none"; }).map((r) => blk("place", r.j, r.k === "none" ? "empty" : "", at(5, col(r.j), span(r)),
            r.k === "none" ? <span>{t("st_no_place")}</span> : <img src={file(r.k)} alt="" />, `${t("tk_place")} ${r.j + 1}`))}
          {S.map((_, j) => { const l = lineOf(j);
            if (!l) return blk("voice", j, "silent", at(6, col(j)), <span>{t("tk_silent")}</span>, `${t("tk_voice")} ${j + 1}`);
            if (l.st === "running") return blk("voice", j, "", at(6, col(j)), <span className="tl-run" />, `${t("tk_voice")} ${j + 1}`);
            if (!l.converted) return blk("voice", j, "empty", at(6, col(j)), <span>{t(l.recording ? "tk_convert" : "tk_record")}</span>, `${t("tk_voice")} ${j + 1}`);
            return blk("voice", j, "done", at(6, col(j)), <Wave url={file(l.converted)} />, `${t("tk_voice")} ${j + 1}, ${(l.duration || 0).toFixed(1)} s`);
          })}
          {cfg.music ? blk("music", cur, "", { gridRow: 7, gridColumn: "2 / -1" }, <span>{t("tk_music_bar")}</span>, t("tk_music"), "bar") : null}
          {play && play.j != null && play.j < S.length ? <div className="tk-play" style={{ gridRow: "1 / -1", gridColumn: col(play.j), ["--d" as string]: secs(play.j) }}><i /></div> : null}
        </div>
      </div>
      <div className="tl-menu" id="tlMenu" role="menu" hidden={menuAt === null} ref={menuRef} onKeyDown={(e) => { if (e.key === "Escape") setMenuAt(null); }}>
        <button role="menuitem" data-new="talking" onClick={() => { const k = menuAt!; setMenuAt(null); scriptInsert(k, "talking"); }}>{ICON_MIC}<span><b>{t("blk_talking")}</b><small>{t("add_talking_sub")}</small></span></button>
        <button role="menuitem" data-new="broll" onClick={() => { const k = menuAt!; setMenuAt(null); scriptInsert(k, "broll"); }}>{ICON_TAG}<span><b>{t("blk_broll")}</b><small>{t("add_broll_sub")}</small></span></button></div>
    </>
  );
}
