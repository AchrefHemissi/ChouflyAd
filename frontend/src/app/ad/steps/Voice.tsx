// 3 · Voice (web/js/app.js: renderVoice, drawVoices, toggleRecord, sendAudio). The person picks the AI voice,
// records each scene's words (or everything in one take), listens, then turns the recording into that voice.
import { useEffect, useState } from "react";
import { ErrLine } from "../../../components/ErrLine";
import { api, fileOf, post, putJSON, quiet } from "../../../lib/api";
import { t } from "../../../lib/i18n";
import { toast } from "../../../lib/toast";
import { confirmBox } from "../../confirm";
import { useSession } from "../../session";
import { cr } from "../../shared/format";
import { ensureVoiceConsent, openSheet } from "../dialogs";
import { voicePrice, type Line, type Project } from "../model";
import { REC, paid, refresh, setP, studioCur, useAd } from "../store";
import { ActBtn, AdBar, Badge, ICON_MIC, ICON_REDO, ICON_UPLOAD, hasBadge, useView } from "../ui";
import { AudioPlayer } from "../../shared/AudioPlayer";
import { SkelLines } from "../../shared/Skeleton";

type VoiceT = { voice_id: string; name: string; about?: string; preview?: string };
type Key = number | "take";
let VOICES: VoiceT[] | null = null;            // window.VOICES in the old app
const loadVoices = async () => VOICES || (VOICES = await api<VoiceT[]>("/api/voices", {}, true));

export function Voice() {
  const { P, studio } = useView();
  const [, setVoicesTick] = useState(0);
  const [tips, setTips] = useState(false);
  const L = P.script!.lines;
  useEffect(() => { if (studio && !VOICES) loadVoices().then(() => setVoicesTick((n) => n + 1)).catch(() => {}); }, [studio]);

  if (studio) {
    // this scene only; the voice, one take and the tips are for the whole ad
    const curLine = P.script!.scenes[studioCur(P.script!.scenes.length)].line;
    const vname = (VOICES || []).find((v) => v.voice_id === P.voice_id);
    return (
      <>
        <AdBar><button className="pill ghost sm" id="oneTake" onClick={() => openSheet(t("take_title"), <TakeCard />)}>{t("or_one_take")}</button></AdBar>
        <button className="voice-row" id="pickVoice" onClick={() => openSheet(t("vc_title"), <Chooser />)}><span className="vr-ico">{ICON_MIC}</span><span className="vr-txt"><small>{t("vc_title_short")}</small><b>{vname ? vname.name : t("vc_pick")}</b></span><span className="vr-go" aria-hidden="true">›</span></button>
        {curLine == null ? <p className="muted">{t("no_words_scene")}</p>
          : <Prompt l={L[curLine]} i={curLine} lean tipsBtn={<button className="info-btn" id="recTips" aria-expanded={tips} aria-controls="tipsPop" aria-label={t("tips_title")} title={t("tips_title")} onClick={() => setTips(!tips)}>i</button>} />}
        <div className="rec-tips tips-pop" id="tipsPop" hidden={!tips}><b>{t("tips_title")}</b><Tips /></div>
      </>
    );
  }
  return (
    <>
      <Chooser />
      <h3 className="rec-title">{t("rec_title")}</h3>
      <div className="rec-tips"><b>{t("tips_title")}</b><Tips /></div>
      <div className="prompts">{L.map((l, i) => <Prompt key={i} l={l} i={i} />)}</div>
      <details className="one-take" open={!!P.take || undefined}><summary>{t("or_one_take")}</summary><TakeCard /></details>
    </>
  );
}

const Tips = () => <ul><li>{t("tip_place")}</li><li>{t("tip_tone")}</li><li>{t("tip_hands")}</li></ul>;

// What a block is (said to the camera, or the voice over a product shot), from the scenario.
function BlockKind({ P, i }: { P: Project; i: number }) {
  const s = P.script!.scenes.find((x) => x.line === i);
  return s ? <span className={`chip ${s.type}`}>{t(s.type === "talking" ? "blk_talking" : "blk_broll")}</span> : null;
}

// ---- one block's card: its words, record, listen, turn into the AI voice
function Prompt({ l, i, lean = false, tipsBtn }: { l: Line; i: number; lean?: boolean; tipsBtn?: React.ReactNode }) {
  const { P, file } = useView();
  const L = P.script!.lines;
  const recOn = useAd((s) => s.rec);
  return (
    <div className={`prompt ${lean ? "lean" : ""} ${recOn && recOn.key === i ? "is-rec" : ""}`} data-prompt={i}>
      {lean ? (hasBadge(l.st) ? <div className="p-top"><Badge s={l.st} /></div> : null) : <><div className="p-top"><span className="n">{i + 1}</span><BlockKind P={P} i={i} /><Badge s={l.st} /></div>
        <p className="say" dir="auto">{l.text}</p></>}
      <div className="p-row">
        <RecBtn k={i} label={`${t("record")} ${i + 1}`} />
        <RecLabel k={i} again={!!l.recording} />{tipsBtn}
        {i > 0 && (L[i - 1].converted || L[i - 1].recording) ? <PrevEnd P={P} i={i - 1} /> : null}
        <span className="spacer" />
      </div>
      {l.recording || l.converted ? <AudioPlayer key={i} sources={[
        ...(l.recording ? [{ label: t("your_rec"), url: file(l.recording) }] : []),
        ...(l.converted ? [{ label: `${t("ai_voice")} · ${l.duration.toFixed(1)} s`, url: file(l.converted) }] : []),
      ]} /> : null}
      <div className="p-links"><UploadAudio k={i} />
        {l.recording && l.st !== "running" && l.converted ? <ActBtn k={`[data-conv="${i}"]`} className="icon-btn tool" data-conv={i} title={t("convert_again")} aria-label={t("convert_again")}
          onClick={paid(`[data-conv="${i}"]`, () => post(`/api/projects/${P.id}/lines/${i}/convert`))}>{ICON_REDO}</ActBtn> : null}</div>
      {l.recording && !l.converted && l.st !== "running" ? <div className="confirm-row"><span>{t("listen_first")}</span>
        <ActBtn k={`[data-conv="${i}"]`} className="pill dark sm" data-conv={i} onClick={paid(`[data-conv="${i}"]`, () => post(`/api/projects/${P.id}/lines/${i}/convert`))}>{t("convert_keep", { n: cr(voicePrice(l.rec_secs)) })}</ActBtn></div> : null}
      <ErrLine err={l.err} /></div>
  );
}

// The one-take card's status: what all the lines say together.
function takeState(P: Project, L: Line[]) {
  if (L.some((l) => l.st === "running")) return "running";
  if (P.take_new) return "idle";
  if (L.some((l) => l.st === "error")) return "error";
  return P.take && L.every((l) => l.st === "done") ? "done" : "idle";
}
function TakeCard() {
  const { P, file } = useView();
  const recOn = useAd((s) => s.rec);
  const L = P.script!.lines, st = takeState(P, L);
  return (
    <div className={`prompt take-card ${recOn && recOn.key === "take" ? "is-rec" : ""}`} data-prompt="take">
      <div className="p-top"><strong>{t("take_title")}</strong><Badge s={st} /></div>
      <p className="muted">{t("take_hint")}</p>
      <ol className="say-all" dir="auto">{L.map((l, k) => <li key={k}>{l.text}</li>)}</ol>
      <div className="p-row">
        <RecBtn k="take" label={t("record")} />
        <RecLabel k="take" again={!!P.take} />
        <span className="spacer" />
      </div>
      {P.take ? <AudioPlayer sources={[{ label: t("your_rec"), url: file(P.take) }]} /> : null}
      {P.take_new && st !== "running" ? <div className="confirm-row"><span>{t("listen_first")}</span>
        <ActBtn k="#convTake" className="pill dark sm" id="convTake" onClick={paid("#convTake", () => post(`/api/projects/${P.id}/take/convert`))}>{t("convert_keep", { n: cr(voicePrice(P.take_secs)) })}</ActBtn></div> : null}
      <div className="p-links"><UploadAudio k="take" /></div>
    </div>
  );
}

const UploadAudio = ({ k }: { k: Key }) => (
  <label className="icon-btn tool file-link" title={t("upload_audio_t")} aria-label={t("upload_audio_t")}>{ICON_UPLOAD}<input type="file" accept="audio/*" data-up-audio={k}
    onChange={async (e) => {
      const inp = e.currentTarget, f = inp.files && inp.files[0]; inp.value = "";
      if (f && (await ensureVoiceConsent())) sendAudio(k, f, f.name);
    }} /></label>
);

// ---- recording
function RecBtn({ k, label }: { k: Key; label: string }) {
  const recOn = useAd((s) => s.rec);
  const on = !!recOn && recOn.key === k;
  return <button className={"rec" + (on ? " on" : "")} data-rec={k} disabled={!!recOn && !on} aria-label={recOn ? (on ? t("stop") : t("record")) : label} onClick={() => toggleRecord(k)} />;
}
function RecLabel({ k, again }: { k: Key; again: boolean }) {
  const recOn = useAd((s) => s.rec);
  const on = !!recOn && recOn.key === k;
  const [, tick] = useState(0);
  useEffect(() => { if (!on) return; const id = setInterval(() => tick((n) => n + 1), 250); return () => clearInterval(id); }, [on]);
  if (!on) return <span className="rec-label" data-timer={k}>{again ? t("record_again") : t("record")}</span>;
  const s = Math.floor((Date.now() - recOn!.start) / 1000);
  return <span className="rec-label timer" data-timer={k}>{`${t("stop")}  ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`}</span>;
}

async function toggleRecord(k: Key) {
  if (REC.recorder) { REC.recorder.stop(); return; }
  if (!useSession.getState().me?.voice_consent) {           // first time: ask, then let the person press record when ready
    if (await ensureVoiceConsent()) toast(t("voice_ready"));
    return;
  }
  let stream: MediaStream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch (_) { toast(t("no_mic"), true); return; }
  const chunks: Blob[] = [];
  const rec = REC.recorder = new MediaRecorder(stream);
  useAd.setState({ rec: { key: k, start: Date.now() } });
  rec.ondataavailable = (e) => chunks.push(e.data);
  rec.onstop = async () => {
    stream.getTracks().forEach((tr) => tr.stop());
    const type = rec.mimeType || "audio/webm";
    REC.recorder = null; useAd.setState({ rec: null });
    await sendAudio(k, new Blob(chunks, { type }), type.includes("ogg") ? "rec.ogg" : type.includes("mp4") ? "rec.m4a" : "rec.webm");
  };
  rec.start();
}
async function sendAudio(k: Key, blob: Blob, name: string) {
  const P = useAd.getState().P; if (!P) return;
  const fd = new FormData(); fd.append("audio", blob, name);
  const url = k === "take" ? `/api/projects/${P.id}/take` : `/api/projects/${P.id}/lines/${k}/recording`;
  try { await api(url, { method: "POST", body: fd }); toast(t("rec_saved")); } catch (_) { /* shown */ }
  quiet(refresh)();
}

// The last 2 seconds of the block before, to start the next one in the same tone (as voice actors do).
let prevClip: HTMLAudioElement | null = null;
function PrevEnd({ P, i }: { P: Project; i: number }) {
  const [on, setOn] = useState(false);
  const play = () => {
    const l = P.script!.lines[i];
    const secs = l.converted ? l.duration : l.rec_secs;
    if (prevClip) { prevClip.pause(); prevClip = null; }
    const a = prevClip = new Audio(fileOf(P.id, l.converted || l.recording));
    const go = () => { try { a.currentTime = Math.max(0, (secs || a.duration || 0) - 2); } catch (_) { /* not seekable */ } a.play().catch(() => {}); };
    setOn(true); a.onended = a.onerror = () => setOn(false);
    if (a.readyState >= 1) go(); else a.onloadedmetadata = go;
  };
  return <button className={"link prev-end" + (on ? " on" : "")} data-prev={i} onClick={play}>▶ {t("hear_prev")}</button>;
}

// ---- the voice picker: every voice with its free sample, the chosen one clearly marked
let sample: HTMLAudioElement | null = null;
function Chooser() {
  return (
    <section className="voice-choose" aria-labelledby="vcTitle">
      <h3 id="vcTitle">{t("vc_title")}</h3><p className="muted">{t("vc_sub")}</p>
      <VoiceGrid />
    </section>
  );
}
function VoiceGrid() {
  const { P } = useView();
  const [voices, setVoices] = useState<VoiceT[] | null>(VOICES);
  const [failed, setFailed] = useState(false);
  const [tries, setTries] = useState(0);
  const [playing, setPlaying] = useState<string | null>(null);
  useEffect(() => {
    let on = true;
    (async () => {
      let v: VoiceT[];
      try { v = await loadVoices(); } catch (_) { if (on) setFailed(true); return; }
      // a saved voice that no longer exists (e.g. the test-mode voice after switching to real mode): take the first
      const cur = useAd.getState().P;
      if (cur && v[0] && !v.some((x) => x.voice_id === cur.voice_id)) {
        try { setP(await putJSON<Project>(`/api/projects/${cur.id}`, { voice_id: v[0].voice_id })); } catch (_) { /* shown */ }
      }
      if (on) setVoices(v);
    })();
    return () => { on = false; };
  }, [tries]);
  // the list can't be had (the reason stays on our side): say so and offer to try again, instead of loading forever
  if (!voices && failed) return <div className="voice-grid" id="voiceGrid"><div className="err">{t("vc_unavailable")}</div>
    <button type="button" className="pill sm" onClick={() => { setFailed(false); setTries((n) => n + 1); }}>{t("retry")}</button></div>;
  if (!voices) return <div className="voice-grid" id="voiceGrid" role="radiogroup" aria-labelledby="vcTitle"><SkelLines n={3} /></div>;
  const cur = P.voice_id;
  const listen = (v: VoiceT) => {
    const was = playing === v.preview;
    if (sample) { sample.pause(); sample = null; }
    setPlaying(null);
    if (was || !v.preview) return;                       // second press stops it
    const a = sample = new Audio(v.preview); setPlaying(v.preview);
    a.onended = a.onerror = () => setPlaying(null);
    a.play().catch(() => setPlaying(null));
  };
  const choose = (v: VoiceT) => quiet(async () => {
    if (v.voice_id === P.voice_id) return;
    const done = P.script!.lines.some((l) => l.converted);
    if (done && !(await confirmBox(t("vc_change_q"), t("vc_change_text"), t("vc_change")))) return;
    setP(await putJSON<Project>(`/api/projects/${P.id}`, { voice_id: v.voice_id }));
    toast(t("voice_changed"));
  });
  return (
    <div className="voice-grid" id="voiceGrid" role="radiogroup" aria-labelledby="vcTitle">{voices.map((v) => (
      <div key={v.voice_id} className={`vcard ${v.voice_id === cur ? "on" : ""}`}>
        <button className={"vplay" + (playing && playing === v.preview ? " on" : "")} data-play={v.preview} disabled={!v.preview} aria-label={`${t("vc_listen")} ${v.name}`} title={v.preview ? t("vc_listen") : t("vc_no_sample")} onClick={() => listen(v)} />
        <button className="vpick" role="radio" aria-checked={v.voice_id === cur} data-voice={v.voice_id} onClick={choose(v)}>
          <b>{v.name}</b><small>{v.about || ""}</small>
          <span className="vstate">{v.voice_id === cur ? "✓ " + t("vc_chosen") : t("vc_choose")}</span></button></div>
    ))}</div>
  );
}
