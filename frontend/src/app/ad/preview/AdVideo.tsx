// Remotion trial (#20): the ad as a React video. Drawn on the same 1080 x 1920 canvas as the final video's
// labels and subtitles (backend services/assemble.py), so sizes and places match.
import type { CSSProperties } from "react";
import { AbsoluteFill, Audio, Freeze, Img, Sequence, Video, interpolate, useCurrentFrame } from "remotion";
import { H, W, type PAd, type PEnd, type PScene } from "./fromAd";

const FONT = `"Arial", "DejaVu Sans", "Noto Sans Arabic", sans-serif`;   // the backend's fonts (config.FONT_CANDIDATES)
const LABEL_Y = 0.10, CAPTION_Y = 0.70;      // assemble.places() without a face: the top, and the subtitle line

const full: CSSProperties = { width: "100%", height: "100%", objectFit: "cover" };

function Label({ text }: { text: string }) {
  return (
    <AbsoluteFill style={{ top: H * LABEL_Y - 30, alignItems: "center", justifyContent: "flex-start" }}>
      <span dir="auto" style={{ fontFamily: FONT, fontWeight: 700, fontSize: 84, lineHeight: 1.15, color: "#fff",
        background: "rgba(0,0,0,.65)", borderRadius: 26, padding: "18px 30px", maxWidth: W - 160, textAlign: "center" }}>{text}</span>
    </AbsoluteFill>
  );
}

function Subtitle({ text }: { text: string }) {
  return (
    <AbsoluteFill style={{ top: H * CAPTION_Y, alignItems: "center", justifyContent: "flex-start" }}>
      <span dir="auto" style={{ fontFamily: FONT, fontWeight: 700, fontSize: 76, lineHeight: 1.1, color: "#fff",
        WebkitTextStroke: "14px rgba(15,13,12,.92)", paintOrder: "stroke fill", maxWidth: W - 120, textAlign: "center" }}>{text}</span>
    </AbsoluteFill>
  );
}

function SceneView({ s }: { s: PScene }) {
  // the clip as the model made it, its own sound off (the voice is the sound, as in the final video);
  // a clip shorter than its scene holds its last frame
  const clip = s.clipFrames ? Math.min(s.clipFrames, s.frames) : s.frames;
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {s.image ? <Img src={s.image} style={full} /> : null}
      {s.video ? <>
        <Sequence durationInFrames={clip} layout="none"><AbsoluteFill><Video src={s.video} muted style={full} /></AbsoluteFill></Sequence>
        {s.clipFrames && s.clipFrames < s.frames ? <Sequence from={s.clipFrames} layout="none">
          <AbsoluteFill><Freeze frame={s.clipFrames - 1}><Video src={s.video} muted style={full} /></Freeze></AbsoluteFill></Sequence> : null}
      </> : null}
      {s.voice ? <Audio src={s.voice} /> : null}
      {s.overlay ? <Sequence from={s.overlayAt} layout="none"><Label text={s.overlay} /></Sequence> : null}
      {s.captions.map((c, k) => (
        <Sequence key={k} from={c.from} durationInFrames={Math.max(1, c.to - c.from)} layout="none"><Subtitle text={c.text} /></Sequence>
      ))}
    </AbsoluteFill>
  );
}

function EndCard({ e }: { e: PEnd }) {
  const f = useCurrentFrame();
  const opacity = interpolate(f, [0, e.fade], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity, background: "#0c0a09" }}>
      {e.still ? <Img src={e.still} style={{ ...full, filter: "blur(28px)", transform: "scale(1.1)" }} /> : null}
      <AbsoluteFill style={{ background: "rgba(12,10,9,.59)" }} />
      {e.brand ? <div dir="auto" style={{ position: "absolute", top: H * 0.38, width: "100%", textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 150, color: "#fff" }}>{e.brand}</div> : null}
      {e.offer ? <div dir="auto" style={{ position: "absolute", top: H * 0.48, width: "100%", textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 72, color: "rgba(255,255,255,.92)" }}>{e.offer}</div> : null}
      {e.cta ? <div style={{ position: "absolute", top: H * 0.57, width: "100%", display: "flex", justifyContent: "center" }}>
        <span dir="auto" style={{ fontFamily: FONT, fontWeight: 700, fontSize: 64, color: "#1e1b18", background: "#f9cda8", borderRadius: 60, padding: "22px 46px" }}>{e.cta}</span></div> : null}
    </AbsoluteFill>
  );
}

export function AdVideo({ ad }: { ad: PAd }) {
  let at = 0;
  const parts = ad.scenes.map((s, j) => {
    const from = at;
    at += s.frames;
    return <Sequence key={j} from={from} durationInFrames={s.frames}><SceneView s={s} /></Sequence>;
  });
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {parts}
      {ad.end ? <Sequence from={at - ad.end.fade} durationInFrames={ad.end.frames + ad.end.fade}><EndCard e={ad.end} /></Sequence> : null}
    </AbsoluteFill>
  );
}
