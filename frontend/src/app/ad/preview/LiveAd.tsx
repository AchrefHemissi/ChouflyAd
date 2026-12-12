// The live preview of one ad, opened from outside its page (the home page's viewer): loads the ad, then plays it.
import { useEffect, useState } from "react";
import { api, fileOf } from "../../../lib/api";
import { useSession } from "../../session";
import type { Project } from "../model";
import LivePreview from "./LivePreview";

export default function LiveAd({ pid }: { pid: string }) {
  const [P, setP] = useState<Project | null>(null);
  const subtitles = !!(useSession((s) => s.cfg) || {}).subtitles;
  useEffect(() => { api<Project>(`/api/projects/${pid}`).then(setP).catch(() => {}); }, [pid]);
  if (!P) return <div className="frame tall"><span>…</span></div>;
  return <LivePreview P={P} file={(rel) => fileOf(pid, rel)} subtitles={subtitles} onUpdate={setP} width={360} />;
}
