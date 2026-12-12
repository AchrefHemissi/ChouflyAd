// Remotion trial (#20): the whole ad playing live in the browser, before it is put together. Loaded only
// when opened (React.lazy in the Video step), so the rest of the app doesn't carry Remotion.
import { useEffect, useMemo, useState } from "react";
import { Player } from "@remotion/player";
import type { Project } from "../model";
import { AdVideo } from "./AdVideo";
import { FPS, H, W, fromAd, totalFrames } from "./fromAd";

/** A clip's length in seconds, read by the browser (0 when it can't be read). */
const clipLength = (src: string) => new Promise<number>((done) => {
  const v = document.createElement("video");
  v.preload = "metadata";
  v.onloadedmetadata = () => done(Number.isFinite(v.duration) ? v.duration : 0);
  v.onerror = () => done(0);
  v.src = src;
});

export default function LivePreview({ P, file, subtitles }: { P: Project; file: (rel?: string | null) => string; subtitles: boolean }) {
  // each clip's real length, so a clip shorter than its scene holds its last frame (as ffmpeg's tpad does)
  const clips = useMemo(() => (P.script?.scenes || []).map((s) => s.clip).filter((c): c is string => !!c), [P.script]);
  const [secs, setSecs] = useState<Record<string, number> | null>(null);
  useEffect(() => {
    let live = true;
    Promise.all(clips.map((c) => clipLength(file(c)).then((n) => [c, n] as const)))
      .then((pairs) => { if (live) setSecs(Object.fromEntries(pairs)); });
    return () => { live = false; };
  }, [clips.join("|")]);   // eslint-disable-line react-hooks/exhaustive-deps
  const ad = useMemo(() => fromAd(P, file, subtitles, secs || {}), [P, secs, subtitles]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!secs) return <div className="frame tall"><span>…</span></div>;
  return (
    <Player component={AdVideo} inputProps={{ ad }} durationInFrames={totalFrames(ad)} fps={FPS}
      compositionWidth={W} compositionHeight={H} controls clickToPlay
      style={{ width: 300, aspectRatio: `${W} / ${H}`, borderRadius: 20, overflow: "hidden" }}
      acknowledgeRemotionLicense />
  );
}
