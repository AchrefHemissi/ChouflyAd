// Download an ad's video as it is now (decision 010): the last MP4 when it still matches the ad, else the server
// puts the latest version together first. Used where the ad's own page isn't open (the home page).
import { api, fileOf, post } from "../../lib/api";
import { errText, t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import type { Project } from "../ad/model";

const save = (pid: string, rel: string, name: string) => {
  const a = document.createElement("a"); a.href = fileOf(pid, rel); a.download = `${name || "ad"}.mp4`; a.click();
};
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** True when the file was given; false when it couldn't be made (the reason is shown). */
export async function downloadLatest(pid: string, name: string): Promise<boolean> {
  let P = await api<Project>(`/api/projects/${pid}`);
  if (!(P.final.video && P.final.fresh)) {
    toast(t("preparing_video"));
    await post(`/api/projects/${pid}/final`);
    for (let k = 0; k < 450; k++) {               // up to 15 minutes, checked every 2 s
      await pause(2000);
      P = await api<Project>(`/api/projects/${pid}`);
      if (P.final.st === "error") { toast(errText(P.final.err as never) || t("err_unexpected")); return false; }
      if (P.final.st === "done" && P.final.video && P.final.fresh) break;
    }
  }
  if (!(P.final.video && P.final.fresh)) return false;
  save(pid, P.final.video, name);
  return true;
}
