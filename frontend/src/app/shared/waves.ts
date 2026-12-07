// The shape of a voice, drawn from the audio itself: read once per file, then kept.
import { create } from "zustand";

const WAVES = new Map<string, number[] | null>();
const useRead = create<{ n: number }>(() => ({ n: 0 }));
let CTX: AudioContext | null = null;

/** 60 bars between 0 and 1; null while the file is read, [] when it can't be. */
export function usePeaks(url: string): number[] | null {
  useRead((s) => s.n);
  if (url && !WAVES.has(url)) {
    WAVES.set(url, null);
    fetch(url).then((r) => r.arrayBuffer()).then((buf) => {
      CTX = CTX || new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
      return CTX.decodeAudioData(buf);
    }).then((audio) => {
      const d = audio.getChannelData(0), n = 60, step = Math.floor(d.length / n) || 1, out: number[] = [];
      for (let i = 0; i < n; i++) { let m = 0; for (let k = i * step; k < (i + 1) * step && k < d.length; k += 16) m = Math.max(m, Math.abs(d[k])); out.push(m); }
      const top = Math.max(...out, 0.01);
      WAVES.set(url, out.map((v) => v / top));
    }).catch(() => WAVES.set(url, [])).finally(() => useRead.setState((s) => ({ n: s.n + 1 })));
  }
  return url ? WAVES.get(url) ?? null : [];
}
