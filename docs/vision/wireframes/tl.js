// Draws an editor timeline: scenes as columns (with a transition slot between them), one row per track.
// cfg: {scenes:[{label, secs, tint, actor, sel, ghost}], tracks:[{label, h, items:[...]}], diamondSel, head:{at, off},
//       labelW, plusEnd, video:'Video'}
// item: {from, to, cls, text}  spans scenes from..to (snap to cuts)
//       {at, off, w, cls, text} free in time inside scene `at`
//       {wave:[from,to]}       a voice waveform
function timeline(el, cfg) {
  const S = cfg.scenes, lw = cfg.labelW || 90;
  const cols = [lw + "px"];
  S.forEach((s, i) => { cols.push(s.secs + "fr"); if (i < S.length - 1) cols.push("24px"); });
  cols.push(cfg.plusEnd === false ? "0px" : "34px");
  const rows = [];
  const tracks = cfg.tracks;
  tracks.forEach((t) => rows.push((t.video ? 58 : t.h || 30) + "px"));
  el.classList.add("tl");
  el.style.gridTemplateColumns = cols.join(" ");
  el.style.gridTemplateRows = rows.join(" ");
  const col = (i) => 2 + 2 * i;
  const add = (html, r, c, extra) => {
    const d = document.createElement("div");
    d.innerHTML = html;
    const n = d.firstElementChild;
    n.style.gridRow = r; n.style.gridColumn = c;
    if (extra) Object.assign(n.style, extra);
    el.appendChild(n);
    return n;
  };
  tracks.forEach((t, ri) => {
    const r = ri + 1;
    add(`<div class="lab">${t.label}</div>`, r, 1);
    if (t.video) {
      S.forEach((s, i) => {
        const fig = s.actor ? `<div class="actor mini" style="width:26px;height:40px;background:transparent">
            <div class="h" style="width:16px;height:16px;top:0"></div><div class="bd" style="width:26px;height:24px;top:15px;border-radius:9px 9px 4px 4px"></div></div>`
          : s.product ? `<div class="mini" style="width:34px;height:40px;background:#fff;border-radius:6px"></div>` : "";
        const cls = s.ghost ? "clip vid ghost" : "clip vid" + (s.sel ? " sel" : "");
        add(`<div class="${cls}" style="background:${s.ghost ? "" : "var(--" + (s.tint || "blue") + ")"}"><span class="muted b" style="color:var(--ink)">${i + 1}</span>&nbsp;${s.label || ""}${fig}</div>`, r, col(i));
        if (i < S.length - 1 && !cfg.trans) {
          const sel = cfg.diamondSel === i;
          add(`<div class="diamond${sel ? " sel" : ""}"></div>`, r, col(i) + 1);
        }
      });
      if (cfg.plusEnd !== false) add(`<div class="plus">+</div>`, r, col(S.length - 1) + 1);
      return;
    }
    (t.items || []).forEach((it) => {
      if (it.plus !== undefined) { add(`<div class="cellplus">+</div>`, r, col(it.plus)); return; }
      if (it.wave) { add(`<div class="wave"></div>`, r, `${col(it.wave[0])} / ${col(it.wave[1]) + 1}`); return; }
      if (it.at !== undefined) {
        add(`<div class="clip ${it.cls || ""}">${it.text || ""}</div>`, r, col(it.at),
            { marginLeft: (it.off * 100) + "%", width: (it.w * 100) + "%", justifySelf: "start" });
        return;
      }
      add(`<div class="clip ${it.cls || ""}">${it.text || ""}</div>`, r, `${col(it.from)} / ${col(it.to) + 1}`, it.style);
    });
  });
  if (cfg.trans) {
    cfg.trans.forEach((t, i) => {
      if (i >= S.length - 1) return;
      const html = t ? `<div class="vtr${t.sel ? " sel" : ""}" title="${t.name || ""}"><span>${t.icon || "⇄"}</span></div>`
                     : `<div class="vtr empty"><span>+</span></div>`;
      add(html, `1 / ${tracks.length + 1}`, col(i) + 1, {alignSelf: "stretch", justifySelf: "center", zIndex: 3});
    });
  }
  if (cfg.head) {
    add(`<div class="head"></div>`, `1 / ${tracks.length + 1}`, col(cfg.head.at),
        { position: "relative", marginLeft: (cfg.head.off * 100) + "%", width: "2px", alignSelf: "stretch", justifySelf: "start", zIndex: 5, background: "var(--red)" });
  }
}
function layerBar(sel) {
  const L = ["Speech", "Actor", "Action", "Place", "Product", "Props", "Text", "Sound", "Music", "Transition"];
  return `<div class="lbar"><span class="muted" style="font-size:13px;margin-right:4px">Add to the selected scene:</span>` +
    L.map((l) => `<span class="lchip${l === sel ? " on" : ""}">+ ${l}</span>`).join("") + `</div>`;
}
function actorCard(name, tint, skin) {
  return `<div><div class="actor" style="height:110px;background:var(--${tint})">
    <div class="h" style="width:44px;height:44px;top:10px;background:${skin || "var(--skin)"}"></div>
    <div class="bd" style="width:84px;height:60px;top:58px"></div></div>
    <div style="text-align:center;font-size:14px;margin-top:6px">${name}</div></div>`;
}
function header(extra, left) {
  return `<div class="top"><div class="logo"><i></i><i></i><b style="margin-left:4px">choufly<span>Ad</span></b></div>
    <div class="muted" style="font-size:16px">Baggy · ad 1</div>${left === undefined ? '<div class="pill" style="background:#FBF3DC;border-color:#E9C46A;color:#8A6A10">2 things left before export: words for scene 2 · your brand for the end card</div>' : left}<div class="spacer"></div>${extra || ""}
    <div class="pill">152 credits</div><div class="pill t">Draft / Final</div><div class="btn">Export</div></div>`;
}
