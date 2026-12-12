// Making and deleting ads, from the sidebar, the home page or an ad (web/js/app.js: newAd, deleteAd).
import { api, del } from "../../lib/api";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { confirmBox } from "../confirm";
import { adPath, go } from "../nav";

export async function newAd() {
  const fd = new FormData(); fd.append("name", t("new_ad_name"));
  const p = await api<{ id: string }>("/api/projects", { method: "POST", body: fd });
  go(adPath(p.id, "product"));
}

/** Asks first. Resolves true when the ad was deleted. */
export async function deleteAd(id: string, name: string): Promise<boolean> {
  if (!(await confirmBox(t("delete_ad_q", { name }), t("delete_ad_text")))) return false;
  try {
    await del(`/api/projects/${id}`);
    toast(t("ad_deleted"));
    return true;
  } catch (_) { return false; }
}
