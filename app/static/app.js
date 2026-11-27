// Derja Ad Studio – UI (plain JavaScript, no build step)
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let CFG = {}, P = null, draft = null, dirty = false, timer = null, recorder = null, recLine = null;

async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) {}
    alert(msg); throw new Error(msg);
  }
  return r.json();
}
const post = (path) => api(path, { method: "POST" });
const putJSON = (path, body) => api(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const file = (rel) => rel ? `/files/${P.id}/${rel}?t=${Date.now() % 100000}` : "";
const st = (s, err) => s === "running" ? `<span class="st running">⏳ working…</span>` : s === "done" ? `<span class="st done">✓ done</span>` : s === "error" ? `<span class="st error">✗ error</span>` : "";

// ------------------------------------------------------------------ boot
async function boot() {
  CFG = await api("/api/config");
  const k = CFG.keys;
  $("#status").innerHTML =
    (CFG.mock ? `<span class="pill mock">TEST MODE – no API costs</span>` : `<span class="pill on">REAL MODE</span>`) +
    ["anthropic", "elevenlabs", "fal"].map((n) => `<span class="pill ${k[n] ? "on" : "off"}">${n}</span>`).join("") +
    `<span class="pill ${CFG.ffmpeg ? "on" : "off"}">ffmpeg</span>`;
  $("#newBtn").onclick = () => $("#newForm").classList.toggle("hidden");
  $("#newForm").onsubmit = async (e) => {
    e.preventDefault();
    const p = await api("/api/projects", { method: "POST", body: new FormData(e.target) });
    e.target.reset(); e.target.classList.add("hidden");
    await loadList(); open(p.id);
  };
  await loadList();
  const last = location.hash.slice(1);
  if (last) open(last);
}

async function loadList() {
  const list = await api("/api/projects");
  $("#projects").innerHTML = list.map((p) =>
    `<div class="proj ${P && P.id === p.id ? "active" : ""}" data-id="${p.id}">${esc(p.name)}<small>${esc(p.brand)} · ${new Date(p.created * 1000).toLocaleDateString()}</small></div>`
  ).join("") || `<div class="small">No ads yet.</div>`;
  document.querySelectorAll(".proj").forEach((el) => (el.onclick = () => open(el.dataset.id)));
}

async function open(id) {
  location.hash = id;
  P = await api(`/api/projects/${id}`);
  draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  dirty = false;
  renderAll(); loadList(); poll();
}

async function refresh() {
  if (!P) return;
  const wasScriptRunning = P.script_st === "running";
  P = await api(`/api/projects/${P.id}`);
  if ((wasScriptRunning && P.script_st !== "running") || (!dirty && P.script)) draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  renderAll(true);
  poll();
}

function poll() {
  clearTimeout(timer);
  if (P && P.busy) timer = setTimeout(refresh, 2500);
}

// ------------------------------------------------------------------ render
function renderAll(fromPoll = false) {
  const m = $("#main");
  if (!m.dataset.pid || m.dataset.pid !== P.id) {
    m.dataset.pid = P.id;
    m.innerHTML = `<div id="s-info"></div><div id="s-script"></div><div id="s-voice"></div><div id="s-actor"></div><div id="s-scenes"></div><div id="s-final"></div>`;
    fromPoll = false;
  }
  renderInfo();
  if (!fromPoll || !dirty) renderScript();
  if (!recorder) renderVoice();
  renderActor(); renderScenes(); renderFinal();
}

function renderInfo() {
  $("#s-info").innerHTML = `<section class="card">
    <h2>1 · Products</h2>
    <p class="hint">Photos and the seller's text. Claude reads both to write the ad.</p>
    <div class="thumbs">${P.photos.map((ph) => `<img src="${file(ph)}">`).join("") || `<span class="small">No photos yet.</span>`}</div>
    <div class="row" style="margin-top:10px"><label style="margin:0">Add photos <input type="file" id="morePhotos" accept="image/*" multiple></label></div>
    <label style="margin-top:10px">Brand<input id="brand" value="${esc(P.brand)}"></label>
    <label>Products, prices, offer<textarea id="info" rows="5">${esc(P.info)}</textarea></label>
    <button id="saveInfo">Save</button>
  </section>`;
  $("#saveInfo").onclick = async () => { P = await putJSON(`/api/projects/${P.id}`, { brand: $("#brand").value, info: $("#info").value }); };
  $("#morePhotos").onchange = async (e) => {
    const fd = new FormData(); [...e.target.files].forEach((f) => fd.append("photos", f));
    P = await api(`/api/projects/${P.id}/photos`, { method: "POST", body: fd }); renderInfo();
  };
}

function renderScript() {
  const running = P.script_st === "running";
  let html = `<section class="card"><h2>2 · Derja script & shot list</h2>
    <p class="hint">Claude writes it; you fix any word that doesn't sound Tunisian, then save.</p>
    <div class="row"><button class="primary" id="genScript" ${running ? "disabled" : ""}>${P.script ? "Rewrite script" : "Write script"}</button>
    ${st(P.script_st)} ${P.script_err ? `<span class="err">${esc(P.script_err)}</span>` : ""}</div>`;
  if (draft) {
    const lineOpts = (sel) => `<option value="">— none —</option>` + draft.lines.map((_, i) => `<option value="${i}" ${sel === i ? "selected" : ""}>Line ${i + 1}</option>`).join("");
    html += `<label style="margin-top:14px">Actor (used for every scene)<textarea data-k="actor_prompt" rows="2">${esc(draft.actor_prompt)}</textarea></label>
      <h4>Voice lines</h4>
      ${draft.lines.map((l, i) => `<div class="row" style="margin-bottom:6px"><b>${i + 1}</b>
        <textarea class="rtl" data-line="${i}" rows="2" style="flex:1">${esc(l.text)}</textarea>
        <button data-del-line="${i}" title="Delete line">✕</button></div>`).join("")}
      <button id="addLine">+ line</button>
      <h4>Scenes (in play order)</h4>
      <table><tr><th>#</th><th>Type</th><th>Voice</th><th>Image prompt</th><th>Motion (b-roll)</th><th>On-screen text</th><th>Sec*</th><th></th></tr>
      ${draft.scenes.map((s, j) => `<tr>
        <td>${j + 1}</td>
        <td><select data-scene="${j}" data-f="type"><option ${s.type === "talking" ? "selected" : ""}>talking</option><option ${s.type === "broll" ? "selected" : ""}>broll</option></select></td>
        <td><select data-scene="${j}" data-f="line">${lineOpts(s.line)}</select></td>
        <td><textarea data-scene="${j}" data-f="image_prompt" rows="3">${esc(s.image_prompt)}</textarea></td>
        <td><textarea data-scene="${j}" data-f="motion_prompt" rows="3">${esc(s.motion_prompt)}</textarea></td>
        <td><input data-scene="${j}" data-f="overlay" value="${esc(s.overlay)}"></td>
        <td><input data-scene="${j}" data-f="duration" type="number" step="0.5" min="1" max="10" value="${s.duration ?? 3}" style="width:60px"></td>
        <td><button data-up="${j}" title="Move up">↑</button> <button data-del-scene="${j}" title="Delete">✕</button></td></tr>`).join("")}
      </table>
      <p class="small">*Seconds are only used for b-roll scenes without voice. Every voice line must be used by exactly one scene.</p>
      <div class="row"><button id="addScene">+ scene</button><button class="primary" id="saveScript">Save script</button>
      <span id="dirty" class="small">${dirty ? "Unsaved changes" : ""}</span></div>`;
  }
  $("#s-script").innerHTML = html + `</section>`;
  $("#genScript").onclick = async () => {
    if (P.script && !confirm("Rewrite the whole script? Your edits will be replaced.")) return;
    await post(`/api/projects/${P.id}/script/generate`); dirty = false; refresh();
  };
  if (!draft) return;
  const mark = () => { dirty = true; $("#dirty").textContent = "Unsaved changes"; };
  $("#s-script").querySelectorAll("[data-k]").forEach((el) => (el.oninput = () => { draft[el.dataset.k] = el.value; mark(); }));
  $("#s-script").querySelectorAll("[data-line]").forEach((el) => (el.oninput = () => { draft.lines[+el.dataset.line].text = el.value; mark(); }));
  $("#s-script").querySelectorAll("[data-scene]").forEach((el) => (el.oninput = el.onchange = () => {
    const s = draft.scenes[+el.dataset.scene], f = el.dataset.f;
    s[f] = f === "line" ? (el.value === "" ? null : +el.value) : f === "duration" ? +el.value : el.value; mark();
  }));
  $("#s-script").querySelectorAll("[data-del-line]").forEach((el) => (el.onclick = () => {
    const i = +el.dataset.delLine; draft.lines.splice(i, 1);
    draft.scenes.forEach((s) => { if (s.line === i) s.line = null; else if (s.line > i) s.line--; });
    dirty = true; renderScript();
  }));
  $("#s-script").querySelectorAll("[data-del-scene]").forEach((el) => (el.onclick = () => { draft.scenes.splice(+el.dataset.delScene, 1); dirty = true; renderScript(); }));
  $("#s-script").querySelectorAll("[data-up]").forEach((el) => (el.onclick = () => {
    const j = +el.dataset.up; if (j === 0) return;
    [draft.scenes[j - 1], draft.scenes[j]] = [draft.scenes[j], draft.scenes[j - 1]]; dirty = true; renderScript();
  }));
  $("#addLine").onclick = () => { draft.lines.push({ text: "" }); dirty = true; renderScript(); };
  $("#addScene").onclick = () => { draft.scenes.push({ type: "broll", line: null, image_prompt: "", motion_prompt: "", overlay: "", duration: 3 }); dirty = true; renderScript(); };
  $("#saveScript").onclick = async () => {
    const clean = { actor_prompt: draft.actor_prompt, lines: draft.lines.map((l) => ({ text: l.text })),
      scenes: draft.scenes.map((s) => ({ type: s.type, line: s.line, image_prompt: s.image_prompt, motion_prompt: s.motion_prompt, overlay: s.overlay, duration: s.duration })) };
    P = await putJSON(`/api/projects/${P.id}/script`, clean);
    draft = JSON.parse(JSON.stringify(P.script)); dirty = false; renderAll();
  };
}

async function renderVoice() {
  const el = $("#s-voice");
  if (!P.script) { el.innerHTML = ""; return; }
  el.innerHTML = `<section class="card"><h2>3 · Voice</h2>
    <p class="hint">Read each line out loud like a real ad (smile, energy). Your Tunisian accent is kept; only the voice changes.</p>
    <label>AI voice <select id="voiceSel"><option>loading…</option></select></label>
    ${P.script.lines.map((l, i) => `<div class="line">
      <div class="small">Line ${i + 1}</div><div class="say">${esc(l.text)}</div>
      <div class="row">
        <button class="${recLine === i ? "rec" : ""}" data-rec="${i}">${recLine === i ? "■ Stop" : "● Record"}</button>
        <label style="margin:0" class="small">or upload <input type="file" accept="audio/*" data-up-audio="${i}" style="width:180px"></label>
        ${l.recording ? `<span class="small">yours:</span><audio controls src="${file(l.recording)}"></audio>` : ""}
        ${l.converted ? `<span class="small">AI voice (${l.duration.toFixed(1)}s):</span><audio controls src="${file(l.converted)}"></audio>` : ""}
        ${l.recording ? `<button data-conv="${i}">Re-convert</button>` : ""}
        ${st(l.st)}</div>
      ${l.err ? `<div class="err">${esc(l.err)}</div>` : ""}</div>`).join("")}
  </section>`;
  el.querySelectorAll("[data-rec]").forEach((b) => (b.onclick = () => toggleRecord(+b.dataset.rec)));
  el.querySelectorAll("[data-conv]").forEach((b) => (b.onclick = async () => { await post(`/api/projects/${P.id}/lines/${b.dataset.conv}/convert`); refresh(); }));
  el.querySelectorAll("[data-up-audio]").forEach((inp) => (inp.onchange = () => sendAudio(+inp.dataset.upAudio, inp.files[0], inp.files[0].name)));
  try {
    const voices = window.VOICES || (window.VOICES = await api("/api/voices"));
    const cur = P.voice_id || CFG.default_voice;
    $("#voiceSel").innerHTML = voices.map((v) => `<option value="${v.voice_id}" ${v.voice_id === cur ? "selected" : ""}>${esc(v.name)}</option>`).join("");
    $("#voiceSel").onchange = async (e) => { P = await putJSON(`/api/projects/${P.id}`, { voice_id: e.target.value }); };
    if (!P.voice_id && voices[0]) P = await putJSON(`/api/projects/${P.id}`, { voice_id: $("#voiceSel").value });
  } catch (_) {}
}

async function toggleRecord(i) {
  if (recorder) { recorder.stop(); return; }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch (e) { alert("Microphone not available: " + e.message); return; }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recLine = i;
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    const type = recorder.mimeType || "audio/webm";
    recorder = null; recLine = null;
    await sendAudio(i, new Blob(chunks, { type }), type.includes("ogg") ? "rec.ogg" : type.includes("mp4") ? "rec.m4a" : "rec.webm");
  };
  recorder.start();
  renderVoiceButtonsOnly();
}
function renderVoiceButtonsOnly() {
  document.querySelectorAll("[data-rec]").forEach((b) => {
    const on = +b.dataset.rec === recLine;
    b.className = on ? "rec" : ""; b.textContent = on ? "■ Stop" : "● Record"; b.disabled = recLine !== null && !on;
  });
}
async function sendAudio(i, blob, name) {
  const fd = new FormData(); fd.append("audio", blob, name);
  await api(`/api/projects/${P.id}/lines/${i}/recording`, { method: "POST", body: fd });
  refresh();
}

function renderActor() {
  const el = $("#s-actor");
  if (!P.script) { el.innerHTML = ""; return; }
  const a = P.actor;
  el.innerHTML = `<section class="card"><h2>4 · Actor</h2>
    <p class="hint">One person used in every scene. Regenerate until you like the face, then make the scenes.</p>
    <div class="row">${a.image ? `<img src="${file(a.image)}" style="width:130px;aspect-ratio:9/16;object-fit:cover;border-radius:8px">` : ""}
    <button class="primary" id="mkActor" ${a.st === "running" ? "disabled" : ""}>${a.image ? "New actor" : "Make actor"}</button> ${st(a.st)}</div>
    ${a.err ? `<div class="err">${esc(a.err)}</div>` : ""}</section>`;
  $("#mkActor").onclick = async () => { await post(`/api/projects/${P.id}/actor`); refresh(); };
}

function renderScenes() {
  const el = $("#s-scenes");
  if (!P.script) { el.innerHTML = ""; return; }
  const L = P.script.lines;
  el.innerHTML = `<section class="card"><h2>5 · Scenes</h2>
    <p class="hint">First the image of each scene (actor + real product), then the moving clip. Redo any scene you don't like.</p>
    <div class="row" style="margin-bottom:12px"><button id="allImg">Make all missing images</button><button id="allClip">Make all missing clips</button></div>
    <div class="grid">${P.script.scenes.map((s, j) => `<div class="scene">
      <div><span class="tag ${s.type}">${s.type}</span><b>Scene ${j + 1}</b>${s.overlay ? ` <span class="small">“${esc(s.overlay)}”</span>` : ""}</div>
      ${s.line !== null && L[s.line] ? `<div class="small rtl">${esc(L[s.line].text)}</div>` : `<div class="small">no voice · ${s.duration}s</div>`}
      <div class="media">${s.image ? `<img src="${file(s.image)}">` : `<div class="ph">image</div>`}
        ${s.clip ? `<video src="${file(s.clip)}" controls muted playsinline></video>` : `<div class="ph">clip</div>`}</div>
      <div class="row"><button data-img="${j}" ${s.st_image === "running" ? "disabled" : ""}>${s.image ? "Redo image" : "Make image"}</button> ${st(s.st_image)}</div>
      <div class="row" style="margin-top:6px"><button data-clip="${j}" ${!s.image || s.st_clip === "running" ? "disabled" : ""}>${s.clip ? "Redo clip" : "Make clip"}</button> ${st(s.st_clip)}</div>
      ${s.err ? `<div class="err">${esc(s.err)}</div>` : ""}</div>`).join("")}</div></section>`;
  el.querySelectorAll("[data-img]").forEach((b) => (b.onclick = async () => { await post(`/api/projects/${P.id}/scenes/${b.dataset.img}/image`); refresh(); }));
  el.querySelectorAll("[data-clip]").forEach((b) => (b.onclick = async () => { await post(`/api/projects/${P.id}/scenes/${b.dataset.clip}/clip`); refresh(); }));
  $("#allImg").onclick = async () => { await post(`/api/projects/${P.id}/images/all`); refresh(); };
  $("#allClip").onclick = async () => { await post(`/api/projects/${P.id}/clips/all`); refresh(); };
}

function renderFinal() {
  const el = $("#s-final");
  if (!P.script) { el.innerHTML = ""; return; }
  const f = P.final;
  const byStep = {};
  P.costs.forEach((c) => { const k = c.step.replace(/\d+/g, "").trim(); byStep[k] = (byStep[k] || 0) + c.usd; });
  el.innerHTML = `<section class="card"><h2>6 · Final video</h2>
    <p class="hint">Joins all scenes with the voice and on-screen text. Add music (optional) – use music you have the rights to.</p>
    <div class="row">${P.music ? `<span class="small">Music: ${esc(P.music.split("/").pop())}</span><button id="noMusic">Remove</button>` : ""}
      <label style="margin:0" class="small">Music file <input type="file" id="music" accept="audio/*" style="width:200px"></label></div>
    <div class="row" style="margin-top:10px"><button class="primary" id="build" ${f.st === "running" ? "disabled" : ""}>Build video</button> ${st(f.st)}</div>
    ${f.err ? `<div class="err">${esc(f.err)}</div>` : ""}
    ${f.video ? `<div style="margin-top:12px"><video class="final" src="${file(f.video)}" controls playsinline></video><br>
      <a href="${file(f.video)}" download="ad.mp4"><button>Download MP4</button></a></div>` : ""}
    <h4>Cost of this ad</h4>
    <div class="costs">$${P.total_usd.toFixed(2)} ≈ ${P.total_tnd.toFixed(2)} TND ${CFG.mock ? "(test mode: 0)" : "(estimate from the rates in .env – compare with your real bills)"}<br>
      ${Object.entries(byStep).map(([k, v]) => `${esc(k)}: $${v.toFixed(2)}`).join(" · ")}</div></section>`;
  $("#build").onclick = async () => { await post(`/api/projects/${P.id}/final`); refresh(); };
  $("#music").onchange = async (e) => { const fd = new FormData(); fd.append("audio", e.target.files[0]); P = await api(`/api/projects/${P.id}/music`, { method: "POST", body: fd }); renderFinal(); };
  if ($("#noMusic")) $("#noMusic").onclick = async () => { P = await api(`/api/projects/${P.id}/music`, { method: "DELETE" }); renderFinal(); };
}

boot();
