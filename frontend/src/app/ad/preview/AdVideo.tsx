// The ad as a React video (Remotion), drawn like the final video (backend services/assemble.py): the same
// 1080 x 1920 canvas, the same font file (assets/fonts, loaded by LivePreview before anything is drawn), the
// same sizes, places and colours. Pillow draws text from its ascender line; so does CSS with line-height
// "normal" on this font, so a text placed at y in both lands on the same pixels.
import type { CSSProperties, ReactNode } from "react";
import { AbsoluteFill, Audio, Freeze, Img, Sequence, Video, interpolate, useCurrentFrame } from "remotion";
import { H, W, type PAd, type PBed, type PEnd, type PScene } from "./fromAd";

export const AD_FONT = "ChouflyAdFont";      // the FontFace LivePreview loads from /api/preview/font
const font = (size: number): CSSProperties => ({ fontFamily: `${AD_FONT}, sans-serif`, fontWeight: 700, fontSize: size, lineHeight: "normal", whiteSpace: "nowrap" });
const GLYPH_TOP = 0.18;                      // where the letters start below the ascender line, in font sizes

// assemble._fit: the size goes down 4 px at a time until the text fits
let ctx: CanvasRenderingContext2D | null = null;
export function fit(text: string, size: number, maxW: number, min = 40): number {
  ctx = ctx || document.createElement("canvas").getContext("2d");
  if (!ctx) return size;
  let s = size;
  for (;;) {
    ctx.font = `700 ${s}px ${AD_FONT}`;
    if (ctx.measureText(text).width <= maxW || s <= min) return s;
    s -= 4;
  }
}

const full: CSSProperties = { width: "100%", height: "100%", objectFit: "cover" };
const centred = (top: number, child: ReactNode) => (
  <div style={{ position: "absolute", top, left: 0, width: W, display: "flex", justifyContent: "center" }}>{child}</div>
);

/** Where the letters of `text` start below the ascender line and how tall they are (Pillow's textbbox). */
function ink(text: string, size: number): { top: number; h: number; line: number } {
  ctx = ctx || document.createElement("canvas").getContext("2d");
  if (ctx) {
    ctx.font = `700 ${size}px ${AD_FONT}`;
    const m = ctx.measureText(text);
    if (m.fontBoundingBoxAscent) {
      return { top: m.fontBoundingBoxAscent - m.actualBoundingBoxAscent, h: m.actualBoundingBoxAscent + m.actualBoundingBoxDescent,
               line: m.fontBoundingBoxAscent + m.fontBoundingBoxDescent };
    }
  }
  return { top: GLYPH_TOP * size, h: 0.97 * size, line: 1.164 * size };
}

/** A rounded box around the letters with 30 px above and below them (assemble.overlay_png, end_card_png). */
function Boxed({ text, size, y, bg, color, radius, padX, soft }: { text: string; size: number; y: number; bg: string; color: string; radius: number; padX: number; soft?: boolean }) {
  const k = ink(text, size);
  return centred(y + k.top - 30,
    <span dir="auto" style={{ ...font(size), color, background: bg, borderRadius: radius, boxShadow: soft ? `0 0 2px 1px ${bg}` : undefined,
      padding: `${30 - k.top}px ${padX}px ${k.top + k.h + 30 - k.line}px` }}>{text}</span>);
}

function Label({ text, y }: { text: string; y: number }) {
  return <Boxed text={text} size={fit(text, 84, W - 160)} y={H * y} bg="rgba(0,0,0,.65)" color="#fff" radius={26} padX={30} soft />;
}

function Subtitle({ text, y }: { text: string; y: number }) {
  const size = fit(text, 76, W - 120, 64);
  return centred(H * y, <span dir="auto" style={{ ...font(size), color: "#fff",
    WebkitTextStroke: `${2 * Math.max(5, Math.floor(size / 11))}px rgba(15,13,12,.92)`, paintOrder: "stroke fill" }}>{text}</span>);
}

function SceneView({ s, mute }: { s: PScene; mute?: boolean }) {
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
      {s.voice && !mute ? <Audio src={s.voice} volume={s.volume} /> : null}
      {s.overlay ? <Sequence from={s.overlayAt} layout="none"><Label text={s.overlay} y={s.labelY} /></Sequence> : null}
      {s.captions.map((c, k) => (
        <Sequence key={k} from={c.from} durationInFrames={Math.max(1, c.to - c.from)} layout="none"><Subtitle text={c.text} y={s.captionY} /></Sequence>
      ))}
    </AbsoluteFill>
  );
}

function EndCard({ e, backdrop }: { e: PEnd; backdrop: ReactNode }) {
  const f = useCurrentFrame();
  const opacity = interpolate(f, [0, e.fade], [0, 1], { extrapolateRight: "clamp" });
  const brand = e.brand.trim(), offer = e.offer.trim(), cta = e.cta.trim();
  return (
    <AbsoluteFill style={{ opacity, background: "#0c0a09" }}>
      <AbsoluteFill style={{ filter: "blur(28px)", transform: "scale(1.1)" }}>{backdrop}</AbsoluteFill>
      <AbsoluteFill style={{ background: "rgba(12,10,9,.59)" }} />
      {e.logo
        // the logo on a light rounded card, its bottom at 45.5 % (assemble.end_card_png)
        ? <div style={{ position: "absolute", left: 0, width: W, bottom: H - H * 0.455, display: "flex", justifyContent: "center" }}>
            <div style={{ background: "rgba(255,255,255,.92)", borderRadius: 34, padding: 36, display: "flex" }}>
              <Img src={e.logo} style={{ maxWidth: 600, maxHeight: 330, display: "block" }} /></div></div>
        : brand ? centred(H * 0.38, <span dir="auto" style={{ ...font(fit(brand, 150, W - 160, 70)), color: "#fff" }}>{brand}</span>) : null}
      {offer ? centred(H * 0.48, <span dir="auto" style={{ ...font(fit(offer, 72, W - 200, 40)), color: "rgba(255,255,255,.92)" }}>{offer}</span>) : null}
      {cta ? <Boxed text={cta} size={fit(cta, 64, W - 260, 40)} y={H * 0.57} bg="#f9cda8" color="#1e1b18" radius={60} padX={46} /> : null}
    </AbsoluteFill>
  );
}

/** The chouflyAd mark on ads made with trial credits (assemble.watermark_png), top left. */
function Watermark() {
  const x = 56, y = 120, r = 22, px = x + 3 * r + 8;
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: x - 22, top: y - 20, height: 2 * r + 40, borderRadius: 40, background: "rgba(20,18,16,.47)",
        display: "flex", alignItems: "center", paddingLeft: 22, paddingRight: 26 }}>
        <svg width={4 * r + 6} height={2 * r} style={{ display: "block" }}>
          <circle cx={r} cy={r} r={r} fill="rgba(255,255,255,.86)" />
          <circle cx={3 * r + 6} cy={r} r={r} fill="rgba(249,205,168,.86)" />
          <ellipse cx={r + 6} cy={r - 2} rx={8} ry={8} fill="rgba(30,27,24,.9)" />
          <polygon points={`${px - x},${r - 11} ${px - x},${r + 11} ${px - x + 16},${r}`} fill="rgba(30,27,24,.9)" />
        </svg>
        <span style={{ ...font(46), color: "rgba(255,255,255,.9)", marginLeft: 20 }}>chouflyAd</span>
      </div>
    </AbsoluteFill>
  );
}

/** A sound under the whole ad, looping, fading in at the start and out over the last second (join_command). */
function Bed({ b, total }: { b: PBed; total: number }) {
  const fps = 30;
  return <Audio src={b.src} loop volume={(f) => b.volume
    * (b.fadeIn ? Math.min(1, f / b.fadeIn) : 1)
    * interpolate(f, [total - fps, total], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />;
}

export function AdVideo({ ad }: { ad: PAd }) {
  let at = 0;
  const parts = ad.scenes.map((s, j) => {
    const from = at;
    at += s.frames;
    return <Sequence key={j} from={from} durationInFrames={s.frames}><SceneView s={s} /></Sequence>;
  });
  const total = at + (ad.end ? ad.end.frames : 0);
  // the end card: the last scene's last frame held, the card fading in over it, on that frame blurred
  // (join_command's xfade after a tpad; end_card_png blurs the ad's last frame)
  const last = ad.scenes[ad.scenes.length - 1];
  const held = last ? <Freeze frame={last.frames - 1}><SceneView s={last} mute /></Freeze> : null;
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {parts}
      {ad.end ? <Sequence from={at} durationInFrames={ad.end.frames}>{held}<EndCard e={ad.end} backdrop={held} /></Sequence> : null}
      {ad.watermark ? <Watermark /> : null}
      {ad.beds.map((b, k) => <Bed key={k} b={b} total={total} />)}
    </AbsoluteFill>
  );
}
