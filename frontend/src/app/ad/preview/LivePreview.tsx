// The whole ad playing live in the browser (Remotion), before it is put together (decision 010). Loaded with
// the editor and with an ad shown on the home page, so the rest of the app doesn't carry Remotion.
import { useEffect, useMemo, useRef, useState } from "react";
import { Player, type PlayerRef } from "@remotion/player";
import { post } from "../../../lib/api";
import type { Project } from "../model";
import { setP } from "../store";
import { AD_FONT, AdVideo } from "./AdVideo";
import { FPS, H, W, fromAd, totalFrames } from "./fromAd";

/** A clip's length in seconds, read by the browser (0 when it can't be read). */
const clipLength = (src: string) => new Promise<number>((done) => {
  const v = document.createElement("video");
  v.preload = "metadata";
  v.onloadedmetadata = () => done(Number.isFinite(v.duration) ? v.duration : 0);
  v.onerror = () => done(0);
  v.src = src;
});

/** The final video's font (the same file the server draws with), loaded once before anything is drawn. */
let fontReady: Promise<unknown> | null = null;
const loadFont = () => (fontReady = fontReady || new FontFace(AD_FONT, "url(/api/preview/font)", { weight: "700" })
  .load().then((f) => document.fonts.add(f)).catch(() => {}));

export default function LivePreview({ P, file, subtitles, onUpdate = setP, width = 300, tile, playing, at }: {
  P: Project; file: (rel?: string | null) => string; subtitles: boolean;
  onUpdate?: (P: Project) => void;     // the ad after the server measured what the preview lacks
  width?: number;
  /** a home-page card: fills it, no sound, no controls, plays while `playing` (and asks the server nothing) */
  tile?: boolean; playing?: boolean;
  /** the editor's chosen scene: the preview stops at its start whenever another scene is chosen */
  at?: number;
}) {
  // each clip's real length, so a clip shorter than its scene holds its last frame (as ffmpeg's tpad does)
  const clips = useMemo(() => (P.script?.scenes || []).map((s) => s.clip).filter((c): c is string => !!c), [P.script]);
  const [secs, setSecs] = useState<Record<string, number> | null>(null);
  const [font, setFont] = useState(false);
  useEffect(() => { loadFont().then(() => setFont(true)); }, []);
  // once per opening: the server measures what the preview lacks (faces, voice loudness, the place sound)
  useEffect(() => { if (!tile) post<Project>(`/api/projects/${P.id}/preview`).then(onUpdate).catch(() => {}); }, [P.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    let live = true;
    Promise.all(clips.map((c) => clipLength(file(c)).then((n) => [c, n] as const)))
      .then((pairs) => { if (live) setSecs(Object.fromEntries(pairs)); });
    return () => { live = false; };
  }, [clips.join("|")]);   // eslint-disable-line react-hooks/exhaustive-deps
  const ad = useMemo(() => {
    const a = fromAd(P, file, subtitles, secs || {});
    return tile ? { ...a, beds: [], scenes: a.scenes.map((s) => ({ ...s, voice: "" })) } : a;   // a card: no sound to load
  }, [P, secs, subtitles, tile]);   // eslint-disable-line react-hooks/exhaustive-deps
  const player = useRef<PlayerRef>(null);
  const shown = !!secs && font;
  useEffect(() => { const p = player.current; if (tile && p) { if (playing) p.play(); else p.pause(); } }, [tile, playing, shown]);
  useEffect(() => {
    const p = player.current;
    if (tile || at == null || !p || at >= ad.scenes.length) return;
    p.pause();
    p.seekTo(ad.scenes.slice(0, at).reduce((n, s) => n + s.frames, 0));
  }, [at, shown]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!shown) return tile ? null : <div className="frame tall"><span>…</span></div>;
  if (tile) return (
    <Player ref={player} component={AdVideo} inputProps={{ ad }} durationInFrames={totalFrames(ad)} fps={FPS}
      compositionWidth={W} compositionHeight={H} loop initiallyMuted
      style={{ width: "100%", height: "100%" }} acknowledgeRemotionLicense />
  );
  return (
    <Player ref={player} component={AdVideo} inputProps={{ ad }} durationInFrames={totalFrames(ad)} fps={FPS}
      compositionWidth={W} compositionHeight={H} controls clickToPlay
      style={{ width, aspectRatio: `${W} / ${H}`, borderRadius: 20, overflow: "hidden" }}
      acknowledgeRemotionLicense />
  );
}
