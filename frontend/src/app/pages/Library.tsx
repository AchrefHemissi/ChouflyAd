// My actors, my places, my brands (web/js/app.js: renderLibrary, libList, libMake, brandForm).
// Made once, reused in every ad. The three libraries work like My ads: a page with every item as a card and
// a "New…" button that opens a creation page (the same card as an ad step). Inside an ad they are only picked.
// Coming from an ad ("Create a new actor"), the new item goes straight into that ad and we go back to it.
import { useCallback, useEffect, useState } from "react";
import { ErrLine } from "../../components/ErrLine";
import { api, del, fileOf, post, putJSON, quiet } from "../../lib/api";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";
import { confirmBox } from "../confirm";
import { adPath, go } from "../nav";
import { useSession } from "../session";
import { loadActors, setActors } from "../shared/actors";
import { CastCard, castDate, castImg, castName, chips, type CastItem } from "../shared/cast";
import { ConsentRow, DropBox, FieldErr, useNeed } from "../shared/forms";
import { LOCALE, PRICE, cr } from "../shared/format";
import { GraceButton, grace } from "../shared/grace";
import { closeViewer, openViewer, type ViewerItem } from "../shared/Viewer";
import { useMainClass } from "../slots";
import { SkelLines, SkelTiles } from "../shared/Skeleton";

export type LibKind = "actors" | "places" | "brands";
const LIB_ONE: Record<LibKind, string> = { actors: "actor", places: "place", brands: "brand" };
const LIB_TINT: Record<LibKind, string> = { actors: "mint", places: "sky", brands: "sand" };
const STEP_TINT = ["sand", "lavender", "peach", "mint", "sky", "lavender", "rose"];

type Back = { kind: LibKind; pid: string; step: number };
const libBack = (): Back | null => { try { return JSON.parse(sessionStorage.getItem("libReturn") || "null"); } catch (_) { return null; } };
const session = {
  get: (k: string) => { try { return sessionStorage.getItem(k); } catch (_) { return null; } },
  set: (k: string, v: string) => { try { sessionStorage.setItem(k, v); } catch (_) { /* blocked */ } },
  del: (k: string) => { try { sessionStorage.removeItem(k); } catch (_) { /* blocked */ } },
};

/** From an ad: open the library's creation page, and come back to the ad when it's made. */
export function libCreateFromAd(kind: LibKind, pid: string, step: number) {
  session.set("libReturn", JSON.stringify({ kind, pid, step: step + 1 }));
  go(`${kind}/new`);
}

// The new item is done: into the ad it was made for (if any), then back there; else back to the list.
async function libFinish(kind: LibKind, id: number | string | null | undefined) {
  session.del("libNew_" + kind);
  const back = libBack();
  if (back && back.kind === kind) {
    session.del("libReturn");
    if (id) {
      const json = { method: "POST", headers: { "Content-Type": "application/json" } };
      if (kind === "actors") await api(`/api/projects/${back.pid}/actor/use`, { ...json, body: JSON.stringify({ actor_id: id }) });
      if (kind === "places") await api(`/api/projects/${back.pid}/place/use`, { ...json, body: JSON.stringify({ place_id: id }) });
      if (kind === "brands") await putJSON(`/api/projects/${back.pid}`, { brand_id: id });
      toast(t("libp_used_in_ad"));
    }
    go(adPath(back.pid, back.step - 1));
    return;
  }
  go(kind);
}

export function Library({ kind, sub }: { kind: LibKind; sub?: string }) {
  useLang();
  return sub ? <LibPage key={`${kind}/${sub}`} kind={kind} sub={sub} /> : <LibList key={kind} kind={kind} />;
}

// ---- the list: like the ads' home page
type LibItem = CastItem & { has_logo?: boolean };

function LibList({ kind }: { kind: LibKind }) {
  useMainClass("home");
  const me = useSession((s) => s.me);
  const [list, setList] = useState<LibItem[] | null>(null);
  const [, redraw] = useState(0);

  const load = useCallback(async () => {
    setList(kind === "actors" ? await loadActors(true) : await api<LibItem[]>(`/api/${kind}`));
  }, [kind]);
  useEffect(() => { quiet(load)(); }, [load]);

  const remove = quiet(async (x: LibItem) => {
    const q = { actors: ["lib_delete_q", "lib_delete_text"], places: ["libp_del_place_q", "libp_del_text"], brands: ["br_delete_q", "br_delete_text"] }[kind];
    if (!(await confirmBox(t(q[0]), t(q[1]), t("delete")))) return;
    await del(`/api/${kind}/${x.id}`); setActors(null); await load();
  });

  let grid = null, filterChips = null;
  if (list && kind !== "brands") {          // actors and places: named cards with filters; click one to open it
    const ch = chips(kind, list, () => redraw((n) => n + 1));
    filterChips = ch.el;
    const shown = list.filter(ch.keep);
    const items: ViewerItem[] = shown.map((x) => {
      const mine = kind !== "actors" || x.mine;
      return {
        src: castImg(x, kind), title: castName(x, kind),
        lines: [kind === "actors" ? x.prompt : x.description, castDate(x)],
        edit: mine ? { name: x.name, save: async (name: string) => {
          const out = await api(`/api/${kind}/${x.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
          if (kind === "actors") setActors(out);
          await load();
        } } : null,
        actions: [
          ...(kind === "actors" && x.mine && me?.is_admin ? [{ label: t(x.shared ? "lib_unshare" : "lib_share"), run: async () => {
            setActors(await api(`/api/actors/${x.id}/share`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ shared: !x.shared }) }));
            await load();
          } }] : []),
          ...(mine ? [{ label: t("delete"), run: async () => {
            const q = kind === "actors" ? ["lib_delete_q", "lib_delete_text"] : ["libp_del_place_q", "libp_del_text"];
            closeViewer();
            if (!(await confirmBox(t(q[0]), t(q[1]), t("delete")))) return;
            await del(`/api/${kind}/${x.id}`); setActors(null); await load();
          } }] : []),
        ],
      };
    });
    grid = (
      <div className="cast-grid big" id="libGrid">
        {shown.length ? shown.map((x, k) => <CastCard key={x.id} x={x} kind={kind} bare data-view={k} onClick={() => openViewer(items, k)} />)
          : <div className="empty">{t("libp_none_" + kind)}</div>}
      </div>
    );
  } else if (list) {                        // brands: one card per brand, click to edit
    const openBrand = (x: LibItem) => go(`brands/${x.id}`);
    grid = (
      <div className="ad-grid" id="libGrid">
        {list.length ? list.map((x, k) => (
          <article key={x.id} className={`ad-card tint-${STEP_TINT[k % 6]} lib-card-row`} data-open-brand={x.id} tabIndex={0}
            onClick={(e) => { if (!(e.target as HTMLElement).closest("[data-del-item]")) openBrand(x); }}
            onKeyDown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) openBrand(x); }}>
            <div className="ad-thumb">{x.has_logo ? <img className="contain" src={`/api/brands/${x.id}/logo?v=${Math.round(x.created || 0)}`} alt="" />
              : <span>{((x.name || "")[0] || "?").toUpperCase()}</span>}</div>
            <div className="ad-info"><h3>{x.name}</h3>
              {x.description ? <p className="muted clamp2">{x.description}</p> : null}
              <p className="muted">{x.created ? new Date(x.created * 1000).toLocaleDateString(LOCALE()) : ""}</p></div>
            <button className="icon-btn del" data-del-item={x.id} title={t("delete")} aria-label={t("delete")} onClick={(e) => { e.stopPropagation(); remove(x); }}>✕</button>
          </article>
        )) : <div className="empty">{t("libp_none_" + kind)}</div>}
      </div>
    );
  }

  return (
    <>
      <section className="hero">
        <h1>{t("my_" + kind)}</h1><p>{t("libp_" + kind + "_sub")}</p>
        <div className="hero-actions"><button className="pill dark" id="libNew" onClick={() => { session.del("libReturn"); go(`${kind}/new`); }}>{t("libp_new_" + LIB_ONE[kind])}</button></div>
      </section>
      <section className="ads"><h2>{t("libp_yours_" + kind)}</h2>{filterChips}{grid ?? <SkelTiles id="libGrid" />}</section>
    </>
  );
}

// ---- the creation page (a card like an ad step): a new actor or place, a new brand, or editing a brand
function LibPage({ kind, sub }: { kind: LibKind; sub: string }) {
  useMainClass("ad lib-page");
  const editing = kind === "brands" && sub !== "new";
  const back = libBack();
  const fromAd = !!back && back.kind === kind;
  const cancel = () => {
    session.del("libNew_" + kind); if (fromAd) session.del("libReturn");
    go(fromAd ? adPath(back!.pid, back!.step - 1) : kind);
  };
  const cancelBtn = <button className="pill ghost" id="libCancel" onClick={cancel}>{t(fromAd ? "libp_back_ad" : "back")}</button>;
  return (
    <section className={`card tint-${LIB_TINT[kind]}`}>
      <div className="card-head">
        <h1>{t(editing ? "libp_edit_brand" : "libp_new_" + LIB_ONE[kind])}</h1><p>{t("libp_new_" + LIB_ONE[kind] + "_sub")}</p></div>
      {kind === "brands" ? <BrandForm id={editing ? +sub : null} cancelBtn={cancelBtn} /> : <LibMake kind={kind} cancelBtn={cancelBtn} />}
    </section>
  );
}

const Loading = () => <SkelLines n={4} />;
const badge = (s?: string) => s === "running" ? <span className="badge running">{t("working")}</span> :
  s === "error" ? <span className="badge error">{t("failed")}</span> : null;

// ---- making an actor or a place (in the account's hidden workspace)
type WsItem = { st?: string; image?: string; options?: string[]; err?: unknown; made?: number; from_actor?: number; from_place?: number };
type Workspace = { pid: string; actor?: WsItem; place?: WsItem };
let libMode: "describe" | "photo" = "describe";

function LibMake({ kind, cancelBtn }: { kind: "actors" | "places"; cancelBtn: React.ReactNode }) {
  const cfg = useSession((s) => s.cfg) || {};
  const [ws, setWs] = useState<Workspace | null>(null);
  const [mode, setMode] = useState(libMode);
  const [desc, setDesc] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState<string | null>(null);
  const need = useNeed();
  const [gen, setGen] = useState(0);
  const actorsPage = kind === "actors";
  // The old page drew the form again from scratch after a send, a pick, a change of way and each look while
  // it works: what was typed, the photo, the consent and the field messages start empty again.
  const redraw = () => { setDesc(""); setPhoto(null); setConsent(false); need.reset(); setGen((g) => g + 1); };

  const load = useCallback(async () => { setWs(await api<Workspace>("/api/library")); }, []);
  useEffect(() => { quiet(load)(); }, [load]);

  const item: WsItem = (ws && (actorsPage ? ws.actor : ws.place)) || {};
  const running = item.st === "running";
  // while it is being made, look again every 2.5 seconds
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(quiet(async () => { await load(); redraw(); }), 2500);
    return () => clearTimeout(timer);
  }, [ws, running, load]);

  if (!ws) return <><div className="card-body" id="libBody"><Loading /></div><div className="card-foot" id="libFoot">{cancelBtn}<span /></div></>;

  const started = session.get("libNew_" + kind) === "1";
  const mine = started || running;               // what the workspace holds belongs to this creation
  const n = (cfg.credits && cfg.credits[actorsPage ? "actor_options" : "place_options"]) || 1;
  const done = mine && !running && !!item.image && item.st === "done";
  const opts = done ? ((item.options || []).length ? item.options! : [item.image!]) : [];

  // check, then wait the time to cancel, then send; afterwards the page shows the new state
  const start = (key: string, check: () => boolean, send: () => Promise<unknown>) => quiet(async () => {
    if (sending === key) return;
    if (!check()) return;
    const ok = (await grace(key, async () => {
      setSending(key);
      try { await send(); return true; } catch (err) { setSending(null); throw err; }
    })) === true;
    if (ok) { session.set("libNew_" + kind, "1"); setSending(null); await load(); redraw(); }
  });
  const makeBtn = start("#libMakeBtn", () => {
    if (!desc.trim()) { need.set("libDesc", t(kind === "actors" ? "need_actor_text" : "need_place_text")); return false; }
    return true;
  }, () => api(`/api/library/${LIB_ONE[kind]}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ description: desc.trim() }) }));
  const sendPhoto = (improve: boolean) => start(improve ? "#rpImprove" : "#rpAsIs", () => {
    if (!photo) { need.set("rpPhotoBox", t("rp_pick")); return false; }
    if (!consent) { toast(t("err_person_consent_required"), true); document.getElementById("rpConsent")?.focus(); return false; }
    return true;
  }, async () => {
    const fd = new FormData(); fd.append("photo", photo!); fd.append("consent", "true"); fd.append("improve", improve ? "true" : "false");
    await api("/api/library/actor/photo", { method: "POST", body: fd }); setActors(null);
  });
  const keep = quiet(async (k: number) => { await post(`/api/library/${LIB_ONE[kind]}/pick/${k}`); setActors(null); await load(); redraw(); });
  const zoom = (at: number) => openViewer(opts.map((o, k) => ({
    src: fileOf(ws.pid, o), title: opts.length > 1 ? t("option_n", { n: k + 1 }) : t("libp_result"),
    lines: [o === item.image && opts.length > 1 ? "✓ " + t("libp_kept_tag") : ""],
    actions: opts.length > 1 && o !== item.image ? [{ label: t("libp_keep_this"), dark: true, run: () => keep(k) }] : [],
  })), at);
  const finish = quiet(async () => {
    const st = (await api<Record<string, WsItem>>("/api/library"))[LIB_ONE[kind]];
    setActors(null); await libFinish(kind, st.made || st.from_actor || st.from_place);
  });
  const pickMode = (m: "describe" | "photo") => { libMode = m; setMode(m); redraw(); };
  const busy = (key: string) => running || sending === key;
  const price = (cfg.credits && cfg.credits.scene_image) || PRICE().image;

  return (
    <>
      <div className="card-body" id="libBody">
        {actorsPage ? <div className="choices">
          <button className={`choice ${mode === "describe" ? "on" : ""}`} data-mode="describe" disabled={running} onClick={() => pickMode("describe")}><b>{t("libp_way_describe")}</b><span>{t("libp_way_describe_sub", { k: n })}</span></button>
          <button className={`choice ${mode === "photo" ? "on" : ""}`} data-mode="photo" disabled={running} onClick={() => pickMode("photo")}><b>{t("rp_title")}</b><span>{t("rp_tips")}</span></button></div> : null}
        {!actorsPage || mode === "describe" ? <div className="lib-form" key={gen}>
          <label className="field-label" htmlFor="libDesc">{t(actorsPage ? "libp_describe_actor" : "libp_describe_place")}</label>
          <textarea id="libDesc" rows={3} dir="auto" placeholder={t(actorsPage ? "new_actor_ph" : "pl_ph")} className={need.msg("libDesc") ? "bad" : undefined}
            value={desc} onChange={(e) => { setDesc(e.target.value); need.clear("libDesc"); }} />
          <FieldErr msg={need.msg("libDesc")} />
          <div className="row"><GraceButton graceKey="#libMakeBtn" className="pill dark" id="libMakeBtn" disabled={busy("#libMakeBtn")} onClick={makeBtn}>
            {t(done ? (actorsPage ? "libp_again_faces" : "pl_again") : (actorsPage ? "new_actor_go_n" : "pl_go"), { k: n, n: cr(PRICE().image * n) })}
          </GraceButton>{mine && item.st !== "done" ? badge(item.st) : null}</div></div>
        : <div className="lib-form" key={gen}>
          <p className="muted small">{t("rp_tips")}</p>
          <DropBox id="rpPhoto" label={t("rp_drop")} file={photo} bad={!!need.msg("rpPhotoBox")} onFile={(f) => { setPhoto(f); need.clear("rpPhotoBox"); }} />
          <FieldErr msg={need.msg("rpPhotoBox")} />
          <ConsentRow id="rpConsent" title={t("rp_consent_title")} text={t("rp_consent")} checked={consent} onChange={setConsent} />
          <div className="row"><GraceButton graceKey="#rpImprove" className="pill dark sm" id="rpImprove" disabled={busy("#rpImprove")} onClick={sendPhoto(true)}>
              {t("rp_improve", { n: cr(price) })}</GraceButton>
            <GraceButton graceKey="#rpAsIs" className="pill ghost sm" id="rpAsIs" disabled={busy("#rpAsIs")} onClick={sendPhoto(false)}>
              {t("rp_as_is")}</GraceButton></div>
          {mine && item.st !== "done" ? badge(item.st) : null}</div>}
        {running ? <p className="muted">{t("working")}… {t(actorsPage ? "libp_making_faces" : "libp_making_places")}</p> : null}
        {mine ? <ErrLine err={item.err} /> : null}
        {opts.length ? <>
          <h3 className="choose-title">{t(opts.length > 1 ? "libp_choose_one" : "libp_result")}</h3>
          <div className="choose-grid">{opts.map((o, k) => {
            const kept = o === item.image;
            return (
              <figure key={o} className={`choose ${kept ? "kept" : ""}`}>
                <button className="choose-pic" data-zoom={k} aria-label={`${t("libp_open")} ${k + 1}`} onClick={() => zoom(k)}><img src={fileOf(ws.pid, o)} alt="" /></button>
                <figcaption><span>{opts.length > 1 ? t("option_n", { n: k + 1 }) : ""}</span>
                  {opts.length > 1 ? (kept ? <span className="kept-tag">✓ {t("libp_kept_tag")}</span>
                    : <button className="pill ghost sm" data-keep={k} onClick={() => keep(k)}>{t("libp_keep_this")}</button>) : null}</figcaption>
              </figure>
            );
          })}</div>
        </> : null}
      </div>
      <div className="card-foot" id="libFoot">{cancelBtn}<span />{done ? <button className="pill dark" id="libDone" onClick={finish}>{t("libp_done")}</button> : null}</div>
    </>
  );
}

// ---- a brand: new, or editing one
type Brand = { id: number; name: string; description: string; has_logo: boolean; created: number };

function BrandForm({ id, cancelBtn }: { id: number | null; cancelBtn: React.ReactNode }) {
  const [b, setB] = useState<Brand | null | undefined>(id ? undefined : null);   // undefined: loading
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [logo, setLogo] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);
  const [logoV] = useState(() => Date.now() % 1e6);
  const need = useNeed();

  useEffect(() => {
    if (!id) return;
    quiet(async () => {
      const found = (await api<Brand[]>("/api/brands")).find((x) => x.id === id);
      if (!found) { go("brands"); return; }
      setB(found); setName(found.name); setDesc(found.description);
    })();
  }, [id]);

  if (b === undefined) return <><div className="card-body" id="libBody"><Loading /></div><div className="card-foot" id="libFoot">{cancelBtn}<span /></div></>;

  const save = quiet(async () => {
    if (saving) return;
    if (!name.trim()) { need.set("nbName", t("err_brand_name_needed")); return; }
    setSaving(true);
    try {
      const fd = new FormData(); fd.append("name", name.trim()); fd.append("description", desc.trim());
      if (logo) fd.append("logo", logo);
      const saved = await api<Brand>(b ? `/api/brands/${b.id}` : "/api/brands", { method: b ? "PUT" : "POST", body: fd });
      toast(t(b ? "saved" : "br_saved"));
      await libFinish("brands", b ? null : saved.id);
    } finally { setSaving(false); }
  });
  const remove = quiet(async () => {
    if (!(await confirmBox(t("br_delete_q"), t("br_delete_text"), t("br_delete")))) return;
    await del(`/api/brands/${b!.id}`); go("brands");
  });

  return (
    <>
      <div className="card-body" id="libBody">
        <div className="fields brand-new">
          <label>{t("br_name")}<input id="nbName" maxLength={120} placeholder="Hares" value={name} className={need.msg("nbName") ? "bad" : undefined}
            onChange={(e) => { setName(e.target.value); need.clear("nbName"); }} /><FieldErr msg={need.msg("nbName")} /></label>
          <label>{t("br_desc")}<textarea id="nbDesc" rows={3} dir="auto" maxLength={1000} placeholder={t("br_desc_ph")} value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
        </div>
        <label className="field-label">{t("br_logo")}</label>
        <DropBox id="nbLogo" label={t(b && b.has_logo ? "libp_new_logo" : "br_logo_drop")} file={logo} onFile={setLogo}
          current={b && b.has_logo ? <img className="contain" src={`/api/brands/${b.id}/logo?v=${logoV}`} alt="" /> : null} />
        <small className="muted">{t("br_logo_tip")}</small>
      </div>
      <div className="card-foot" id="libFoot">{cancelBtn}<span /><span className="row">{b ? <button className="link" id="brDel" onClick={remove}>{t("br_delete")}</button> : null}
        {" "}<button className="pill dark" id="nbSave" disabled={saving} onClick={save}>{t(b ? "libp_save" : "br_save")}</button></span></div>
    </>
  );
}
