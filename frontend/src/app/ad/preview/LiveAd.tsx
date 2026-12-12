// The live preview of one ad, from outside its page (the home page: its viewer, or its card with `tile`): loads
// the ad, then plays it.
import { useEffect, useState } from "react";
import { api, fileOf } from "../../../lib/api";
import { useSession } from "../../session";
import type { Project } from "../model";
import LivePreview from "./LivePreview";

export default function LiveAd({ pid, tile, playing }: { pid: string; tile?: boolean; playing?: boolean }) {
  const [P, setP] = useState<Project | null>(null);
  const subtitles = !!(useSession((s) => s.cfg) || {}).subtitles;
  useEffect(() => { api<Project>(`/api/projects/${pid}`).then(setP).catch(() => {}); }, [pid]);
  if (!P) return tile ? null : <div className="frame tall"><span>…</span></div>;
  return <LivePreview P={P} file={(rel) => fileOf(pid, rel)} subtitles={subtitles} onUpdate={setP} width={360} tile={tile} playing={playing} />;
}
