// Derja Ad Studio – UI (plain JavaScript, no build step)
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let CFG = {}, P = null, draft = null, dirty = false, timer = null;
let recorder = null, recLine = null, recStart = 0, recTick = null;

// Starting point for "Write my own script".
const DEFAULT_SCENE = "The same person wearing the product from the photos, sunny street in Tunis, natural light, medium shot, looking at the camera";
const OWN_TEMPLATE = {
  actor_prompt: "Photorealistic young Tunisian man, 25, athletic build, short dark hair, light beard, friendly confident expression, natural skin, shot on iPhone, natural daylight",
  lines: [{ text: "" }, { text: "" }, { text: "" }],
  scenes: [
    { type: "talking", line: 0, image_prompt: DEFAULT_SCENE, motion_prompt: "", overlay: "", duration: 3 },
    { type: "broll", line: 1, image_prompt: "Close-up of the product from the photos, premium lighting, clean background", motion_prompt: "slow cinematic orbit around the product", overlay: "", duration: 3 },
    { type: "talking", line: 2, image_prompt: DEFAULT_SCENE, motion_prompt: "", overlay: "Commandi tawa", duration: 3 },
  ],
};
const LINE_HINTS = ["الـhook: جملة توقّف الناس من أول 3 ثواني…", "شنوّة المنتوج وعلاش هو باهي…", "السوم والعرض… واعمل commande توّا!"];
const STEPS = [
  ["s-products", "Products"], ["s-script", "Script"], ["s-voice", "Voice"],
  ["s-actor", "Actor"], ["s-scenes", "Scenes"], ["s-final", "Video"],
];

// ------------------------------------------------------------------ helpers
function toast(msg, bad = false) {
  const t = document.createElement("div");
  t.className = "toast" + (bad ? " bad" : "");
  t.textContent = msg;
  $("#toasts").append(t);
  setTimeout(() => t.remove(), bad ? 6000 : 2800);
}
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) {}
    toast(msg, true);
    throw new Error(msg);
  }
  return r.json();
}
const post = (path) => api(path, { method: "POST" });
const del = (path) => api(path, { method: "DELETE" });
const putJSON = (path, body) => api(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const file = (rel) => (rel ? `/files/${P.id}/${rel}` : "");
const badge = (s) => s === "running" ? `<span class="badge running">Working</span>` :
  s === "done" ? `<span class="badge done">Done</span>` : s === "error" ? `<span class="badge error">Failed</span>` : "";
const quiet = (fn) => (...a) => fn(...a).catch(() => {}); // errors already shown as a toast

function confirmDelete(title, text) {
  return new Promise((resolve) => {
    const d = $("#confirmDlg");
    $("#confirmTitle").textContent = title;
    $("#confirmText").textContent = text;
    d.returnValue = "";
    d.onclose = () => resolve(d.returnValue === "ok");
    d.showModal();
  });
}

// ------------------------------------------------------------------ boot
async function boot() {
  CFG = await api("/api/config");
  $("#mode").textContent = CFG.mock ? "Test mode · no API costs" : "Real mode · uses your API credit";
  const k = CFG.keys;
  $("#keys").innerHTML = [["fal", "fal.ai"], ["elevenlabs", "ElevenLabs"], ["anthropic", "Claude (optional)"]]
    .map(([n, label]) => `<span class="key ${k[n] ? "on" : n === "anthropic" ? "" : "off"}" title="${k[n] ? "Key found" : "No key in .env"}">${label}</span>`).join("") +
    `<span class="key ${CFG.ffmpeg ? "on" : "off"}">FFmpeg</span>`;
  setupNewDialog();
  await loadList();
  const last = location.hash.slice(1);
  if (last) open(last).catch(() => { location.hash = ""; });
}

function setupNewDialog() {
  const dlg = $("#newDlg"), form = $("#newForm"), drop = $("#drop"), inp = $("#newPhotos");
  $("#newBtn").onclick = () => { form.reset(); $("#dropThumbs").innerHTML = ""; dlg.showModal(); form.name.focus(); };
  const showThumbs = () => {
    $("#dropThumbs").innerHTML = "";
    [...inp.files].forEach((f) => { const im = document.createElement("img"); im.src = URL.createObjectURL(f); $("#dropThumbs").append(im); });
  };
  inp.onchange = showThumbs;
  ["dragenter", "dragover"].forEach((e) => drop.addEventListener(e, () => drop.classList.add("over")));
  ["dragleave", "drop"].forEach((e) => drop.addEventListener(e, () => drop.classList.remove("over")));
  drop.addEventListener("drop", () => setTimeout(showThumbs, 0));
  form.onsubmit = async (e) => {
    if (e.submitter && e.submitter.value === "cancel") return;
    e.preventDefault();
    const btn = $("#createBtn"); btn.disabled = true;
    try {
      const p = await api("/api/projects", { method: "POST", body: new FormData(form) });
      dlg.close(); await loadList(); await open(p.id); toast("Ad created");
    } catch (_) {} finally { btn.disabled = false; }
  };
}

async function loadList() {
  const list = await api("/api/projects");
  $("#projects").innerHTML = list.map((p) => `
    <div class="proj ${P && P.id === p.id ? "active" : ""}" data-id="${p.id}" tabindex="0">
      <div class="t"><b>${esc(p.name)}</b><small>${esc(p.brand || "No brand")} · ${new Date(p.created * 1000).toLocaleDateString()}</small></div>
      <button class="btn ghost warn icon del" data-del="${p.id}" title="Delete this ad" aria-label="Delete ${esc(p.name)}">✕</button>
    </div>`).join("") || `<div class="empty-list">No ads yet. Click “New ad” to start.</div>`;
  $$(".proj").forEach((el) => {
    el.onclick = (e) => { if (!e.target.closest("[data-del]")) quiet(open)(el.dataset.id); };
    el.onkeydown = (e) => { if (e.key === "Enter") quiet(open)(el.dataset.id); };
  });
  $$("[data-del]").forEach((b) => (b.onclick = () => deleteAd(b.dataset.del, b.closest(".proj").querySelector("b").textContent)));
}

async function deleteAd(id, name) {
  const ok = await confirmDelete(`Delete “${name}”?`, "Its photos, recordings, images, clips and videos are deleted from your computer. This can't be undone.");
  if (!ok) return;
  try {
    await del(`/api/projects/${id}`);
    if (P && P.id === id) { P = null; draft = null; location.hash = ""; clearTimeout(timer); renderWelcome(); }
    await loadList(); toast("Ad deleted");
  } catch (_) {}
}

function renderWelcome() {
  const m = $("#main"); delete m.dataset.pid;
  m.innerHTML = `<div class="welcome"><h1>Make a video ad in Tunisian Derja</h1><p>Start a new ad, or open one from the list.</p></div>`;
}

async function open(id) {
  if (recorder) recorder.stop();
  P = await api(`/api/projects/${id}`);
  location.hash = id;
  draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  dirty = false;
  renderAll(); loadList(); poll();
}

async function refresh() {
  if (!P) return;
  const wasScriptRunning = P.script_st === "running";
  const pid = P.id;
  const fresh = await api(`/api/projects/${pid}`);
  if (!P || P.id !== pid) return;
  P = fresh;
  if ((wasScriptRunning && P.script_st !== "running") || !dirty) draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  renderAll(true); poll();
}
function poll() { clearTimeout(timer); if (P && P.busy) timer = setTimeout(quiet(refresh), 2500); }
const act = (fn) => quiet(async () => { await fn(); await refresh(); });

// ------------------------------------------------------------------ progress
function progress() {
  const sc = P.script;
  const done = [
    P.photos.length > 0,
    !!sc,
    !!sc && sc.lines.length > 0 && sc.lines.every((l) => l.converted),
    !!P.actor.image,
    !!sc && sc.scenes.length > 0 && sc.scenes.every((s) => s.clip),
    !!P.final.video,
  ];
  const busy = [
    false, P.script_st === "running",
    !!sc && sc.lines.some((l) => l.st === "running"),
    P.actor.st === "running",
    !!sc && sc.scenes.some((s) => s.st_image === "running" || s.st_clip === "running"),
    P.final.st === "running",
  ];
  return { done, busy, now: done.findIndex((d) => !d) };
}

// ------------------------------------------------------------------ render
function renderAll(fromPoll = false) {
  const m = $("#main");
  if (m.dataset.pid !== P.id) {
    m.dataset.pid = P.id;
    m.innerHTML = `<div class="ad-head"><input id="adName" aria-label="Ad name"><div class="cost" id="costHead"></div>
      <button class="btn ghost warn" id="delAd">Delete ad</button></div>
      <nav class="steps" id="steps" aria-label="Steps"></nav>
      ${STEPS.map(([id]) => `<section class="panel" id="${id}"></section>`).join("")}`;
    $("#adName").onchange = quiet(async (e) => { P = await putJSON(`/api/projects/${P.id}`, { name: e.target.value }); loadList(); toast("Name saved"); });
    $("#delAd").onclick = () => deleteAd(P.id, P.name);
    fromPoll = false;
  }
  if (document.activeElement !== $("#adName")) $("#adName").value = P.name;
  $("#costHead").innerHTML = `<b>${P.total_tnd.toFixed(2)} TND</b>${CFG.mock ? "test mode" : `$${P.total_usd.toFixed(2)} spent on this ad`}`;
  renderSteps();
  if (!fromPoll) renderProducts();
  if (!fromPoll || !dirty) renderScript();
  if (!recorder) renderVoice();
  renderActor(); renderScenes(); renderFinal();
}

function renderSteps() {
  const { done, busy, now } = progress();
  $("#steps").innerHTML = STEPS.map(([id, name], i) =>
    `<button class="step ${done[i] ? "done" : i === now ? "now" : ""} ${busy[i] ? "busy" : ""}" data-go="${id}">
      <span class="n">${done[i] ? "✓" : i + 1}</span>${name}</button>`).join("");
  $$("[data-go]").forEach((b) => (b.onclick = () => document.getElementById(b.dataset.go).scrollIntoView({ behavior: "smooth" })));
}

function head(n, title, text, extra = "") {
  return `<div class="panel-head"><div class="grow"><h2>${n}. ${title}</h2><p>${text}</p></div>${extra}</div>`;
}
const locked = (why) => `<div class="locked">${why}</div>`;

// 1 · products
function renderProducts() {
  const el = $("#s-products");
  el.innerHTML = head(1, "Products", "Clear photos on a plain background work best. The AI copies them into every scene.") + `
    <div class="photos">
      ${P.photos.map((ph, k) => `<div class="photo"><img src="${file(ph)}" alt="Product photo ${k + 1}">
        <button class="x" data-delphoto="${k}" title="Remove photo" aria-label="Remove photo ${k + 1}">✕</button></div>`).join("")}
      <label class="add-photo">Add photos<input type="file" id="morePhotos" accept="image/*" multiple></label>
    </div>
    <div class="two" style="margin-top:18px">
      <label>Brand<input id="brand" value="${esc(P.brand)}"></label>
      <div></div>
    </div>
    <label>Products, prices and offer<textarea id="info" rows="4" placeholder="baggy wa7dou b 49dt, compression b 39dt…">${esc(P.info)}</textarea></label>
    <button class="btn" id="saveInfo">Save details</button>`;
  $("#saveInfo").onclick = quiet(async () => {
    P = await putJSON(`/api/projects/${P.id}`, { brand: $("#brand").value, info: $("#info").value }); loadList(); toast("Details saved");
  });
  $("#morePhotos").onchange = quiet(async (e) => {
    const fd = new FormData(); [...e.target.files].forEach((f) => fd.append("photos", f));
    P = await api(`/api/projects/${P.id}/photos`, { method: "POST", body: fd }); renderProducts(); renderSteps(); toast("Photos added");
  });
  $$("[data-delphoto]").forEach((b) => (b.onclick = quiet(async () => {
    if (!(await confirmDelete("Remove this photo?", "Scenes you already made keep their images. New images won't use this photo."))) return;
    P = await del(`/api/projects/${P.id}/photos/${b.dataset.delphoto}`); renderProducts(); renderSteps(); toast("Photo removed");
  })));
}

// 2 · script
function renderScript() {
  const el = $("#s-script");
  const running = P.script_st === "running";
  const claudeTitle = CFG.keys.anthropic || CFG.mock ? "" : "Add ANTHROPIC_API_KEY to .env to use this";
  let html = head(2, "Derja script", "Write the lines the way you'll say them, or let Claude draft them. Check that every word sounds Tunisian.",
    `<div class="row"><button class="btn primary" id="ownScript" ${running ? "disabled" : ""}>Write my own</button>
     <button class="btn" id="genScript" ${running || claudeTitle ? "disabled" : ""} title="${claudeTitle}">${P.script ? "Let Claude rewrite it" : "Let Claude write it"}</button></div>`);
  html += `<div class="row">${badge(P.script_st)}</div>${P.script_err ? `<div class="err">${esc(P.script_err)}</div>` : ""}`;
  if (!draft) {
    el.innerHTML = html + (running ? `<p class="muted">Claude is writing the script…</p>` : "");
  } else {
    const lineOpts = (sel) => `<option value="">No voice</option>` + draft.lines.map((_, i) => `<option value="${i}" ${sel === i ? "selected" : ""}>Line ${i + 1}</option>`).join("");
    html += `
      <h3 style="font-size:15px;margin:6px 0 10px">Voice lines</h3>
      <div class="lines">${draft.lines.map((l, i) => `<div class="line-edit"><span class="n">${i + 1}</span>
        <textarea class="rtl" data-line="${i}" rows="2" placeholder="${esc(LINE_HINTS[i] || "اكتب الجملة هنا بالدارجة…")}">${esc(l.text)}</textarea>
        <button class="btn ghost warn icon" data-del-line="${i}" title="Delete line ${i + 1}" aria-label="Delete line ${i + 1}">✕</button></div>`).join("")}</div>
      <button class="btn sm" id="addLine">Add line</button>
      <details style="margin-top:18px" ${draft.scenes.some((s) => !s.image_prompt) ? "open" : ""}>
        <summary style="cursor:pointer;font-weight:500">Scenes and actor <span class="muted">(${draft.scenes.length} scenes, in play order)</span></summary>
        <label style="margin-top:12px">Actor, used in every scene<textarea data-k="actor_prompt" rows="2">${esc(draft.actor_prompt)}</textarea></label>
        <div class="scene-edit-list">${draft.scenes.map((s, j) => `<div class="scene-edit">
          <div class="top"><b>Scene ${j + 1}</b>
            <select data-scene="${j}" data-f="type" aria-label="Scene type"><option value="talking" ${s.type === "talking" ? "selected" : ""}>Talking to camera</option><option value="broll" ${s.type === "broll" ? "selected" : ""}>Product shot</option></select>
            <select data-scene="${j}" data-f="line" aria-label="Voice line">${lineOpts(s.line)}</select>
            <button class="btn ghost icon" data-up="${j}" title="Move earlier" aria-label="Move scene ${j + 1} earlier" ${j === 0 ? "disabled" : ""}>↑</button>
            <button class="btn ghost warn icon" data-del-scene="${j}" title="Delete scene" aria-label="Delete scene ${j + 1}">✕</button></div>
          <label>What we see (English)<textarea data-scene="${j}" data-f="image_prompt" rows="2">${esc(s.image_prompt)}</textarea></label>
          ${s.type === "broll" ? `<label>How it moves<textarea data-scene="${j}" data-f="motion_prompt" rows="1">${esc(s.motion_prompt)}</textarea></label>` : ""}
          <div class="two"><label>On-screen text<input data-scene="${j}" data-f="overlay" value="${esc(s.overlay)}" placeholder="131 DT → 99 DT"></label>
            ${s.type === "broll" && s.line === null ? `<label>Seconds<input data-scene="${j}" data-f="duration" type="number" step="0.5" min="1" max="10" value="${s.duration ?? 3}"></label>` : "<div></div>"}</div>
        </div>`).join("")}</div>
        <button class="btn sm" id="addScene">Add product shot</button>
      </details>
      <div class="save-bar"><button class="btn primary" id="saveScript">Save script</button>
        <span class="unsaved" id="dirty">${dirty ? "Unsaved changes" : ""}</span></div>`;
    el.innerHTML = html;
  }
  $("#genScript").onclick = quiet(async () => {
    if (P.script && !(await confirmDelete("Replace your script?", "Claude writes a new script and your current lines are replaced."))) return;
    await post(`/api/projects/${P.id}/script/generate`); dirty = false; await refresh();
  });
  $("#ownScript").onclick = async () => {
    if ((P.script || draft) && !(await confirmDelete("Start an empty script?", "Your current lines are replaced when you save."))) return;
    draft = JSON.parse(JSON.stringify(OWN_TEMPLATE)); dirty = true; renderScript();
    const first = $("[data-line='0']"); if (first) first.focus();
  };
  if (!draft) return;
  const mark = () => { dirty = true; $("#dirty").textContent = "Unsaved changes"; };
  $$("[data-k]", el).forEach((x) => (x.oninput = () => { draft[x.dataset.k] = x.value; mark(); }));
  $$("[data-line]", el).forEach((x) => (x.oninput = () => { draft.lines[+x.dataset.line].text = x.value; mark(); }));
  $$("[data-scene]", el).forEach((x) => (x.oninput = x.onchange = (e) => {
    const s = draft.scenes[+x.dataset.scene], f = x.dataset.f;
    s[f] = f === "line" ? (x.value === "" ? null : +x.value) : f === "duration" ? +x.value : x.value;
    mark();
    if (e.type === "change" && (f === "type" || f === "line")) renderScript(); // show/hide the matching fields
  }));
  $$("[data-del-line]", el).forEach((b) => (b.onclick = () => {
    const i = +b.dataset.delLine; draft.lines.splice(i, 1);
    draft.scenes = draft.scenes.filter((s) => !(s.type === "talking" && s.line === i));
    draft.scenes.forEach((s) => { if (s.line === i) s.line = null; else if (s.line > i) s.line--; });
    dirty = true; renderScript();
  }));
  $$("[data-del-scene]", el).forEach((b) => (b.onclick = () => { draft.scenes.splice(+b.dataset.delScene, 1); dirty = true; renderScript(); }));
  $$("[data-up]", el).forEach((b) => (b.onclick = () => {
    const j = +b.dataset.up; [draft.scenes[j - 1], draft.scenes[j]] = [draft.scenes[j], draft.scenes[j - 1]]; dirty = true; renderScript();
  }));
  $("#addLine").onclick = () => {
    draft.lines.push({ text: "" });
    draft.scenes.push({ type: "talking", line: draft.lines.length - 1, image_prompt: DEFAULT_SCENE, motion_prompt: "", overlay: "", duration: 3 });
    dirty = true; renderScript();
    const inp = $(`[data-line='${draft.lines.length - 1}']`); if (inp) inp.focus();
  };
  $("#addScene").onclick = () => {
    draft.scenes.push({ type: "broll", line: null, image_prompt: "Close-up of the product from the photos, premium lighting", motion_prompt: "slow cinematic push-in", overlay: "", duration: 3 });
    dirty = true; renderScript();
  };
  $("#saveScript").onclick = quiet(async () => {
    const clean = { actor_prompt: draft.actor_prompt, lines: draft.lines.map((l) => ({ text: l.text })),
      scenes: draft.scenes.map((s) => ({ type: s.type, line: s.line, image_prompt: s.image_prompt, motion_prompt: s.motion_prompt, overlay: s.overlay, duration: s.duration })) };
    P = await putJSON(`/api/projects/${P.id}/script`, clean);
    draft = JSON.parse(JSON.stringify(P.script)); dirty = false; renderAll(); toast("Script saved");
  });
}

// 3 · voice
async function renderVoice() {
  const el = $("#s-voice");
  const h = head(3, "Voice", "Read each line out loud like a real ad. The AI changes the voice and keeps your Tunisian accent.");
  if (!P.script) { el.innerHTML = h + locked("Save a script first. Its lines show up here, ready to record."); return; }
  el.innerHTML = h + `
    <label class="voice-picker">AI voice<select id="voiceSel"><option>Loading voices…</option></select></label>
    <div class="prompts">${P.script.lines.map((l, i) => `<div class="prompt ${recLine === i ? "is-rec" : ""}" data-prompt="${i}">
      <div class="say">${esc(l.text)}</div>
      <div class="meta"><span class="num">Line ${i + 1}</span>${badge(l.st)}
        <span class="upload-link">or upload a file<input type="file" accept="audio/*" data-up-audio="${i}" aria-label="Upload audio for line ${i + 1}"></span>
        ${l.recording && l.st !== "running" ? `<button class="btn ghost sm" data-conv="${i}">Convert again</button>` : ""}</div>
      <div class="rec-side" style="grid-row:2;grid-column:2"><button class="rec ${recLine === i ? "on" : ""}" data-rec="${i}" aria-label="${recLine === i ? "Stop recording" : `Record line ${i + 1}`}"></button>
        <span class="${recLine === i ? "timer" : ""}" data-timer="${i}">${recLine === i ? "0:00" : l.recording ? "Record again" : "Record"}</span></div>
      ${l.recording || l.converted ? `<div class="takes" style="grid-column:1/-1">
        ${l.recording ? `<div class="take">Your recording<audio controls preload="none" src="${file(l.recording)}"></audio></div>` : ""}
        ${l.converted ? `<div class="take">AI voice · ${l.duration.toFixed(1)} s<audio controls preload="none" src="${file(l.converted)}"></audio></div>` : ""}
      </div>` : ""}
      ${l.err ? `<div class="err" style="grid-column:1/-1">${esc(l.err)}</div>` : ""}</div>`).join("")}</div>`;
  $$("[data-rec]", el).forEach((b) => (b.onclick = () => toggleRecord(+b.dataset.rec)));
  $$("[data-conv]", el).forEach((b) => (b.onclick = act(() => post(`/api/projects/${P.id}/lines/${b.dataset.conv}/convert`))));
  $$("[data-up-audio]", el).forEach((inp) => (inp.onchange = () => sendAudio(+inp.dataset.upAudio, inp.files[0], inp.files[0].name)));
  try {
    const voices = window.VOICES || (window.VOICES = await api("/api/voices"));
    const sel = $("#voiceSel"); if (!sel) return;
    const cur = P.voice_id || CFG.default_voice;
    sel.innerHTML = voices.map((v) => `<option value="${v.voice_id}" ${v.voice_id === cur ? "selected" : ""}>${esc(v.name)}</option>`).join("");
    sel.onchange = quiet(async (e) => { P = await putJSON(`/api/projects/${P.id}`, { voice_id: e.target.value }); toast("Voice changed. Convert the lines again to hear it."); });
    // The saved voice may be gone (for example the fake test-mode voice after switching to real mode): pick the first real one.
    if (voices[0] && !voices.some((v) => v.voice_id === P.voice_id)) P = await putJSON(`/api/projects/${P.id}`, { voice_id: sel.value });
  } catch (_) {}
}

async function toggleRecord(i) {
  if (recorder) { recorder.stop(); return; }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch (e) { toast("The microphone isn't available. Allow it in the browser, or upload a file instead.", true); return; }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recLine = i; recStart = Date.now();
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    clearInterval(recTick);
    const type = recorder.mimeType || "audio/webm";
    recorder = null; recLine = null;
    await sendAudio(i, new Blob(chunks, { type }), type.includes("ogg") ? "rec.ogg" : type.includes("mp4") ? "rec.m4a" : "rec.webm");
  };
  recorder.start();
  $$("[data-prompt]").forEach((p) => p.classList.toggle("is-rec", +p.dataset.prompt === i));
  $$("[data-rec]").forEach((b) => {
    const on = +b.dataset.rec === i;
    b.classList.toggle("on", on); b.disabled = !on; b.setAttribute("aria-label", on ? "Stop recording" : "Record");
  });
  const t = $(`[data-timer='${i}']`); t.className = "timer";
  recTick = setInterval(() => { const s = Math.floor((Date.now() - recStart) / 1000); t.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }, 250);
}
async function sendAudio(i, blob, name) {
  const fd = new FormData(); fd.append("audio", blob, name);
  try { await api(`/api/projects/${P.id}/lines/${i}/recording`, { method: "POST", body: fd }); toast(`Line ${i + 1} saved. Converting the voice…`); } catch (_) {}
  quiet(refresh)();
}

// 4 · actor
function renderActor() {
  const el = $("#s-actor");
  const h = head(4, "Actor", "One person appears in every scene. Make a new one until you like the face, then move on.");
  if (!P.script) { el.innerHTML = h + locked("Save a script first."); return; }
  const a = P.actor;
  el.innerHTML = h + `<div class="actor">
    <div class="frame">${a.image ? `<img src="${file(a.image)}" alt="AI actor">` : "No actor yet"}</div>
    <div><button class="btn primary" id="mkActor" ${a.st === "running" ? "disabled" : ""}>${a.image ? "Make a new actor" : "Make the actor"}</button>
      <div style="margin-top:8px">${badge(a.st)}</div>
      ${a.image ? `<p class="muted" style="max-width:40ch">Changing the actor later means making the scene images again.</p>` : ""}
      ${a.err ? `<div class="err">${esc(a.err)}</div>` : ""}</div></div>`;
  $("#mkActor").onclick = act(() => post(`/api/projects/${P.id}/actor`));
}

// 5 · scenes
function renderScenes() {
  const el = $("#s-scenes");
  const h = head(5, "Scenes", "Make each scene's image first and check the product looks right. Then make the moving clip.");
  if (!P.script) { el.innerHTML = h + locked("Save a script first."); return; }
  const L = P.script.lines, S = P.script.scenes;
  const missingImg = S.filter((s) => !s.image && s.st_image !== "running").length;
  const missingClip = S.filter((s) => s.image && !s.clip && s.st_clip !== "running").length;
  el.innerHTML = head(5, "Scenes", "Make each scene's image first and check the product looks right. Then make the moving clip.",
    `<div class="row"><button class="btn" id="allImg" ${missingImg ? "" : "disabled"}>Make ${missingImg || "all"} missing image${missingImg === 1 ? "" : "s"}</button>
     <button class="btn primary" id="allClip" ${missingClip ? "" : "disabled"}>Make ${missingClip || "all"} missing clip${missingClip === 1 ? "" : "s"}</button></div>`) +
    (P.actor.image ? "" : `<div class="locked" style="margin-bottom:14px">Tip: make the actor first, so every scene shows the same person.</div>`) +
    `<div class="scenes">${S.map((s, j) => {
      const line = s.line !== null ? L[s.line] : null;
      const needVoice = s.type === "talking" && !(line && line.converted);
      return `<div class="scene">
        <div class="top"><b>Scene ${j + 1}</b><span class="kind ${s.type}">${s.type === "talking" ? "Talking" : "Product shot"}</span></div>
        <div class="said">${line ? esc(line.text) : `<span class="muted">No voice · ${s.duration} s</span>`}</div>
        ${s.overlay ? `<div class="muted">On screen: ${esc(s.overlay)}</div>` : ""}
        <div class="media"><div class="frame">${s.image ? `<img src="${file(s.image)}" alt="Scene ${j + 1} image">` : "Image"}</div>
          <div class="frame">${s.clip ? `<video src="${file(s.clip)}" controls muted playsinline preload="metadata"></video>` : "Clip"}</div></div>
        <div class="acts">
          <div><button class="btn sm" data-img="${j}" ${s.st_image === "running" ? "disabled" : ""}>${s.image ? "Make image again" : "Make image"}</button>${badge(s.st_image)}</div>
          <div><button class="btn sm" data-clip="${j}" ${!s.image || s.st_clip === "running" || needVoice ? "disabled" : ""}
            title="${!s.image ? "Make the image first" : needVoice ? "Record and convert this line first" : ""}">${s.clip ? "Make clip again" : "Make clip"}</button>${badge(s.st_clip)}</div>
        </div>
        ${s.err ? `<div class="err">${esc(s.err)}</div>` : ""}</div>`;
    }).join("")}</div>`;
  $$("[data-img]", el).forEach((b) => (b.onclick = act(() => post(`/api/projects/${P.id}/scenes/${b.dataset.img}/image`))));
  $$("[data-clip]", el).forEach((b) => (b.onclick = act(() => post(`/api/projects/${P.id}/scenes/${b.dataset.clip}/clip`))));
  $("#allImg").onclick = act(() => post(`/api/projects/${P.id}/images/all`));
  $("#allClip").onclick = act(() => post(`/api/projects/${P.id}/clips/all`));
}

// 6 · final video
function renderFinal() {
  const el = $("#s-final");
  const h = head(6, "Video", "Joins every scene with your voice and the on-screen text. Music is optional; use only music you have the rights to.");
  if (!P.script) { el.innerHTML = h + locked("Save a script first."); return; }
  const f = P.final;
  const ready = P.script.scenes.length && P.script.scenes.every((s) => s.clip);
  const byStep = {};
  P.costs.forEach((c) => { const k = c.step.replace(/\d+/g, "").replace(/\s+/g, " ").trim(); byStep[k] = (byStep[k] || 0) + c.usd; });
  const rate = CFG.usd_to_tnd || 3;
  el.innerHTML = h + `<div class="final">
    <div>${f.video ? `<video src="${file(f.video)}" controls playsinline preload="metadata"></video>` : `<div class="frame" style="width:220px">Your ad shows here</div>`}</div>
    <div style="flex:1;min-width:260px">
      <div class="row" style="margin-bottom:14px">
        ${P.music ? `<span class="muted">Music: ${esc(P.music.split("/").pop())}</span><button class="btn ghost warn sm" id="noMusic">Remove music</button>`
          : `<span class="upload-link">Add background music<input type="file" id="music" accept="audio/*"></span>`}
      </div>
      <div class="row"><button class="btn primary" id="build" ${f.st === "running" || !ready ? "disabled" : ""} title="${ready ? "" : "Make every scene's clip first"}">${f.video ? "Build again" : "Build video"}</button>
        ${f.video ? `<a class="btn" href="${file(f.video)}" download="${esc(P.name || "ad")}.mp4">Download MP4</a>` : ""}${badge(f.st)}</div>
      ${!ready ? `<p class="muted">Every scene needs a clip before the video can be built.</p>` : ""}
      ${f.err ? `<div class="err">${esc(f.err)}</div>` : ""}
      <h3 style="font-size:15px;margin:22px 0 6px">What this ad cost</h3>
      <table class="cost-table">${Object.entries(byStep).map(([k, v]) => `<tr><td>${esc(k[0].toUpperCase() + k.slice(1))}</td><td>${(v * rate).toFixed(2)} TND</td></tr>`).join("")}
        <tr class="total"><td>Total</td><td>${P.total_tnd.toFixed(2)} TND · $${P.total_usd.toFixed(2)}</td></tr></table>
      <p class="muted">${CFG.mock ? "Test mode is free." : "Estimated from the rates in .env. Compare with your fal.ai and ElevenLabs bills."}</p>
    </div></div>`;
  $("#build").onclick = act(() => post(`/api/projects/${P.id}/final`));
  if ($("#music")) $("#music").onchange = quiet(async (e) => {
    const fd = new FormData(); fd.append("audio", e.target.files[0]);
    P = await api(`/api/projects/${P.id}/music`, { method: "POST", body: fd }); renderFinal(); toast("Music added");
  });
  if ($("#noMusic")) $("#noMusic").onclick = quiet(async () => { P = await del(`/api/projects/${P.id}/music`); renderFinal(); toast("Music removed"); });
}

boot();
