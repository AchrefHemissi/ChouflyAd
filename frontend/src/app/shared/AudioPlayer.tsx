// A voice to listen to, in the app's look: play, its waveform (click to jump), the time. With two sources
// (your recording, the AI voice) a switch picks the one to hear. One player plays at a time.
import { useEffect, useRef, useState } from "react";
import { t } from "../../lib/i18n";
import { usePeaks } from "./waves";

export type Source = { label: string; url: string };

let playing: HTMLAudioElement | null = null;
const clock = (s: number) => (Number.isFinite(s) ? `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}` : "0:00");

export function AudioPlayer({ sources }: { sources: Source[] }) {
  const [pick, setPick] = useState(sources.length - 1);
  const src = sources[Math.min(pick, sources.length - 1)];
  const ref = useRef<HTMLAudioElement>(null);
  const [on, setOn] = useState(false);
  const [at, setAt] = useState(0);
  const [dur, setDur] = useState(0);
  const peaks = usePeaks(src?.url || "");

  useEffect(() => { setOn(false); setAt(0); }, [src?.url]);
  useEffect(() => () => { const a = ref.current; if (a && playing === a) { a.pause(); playing = null; } }, []);
  if (!src) return null;

  const toggle = () => {
    const a = ref.current; if (!a) return;
    if (!a.paused) { a.pause(); return; }
    if (playing && playing !== a) playing.pause();
    playing = a; a.play().catch(() => setOn(false));
  };
  const seek = (e: React.MouseEvent<HTMLDivElement>) => {
    const a = ref.current, r = e.currentTarget.getBoundingClientRect(); if (!a || !dur) return;
    const x = (document.documentElement.dir === "rtl" ? r.right - e.clientX : e.clientX - r.left) / r.width;
    a.currentTime = Math.max(0, Math.min(1, x)) * dur; setAt(a.currentTime);
  };
  const bars = peaks && peaks.length ? peaks : Array.from({ length: 60 }, () => 0.18);
  const done = dur ? at / dur : 0;

  return (
    <div className="aplayer">
      {sources.length > 1 ? (
        <div className="ap-tabs" role="group">{sources.map((s, i) => (
          <button key={s.url} type="button" className={i === pick ? "on" : ""} aria-pressed={i === pick} onClick={() => setPick(i)}>{s.label}</button>
        ))}</div>
      ) : <small className="ap-label">{src.label}</small>}
      <div className="ap-row">
        <button type="button" className="ap-btn" onClick={toggle} aria-label={t(on ? "au_pause" : "au_play")} title={t(on ? "au_pause" : "au_play")}>
          {on ? <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" fill="currentColor" /></svg>
            : <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>}
        </button>
        <div className={"ap-wave" + (peaks === null ? " loading" : "")} onClick={seek} aria-hidden="true">
          {bars.map((v, i) => <i key={i} className={i / bars.length < done ? "p" : ""} style={{ height: `${Math.max(10, v * 100)}%` }} />)}
        </div>
        <span className="ap-time">{clock(at)} / {clock(dur)}</span>
      </div>
      <audio ref={ref} src={src.url} preload="metadata"
        onPlay={() => setOn(true)} onPause={() => setOn(false)} onEnded={() => { setOn(false); setAt(0); }}
        onTimeUpdate={(e) => setAt(e.currentTarget.currentTime)} onLoadedMetadata={(e) => setDur(e.currentTarget.duration)} />
    </div>
  );
}
