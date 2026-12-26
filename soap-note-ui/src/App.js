import React, { useState, useRef, useEffect } from "react";

const API = "http://localhost:8000";

const SECTIONS = [
  ["subjective", "S", "Subjective"],
  ["objective", "O", "Objective"],
  ["assessment", "A", "Assessment"],
  ["plan", "P", "Plan"],
];

const css = `
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Newsreader:wght@500;600&display=swap');
* { box-sizing: border-box; }
body { margin: 0; background: #eaf0f4; color: #14283c; font: 16px/1.55 'Atkinson Hyperlegible', Arial, sans-serif; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 24px; }
h1, h2 { font-family: 'Newsreader', Georgia, serif; font-weight: 600; margin: 0; }
h1 { font-size: 30px; } h2 { font-size: 21px; }
header p { margin: 2px 0 20px; color: #52677a; }
.bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; background: #14283c; color: #fff; padding: 16px; border-radius: 14px; }
button, .file { font: inherit; font-weight: 700; border: 0; border-radius: 8px; padding: 10px 18px; cursor: pointer; background: #0f7c7a; color: #fff; }
button:disabled { opacity: .45; cursor: not-allowed; }
button:focus-visible, .file:focus-within, textarea:focus-visible, input:focus-visible { outline: 3px solid #f2b134; outline-offset: 2px; }
.rec { background: #c73e4a; }
.file { background: transparent; border: 1px solid #7f93a8; }
.file input { position: absolute; opacity: 0; width: 1px; }
.status { margin-left: auto; font-variant-numeric: tabular-nums; }
.error { background: #fde8ea; border-left: 4px solid #c73e4a; padding: 12px 16px; margin-top: 14px; }
.cols { display: grid; grid-template-columns: 2fr 3fr; gap: 20px; margin-top: 20px; align-items: start; }
.panel { background: #fff; border-radius: 14px; padding: 20px; min-width: 0; }
.row { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 12px; }
input[type=text], textarea { width: 100%; font: inherit; color: inherit; border: 1px solid #c5d2dc; border-radius: 8px; padding: 10px; margin-bottom: 12px; }
textarea { min-height: 240px; resize: vertical; }
.who { white-space: pre-wrap; border-top: 1px solid #dde6ed; padding-top: 12px; margin-top: 16px; }
.sec { display: grid; grid-template-columns: 56px 1fr; gap: 12px; border-top: 1px solid #dde6ed; padding: 16px 0; }
.letter { font: 600 44px/1 'Newsreader', Georgia, serif; color: #0f7c7a; }
dt { font-weight: 700; margin-top: 8px; } dd { margin: 0; overflow-wrap: anywhere; }
.muted { color: #6b7f91; }
@media (max-width: 800px) { .cols { grid-template-columns: 1fr; } .status { margin-left: 0; } }
@media print { .bar, .input, header, button, .error { display: none !important; } .cols { display: block; } body { background: #fff; } }
`;

const label = (k) => k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const show = (v) => (Array.isArray(v) ? v.join(", ") : typeof v === "object" && v ? JSON.stringify(v) : v) || "Not mentioned";

const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const val = (v) => {
  const t = Array.isArray(v) ? v.map(val).filter(Boolean).join("\n")
    : typeof v === "object" && v ? Object.values(v).map(val).filter(Boolean).join(", ")
    : String(v || "").trim();
  return /^not mentioned\.?$/i.test(t) ? "" : t;
};

function prescriptionHtml(note) {
  const s = note.subjective || {}, o = note.objective || {}, a = note.assessment || {}, p = note.plan || {};
  const block = (title, v) => `<h3>${title}</h3><div class="box" contenteditable>${esc(val(v))}</div>`;
  const meds = val(p.medications_prescribed).split(/\n|;/).filter((m) => m.trim());
  const rows = (meds.length ? meds : [""])
    .map((m, i) => `<tr><td>${i + 1}</td><td contenteditable>${esc(m.trim())}</td></tr>`).join("");
  const field = (name, text = "") => `<div>${name}: <span contenteditable>${esc(text)}</span></div>`;
  return `<!doctype html><html><head><meta charset="utf-8"><title>Prescription</title><style>
    @page { size: A4; margin: 14mm; }
    body { font: 13px/1.5 Arial, sans-serif; color: #111; max-width: 180mm; margin: 0 auto; padding: 12px; }
    .head { border-bottom: 3px solid #0f7c7a; padding-bottom: 8px; display: flex; justify-content: space-between; gap: 16px; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 20px; padding: 10px 0; border-bottom: 1px solid #999; }
    span[contenteditable] { display: inline-block; min-width: 140px; border-bottom: 1px dotted #888; }
    h3 { margin: 12px 0 3px; font-size: 13px; } .box { white-space: pre-wrap; min-height: 20px; }
    table { width: 100%; border-collapse: collapse; } td, th { border: 1px solid #999; padding: 6px; text-align: left; }
    .rx { font-size: 24px; font-weight: bold; margin-top: 14px; }
    .sign { margin-top: 50px; text-align: right; } .note { font-size: 11px; color: #555; margin-top: 18px; }
    button { padding: 10px 18px; margin-bottom: 12px; } @media print { button { display: none; } }
  </style></head><body>
    <button onclick="window.print()">Save as PDF</button>
    <div class="head">
      <div><span contenteditable><b>Hospital / clinic name</b></span><br><span contenteditable>Address and phone</span></div>
      <div>${field("Doctor")}${field("Qualification")}${field("Reg. no.")}</div>
    </div>
    <div class="grid">${field("Patient name")}${field("Date", new Date().toLocaleDateString("en-IN"))}${field("Age / Sex")}${field("UHID")}</div>
    ${block("Allergies", s.allergies)}
    ${block("Chief complaint", s.chief_complaint)}
    ${block("Vitals", o.vital_signs)}
    ${block("Examination", o.physical_examination)}
    ${block("Diagnosis", a.diagnosis)}
    <div class="rx">&#8478;</div>
    <table><tr><th style="width:36px">No.</th><th>Medicine, strength, dose, frequency, duration</th></tr>${rows}</table>
    ${block("Test results", o.diagnostic_tests)}
    ${block("Treatment and advice", [p.treatment, p.patient_education])}
    ${block("Referral", p.referrals)}
    ${block("Follow-up", p.follow_up)}
    <div class="sign">______________________<br>Doctor's signature and stamp</div>
    <div class="note">Drafted with AI from the consultation. Not valid until checked and signed by a registered doctor.</div>
  </body></html>`;
}

export default function App() {
  const [context, setContext] = useState("");
  const [transcript, setTranscript] = useState("");
  const [speakers, setSpeakers] = useState("");
  const [note, setNote] = useState(null);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const recorder = useRef(null);

  useEffect(() => {
    if (!recording) return;
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [recording]);

  async function call(path, options) {
    const res = await fetch(API + path, options);
    const data = await res.json();
    if (!data.success) throw new Error(data.error || "Request failed");
    return data;
  }

  async function transcribe(blob, name) {
    setError("");
    setBusy("Transcribing audio…");
    try {
      const form = new FormData();
      form.append("file", blob, name);
      const data = await call("/api/transcribe/audio", { method: "POST", body: form });
      setTranscript(data.transcription.trim());
      setSpeakers("");
      setNote(null);
    } catch (e) {
      setError(`Transcription failed: ${e.message}. Check that the backend is running and ffmpeg is installed.`);
    }
    setBusy("");
  }

  async function startRecording() {
    setError("");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      setError("Could not use the microphone. Allow microphone access in the browser and try again.");
      return;
    }

    const sessionId = `live_${Date.now()}`;
    let count = 0;
    let queue = Promise.resolve(); // keeps chunks in order

    const send = (blob) => {
      const id = String(++count);
      queue = queue.then(async () => {
        try {
          const form = new FormData();
          form.append("file", blob, `chunk_${id}.webm`);
          form.append("chunkId", id);
          form.append("sessionId", sessionId);
          const data = await call("/api/transcribe/chunk", { method: "POST", body: form });
          if (data.transcription) {
            setTranscript((old) => (old ? `${old} ${data.transcription}` : data.transcription));
          }
        } catch (e) {
          setError(`Part ${id} was not transcribed: ${e.message}. Check the backend terminal.`);
        }
      });
    };

    // Each part is its own recording, so every file sent is complete and readable
    const recordPart = () => {
      const rec = new MediaRecorder(stream);
      const parts = [];
      rec.ondataavailable = (e) => parts.push(e.data);
      rec.onstop = () => {
        send(new Blob(parts, { type: "audio/webm" }));
        if (recorder.current.active) {
          recordPart();
        } else {
          stream.getTracks().forEach((t) => t.stop());
          queue.then(() => {
            setBusy("");
            fetch(`${API}/api/transcribe/session/${sessionId}`, { method: "DELETE" }).catch(() => {});
          });
        }
      };
      rec.start();
      recorder.current.rec = rec;
      setTimeout(() => rec.state === "recording" && rec.stop(), 8000);
    };

    recorder.current = { active: true };
    setTranscript("");
    setSpeakers("");
    setNote(null);
    setSeconds(0);
    setRecording(true);
    recordPart();
  }

  function stopRecording() {
    recorder.current.active = false;
    setRecording(false);
    setBusy("Finishing transcript…");
    recorder.current.rec.stop();
  }

  async function generate() {
    setError("");
    setBusy("Writing SOAP note…");
    try {
      const data = await call("/api/soap/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transcription: transcript, patient_context: context }),
      });
      setNote(data.soap_notes);
      setSpeakers(data.speaker_transcript || "");
    } catch (e) {
      setError(`Could not write the note: ${e.message}`);
    }
    setBusy("");
  }

  function reset() {
    if ((transcript || note) && !window.confirm("Clear this consultation and start a new one?")) return;
    setContext("");
    setTranscript("");
    setSpeakers("");
    setNote(null);
    setSeconds(0);
    setError("");
  }

  function openPrescription() {
    const page = window.open("", "_blank");
    if (!page) {
      setError("Allow pop-ups for this site to open the prescription.");
      return;
    }
    page.document.write(prescriptionHtml(note));
    page.document.close();
  }

  function copyNote() {
    const text = SECTIONS.map(([key, , title]) =>
      [title.toUpperCase(), ...Object.entries(note[key] || {}).map(([k, v]) => `${label(k)}: ${show(v)}`)].join("\n")
    ).join("\n\n");
    navigator.clipboard.writeText(text).catch(() => setError("Copy failed. Select the text and copy it."));
  }

  const time = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

  return (
    <div className="wrap">
      <style>{css}</style>
      <header>
        <h1>SOAP Note Assistant</h1>
        <p>Record a consultation, check the transcript, then get a draft note.</p>
      </header>

      <div className="bar">
        {recording ? (
          <button className="rec" onClick={stopRecording}>Stop recording</button>
        ) : (
          <button className="rec" onClick={startRecording} disabled={!!busy}>Start recording</button>
        )}
        <label className="file">
          Upload audio
          <input
            type="file"
            accept=".mp3,.wav,.m4a,.ogg,.flac,.mp4,.webm"
            disabled={recording || !!busy}
            onChange={(e) => {
              const f = e.target.files[0];
              if (f) transcribe(f, f.name);
              e.target.value = "";
            }}
          />
        </label>
        <button onClick={reset} disabled={recording || !!busy}>Reset</button>
        <span className="status" aria-live="polite">{recording ? `Recording ${time}, text updates every few seconds` : busy || "Ready"}</span>
      </div>

      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <section className="panel input">
          <div className="row"><h2>Transcript</h2></div>
          <input type="text" aria-label="Patient context" placeholder="Patient context (optional)" value={context} onChange={(e) => setContext(e.target.value)} />
          <textarea aria-label="Transcript" readOnly={recording} placeholder="Record, upload, or type the consultation here." value={transcript} onChange={(e) => setTranscript(e.target.value)} />
          <button onClick={generate} disabled={!transcript.trim() || !!busy || recording}>Create SOAP note</button>
          {speakers && (
            <div className="who">
              <strong>Who said what (AI guess, please check)</strong>
              <div>{speakers}</div>
            </div>
          )}
        </section>

        <section className="panel">
          <div className="row">
            <h2>Draft note</h2>
            {note && (
              <span>
                <button onClick={copyNote}>Copy</button>{" "}
                <button onClick={openPrescription}>Prescription PDF</button>
              </span>
            )}
          </div>
          {!note && <p className="muted">Your note will appear here after you create it.</p>}
          {note && SECTIONS.map(([key, letter, title]) => (
            <div className="sec" key={key}>
              <div className="letter" aria-hidden="true">{letter}</div>
              <div>
                <h2>{title}</h2>
                <dl>
                  {Object.entries(note[key] || {}).map(([k, v]) => (
                    <React.Fragment key={k}>
                      <dt>{label(k)}</dt>
                      <dd>{show(v)}</dd>
                    </React.Fragment>
                  ))}
                </dl>
              </div>
            </div>
          ))}
          {note && <p className="muted">AI-generated draft. A clinician must review it before use.</p>}
        </section>
      </div>
    </div>
  );
}