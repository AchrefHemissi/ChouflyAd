// The Product card: the photos, what the ad is for (#77) and the brand (the quality is in Video settings).
import { useEffect, useState } from "react";
import { api, del, putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { confirmBox } from "../../confirm";
import { libCreateFromAd } from "../../pages/Library";
import { refreshSide, useSession } from "../../session";
import { type Project } from "../model";
import { render, setP } from "../store";
import { useView } from "../ui";
import { SkelLines } from "../../shared/Skeleton";

type Brand = { id: number; name: string; description: string; has_logo: boolean; created: number };

export function Product() {
  const { P, card, file } = useView();
  const [over, setOver] = useState(false);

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
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("prod_photos")}</h3></div>
        <div className="photos">
        {P.photos.map((ph, k) => <figure key={k} className="photo"><img src={file(ph)} alt={`${t("photo")} ${k + 1}`} />
          <button className="icon-btn x" data-delphoto={k} title={t("remove_photo")} aria-label={`${t("remove_photo")} ${k + 1}`} onClick={removePhoto(k)}>✕</button></figure>)}
        <label className={"add-photo" + (over ? " over" : "")} id="dropZone"
          onDragEnter={() => setOver(true)} onDragOver={() => setOver(true)} onDragLeave={() => setOver(false)} onDrop={() => setOver(false)}>
          <input type="file" id="photoIn" accept="image/*" multiple onChange={(e) => addPhotos(e.target.files)} />
          <span className="plus">+</span><span>{P.photos.length ? t("add_photos") : t("drop_photos")}</span></label>
        </div>
      </section>
      <About P={P} />
      <section className="cast-sec">
        <div className="cast-head"><h3>{t("brand")}</h3></div>
        <Brands P={P} onNew={() => libCreateFromAd("brands", P.id, card)} />
      </section>
    </>
  );
}

// What the ad is for, in the seller's words: what they sell and how it is used (a perfume, a dish, a repair…),
// so the ad isn't made as if every product were worn (#77). Saved when the field is left.
function About({ P }: { P: Project }) {
  const max = (useSession((x) => x.cfg) || {}).limits?.about_chars || 1000;     // the size caps (#72)
  const [text, setText] = useState(P.info || "");
  useEffect(() => { setText(P.info || ""); }, [P.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = quiet(async () => {
    const v = text.trim();
    if (v === (P.info || "").trim()) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { info: v })); toast(t("saved")); refreshSide();
  });
  return (
    <section className="cast-sec">
      <div className="cast-head"><h3 id="adAboutTitle">{t("about_title")}</h3></div>
      <textarea id="adAbout" aria-labelledby="adAboutTitle" aria-describedby="adAboutSub" rows={3} dir="auto" maxLength={max} placeholder={t("about_ph")} value={text}
        onChange={(e) => setText(e.currentTarget.value)} onBlur={save} />
      <p id="adAboutSub" className="muted small">{t("about_sub")}</p>
    </section>
  );
}

// The account's brands: name, description, logo. Picked once per ad, like an actor or a place: click a
// brand's card to use it (click it again to use none); a new brand is made in My brands. Once one is picked,
// only it shows; a click on it unpicks it, and the others show again.
function Brands({ P, onNew }: { P: Project; onNew: () => void }) {
  const [list, setList] = useState<Brand[] | null>(null);
  const load = async () => { try { setList(await api<Brand[]>("/api/brands")); } catch (_) { /* stays "loading" */ } };
  useEffect(() => { load(); }, []);
  const pick = (b: Brand) => quiet(async () => {
    const id = b.id === P.brand_id ? 0 : b.id;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, id ? { brand_id: id } : { brand_id: 0, brand: "" }));
    toast(t("saved")); load(); refreshSide();
  });
  const chosen = list && P.brand_id ? list.find((b) => b.id === P.brand_id) : undefined;
  const shown = chosen ? [chosen] : list || [];
  return (
    <div className="brand-grid" id="brandGrid">{list === null ? <SkelLines n={1} /> : <>
      {chosen ? null : <button className="brand-tile new" id="newBrandBtn" onClick={onNew}><span className="brand-logo"><span className="plus">+</span></span><span>{t("libp_new_brand")}</span></button>}
      {shown.map((b) => {
        const sel = b.id === P.brand_id;
        return (
          <button key={b.id} className={`brand-tile ${sel ? "sel" : ""}`} data-brand={b.id} aria-pressed={sel} title={b.description || b.name} onClick={pick(b)}>
            <span className="brand-logo">{b.has_logo ? <img src={`/api/brands/${b.id}/logo?v=${Math.round(b.created)}`} alt="" /> : <b>{(b.name[0] || "?").toUpperCase()}</b>}
              {sel ? <span className="cast-check"><i aria-hidden="true">✓</i></span> : null}</span>
            <span className="brand-name">{b.name}</span></button>
        );
      })}
</>}</div>
  );
}
