// 1 · Product: the photos, the brand, what is sold, the video quality (web/js/app.js: renderProduct).
import { useEffect, useState } from "react";
import { api, del, putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { confirmBox } from "../../confirm";
import { libCreateFromAd } from "../../pages/Library";
import { refreshSide } from "../../session";
import { quality, type Project } from "../model";
import { render, setP, useAd } from "../store";
import { useView } from "../ui";
import { SkelLines } from "../../shared/Skeleton";

type Brand = { id: number; name: string; description: string; has_logo: boolean; created: number };

// the details are saved a moment after typing stops
let saveTimer: ReturnType<typeof setTimeout> | undefined;

export function Product() {
  const { P, card, cfg, file } = useView();
  const [over, setOver] = useState(false);
  const q = quality(P, cfg);

  const saveInfo = () => { clearTimeout(saveTimer); saveTimer = setTimeout(quiet(async () => {
    const box = document.getElementById("info") as HTMLTextAreaElement | null, P0 = useAd.getState().P;
    if (!box || !P0 || box.value === P0.info) return;
    setP(await putJSON<Project>(`/api/projects/${P0.id}`, { info: box.value })); toast(t("saved"));
    refreshSide();          // an ad without a name of its own is named from these details: show it everywhere
  }), 400); };

  const pickQuality = (v: string, locked: boolean) => quiet(async () => {
    if (q === v || locked) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { quality: v })); render(); toast(t("saved"));
  });
  const addPhotos = quiet(async (files: FileList | null) => {
    if (!files || !files.length) return;
    const fd = new FormData(); [...files].forEach((f) => fd.append("photos", f));
    setP(await api<Project>(`/api/projects/${P.id}/photos`, { method: "POST", body: fd })); render(); toast(t("photos_added"));
  });
  const removePhoto = (k: number) => quiet(async () => {
    if (!(await confirmBox(t("remove_photo_q"), t("remove_photo_text"), t("remove")))) return;
    setP(await del<Project>(`/api/projects/${P.id}/photos/${k}`)); render(); toast(t("photo_removed"));
  });

  return (
    <>
      <div className="photos">
        {P.photos.map((ph, k) => <figure key={k} className="photo"><img src={file(ph)} alt={`${t("photo")} ${k + 1}`} />
          <button className="icon-btn x" data-delphoto={k} title={t("remove_photo")} aria-label={`${t("remove_photo")} ${k + 1}`} onClick={removePhoto(k)}>✕</button></figure>)}
        <label className={"add-photo" + (over ? " over" : "")} id="dropZone"
          onDragEnter={() => setOver(true)} onDragOver={() => setOver(true)} onDragLeave={() => setOver(false)} onDrop={() => setOver(false)}>
          <input type="file" id="photoIn" accept="image/*" multiple onChange={(e) => addPhotos(e.target.files)} />
          <span className="plus">+</span><span>{P.photos.length ? t("add_photos") : t("drop_photos")}</span></label>
      </div>
      <div className="fields">
        <div className="brand-box"><span className="field-label">{t("brand")}</span>
          <Brands P={P} onNew={() => libCreateFromAd("brands", P.id, card)} /></div>
        <label>{t("info")}<textarea id="info" rows={4} dir="auto" placeholder={t("info_ph")} defaultValue={P.info} onInput={saveInfo} /></label>
        <div className="quality-box"><span className="field-label">{t("q_title")}</span>
          <div className="choices quality" role="radiogroup" aria-label={t("q_title")}>{["standard", "hd"].map((v) => {
            const locked = v === "hd" && P.hd_ok === false;
            return (
              <button key={v} className={`choice ${q === v ? "on" : ""} ${locked ? "locked" : ""}`} role="radio" aria-checked={q === v} data-q={v} aria-disabled={locked ? true : undefined} onClick={pickQuality(v, locked)}>
                <b>{t("q_" + v)}{locked ? <span className="q-lock">{t("q_paid")}</span> : null}</b><span>{t("q_" + v + "_sub")}</span></button>
            ); })}</div>
          <p className="muted small">{P.hd_ok === false ? <>{t("q_free_note")} <a className="link" href="/#pricing">{t("see_plans")}</a></> : t("q_note")}</p></div>
      </div>
    </>
  );
}

// The account's brands: name, description, logo. Picked once per ad, like an actor or a place: click a
// brand's card to use it (click it again to use none); a new brand is made in My brands. Once one is picked,
// only it shows, with "Change" to see the others again.
function Brands({ P, onNew }: { P: Project; onNew: () => void }) {
  const [list, setList] = useState<Brand[] | null>(null);
  const [changing, setChanging] = useState(false);
  const load = async () => { try { setList(await api<Brand[]>("/api/brands")); } catch (_) { /* stays "loading" */ } };
  useEffect(() => { load(); }, []);
  const pick = (b: Brand) => quiet(async () => {
    const id = b.id === P.brand_id ? 0 : b.id;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, id ? { brand_id: id } : { brand_id: 0, brand: "" }));
    toast(t("saved")); load(); refreshSide(); setChanging(false);
  });
  const chosen = list && P.brand_id ? list.find((b) => b.id === P.brand_id) : undefined;
  const shown = chosen && !changing ? [chosen] : list || [];
  return (
    <div className="brand-grid" id="brandGrid">{list === null ? <SkelLines n={1} /> : <>
      {chosen && !changing ? null : <button className="brand-tile new" id="newBrandBtn" onClick={onNew}><span className="brand-logo"><span className="plus">+</span></span><span>{t("libp_new_brand")}</span></button>}
      {shown.map((b) => {
        const sel = b.id === P.brand_id;
        return (
          <button key={b.id} className={`brand-tile ${sel ? "sel" : ""}`} data-brand={b.id} aria-pressed={sel} title={b.description || b.name} onClick={pick(b)}>
            <span className="brand-logo">{b.has_logo ? <img src={`/api/brands/${b.id}/logo?v=${Math.round(b.created)}`} alt="" /> : <b>{(b.name[0] || "?").toUpperCase()}</b>}
              {sel ? <span className="cast-check"><i aria-hidden="true">✓</i></span> : null}</span>
            <span className="brand-name">{b.name}</span></button>
        );
      })}
      {chosen && !changing ? <button className="link brand-change" id="changeBrand" onClick={() => setChanging(true)}>{t("change")}</button> : null}</>}</div>
  );
}
