const mic = document.getElementById("mic");
const consent = document.getElementById("consent");
const languages = document.getElementById("languages");
const timer = document.getElementById("timer");
const hint = document.getElementById("hint");
const notice = document.getElementById("notice");
const status = document.getElementById("status");

const formats = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];
const maxBytes = 8 * 1024 * 1024;
let activeRecorder;
let activeButton;
let recordingSettings;
const recordingPreviews = document.querySelectorAll(".preview");
function stopRecordingForNavigation() {
  const recorder = activeRecorder;
  if (!recorder) return false;
  return new Promise(resolve => {
    recorder.addEventListener("stop", () => resolve(true), {once: true});
    if (recorder.state !== "inactive") recorder.stop();
  });
}

window.pauseRecordingPreviews = () => {
  for (const preview of recordingPreviews) preview.querySelector("audio").pause();
};

for (const preview of recordingPreviews) {
  const audio = preview.querySelector("audio");
  audio.addEventListener("play", () => {
    for (const other of recordingPreviews) {
      if (other !== preview) other.querySelector("audio").pause();
    }
    stopPlayback();
    playbackState("");
  });
}

function setBusy(busy) {
  window.recordingBusy = busy;
  mic.disabled = busy || !consent.checked || !document.getElementById("speaking-preview").hidden;
  consent.disabled = busy;
  languages.disabled = busy;
  setMemoryRecording(busy);
  setPracticeControls();
  for (const preview of recordingPreviews) {
    for (const button of preview.querySelectorAll("button")) button.disabled = busy || (button.hasAttribute("data-send") && !consent.checked);
  }
}

async function upload(audio, settings) {
  if (!audio.size || audio.size > maxBytes) {
    hint.textContent = audio.size ? "Recording exceeds 8 MiB. Try a shorter recording." : "No audio was captured. Try again.";
    return false;
  }
  hint.textContent = "Analysing recording…";
  try {
    const session = await createMemorySession();
    const response = await fetch(`/api/analyze?${settings}`, {
      method: "POST",
      body: audio,
      headers: session ? {"X-Learning-Session": session} : {},
      signal: AbortSignal.timeout(85000),
    });
    const data = await response.json();
    if (!response.ok) {
      hint.textContent = typeof data.detail === "string" ? data.detail : "Speech analysis failed. Try again.";
      return false;
    }
    clearAnalysis();
    renderAnalysis(data, settings);
    if (session) await refreshMemory();
    hint.textContent = data.transcript_reliable ? "Analysis complete." : "Try a clearer recording.";
    document.getElementById("last-analysis").hidden = false;
    if (document.body.dataset.screen === "speaking") navigate("feedback");
    return true;
  } catch (error) {
    hint.textContent = error.name === "TimeoutError"
      ? "The request timed out. Try again."
      : "Could not complete the request. Check your connection and try again.";
    return false;
  }
}

consent.addEventListener("change", () => setBusy(false));
mic.addEventListener("click", () => captureAnswer({
  button: mic, indicator: timer, message: hint, idleLabel: "Start recording",
  cancel: document.getElementById("speaking-cancel"),
  preview: document.getElementById("speaking-preview"),
  activity: document.getElementById("speaking-activity"),
  submit: audio => upload(audio, recordingSettings),
  prepare: () => { recordingSettings = currentLanguages(); },
}));

function currentLanguages() {
  const settings = new URLSearchParams();
  for (const select of languages.querySelectorAll("select")) {
    settings.set(select.name, select.value);
  }
  return settings;
}

function monitorMicrophone(stream, meter) {
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  if (!AudioContext) return () => {};
  let context;
  let frame;
  try {
    context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(analyser);
    context.resume().catch(() => {});
    const samples = new Uint8Array(analyser.fftSize);
    const bars = Array.from({length: 17}, () => document.createElement("span"));
    meter.replaceChildren(...bars);
    meter.hidden = false;
    function update() {
      analyser.getByteTimeDomainData(samples);
      const step = Math.floor(samples.length / bars.length);
      for (const [index, bar] of bars.entries()) {
        let peak = 0;
        for (let offset = index * step; offset < (index + 1) * step; offset++) {
          peak = Math.max(peak, Math.abs(samples[offset] - 128) / 128);
        }
        bar.style.setProperty("--level", Math.max(.08, Math.min(1, peak * 3)));
      }
      frame = requestAnimationFrame(update);
    }
    update();
  } catch {
    meter.hidden = true;
  }
  return () => {
    cancelAnimationFrame(frame);
    meter.replaceChildren();
    meter.hidden = true;
    context?.close().catch(() => {});
  };
}

function stageRecording(audio, preview, message, submit) {
  const player = preview.querySelector("audio");
  const send = preview.querySelector("[data-send]");
  const discard = preview.querySelector("[data-discard]");
  const url = URL.createObjectURL(audio);
  player.src = url;
  preview.hidden = false;
  function clear() {
    player.pause();
    player.removeAttribute("src");
    URL.revokeObjectURL(url);
    preview.hidden = true;
    send.onclick = discard.onclick = null;
  }
  discard.onclick = () => {
    clear();
    message.textContent = "Recording discarded.";
    setBusy(false);
  };
  send.onclick = async () => {
    player.pause();
    setBusy(true);
    try {
      if (await submit(audio)) clear();
    } finally {
      setBusy(false);
    }
  };
  message.textContent = "Your recording is ready to preview or send.";
  setBusy(false);
  send.focus();
}

async function captureAnswer({button, indicator, message, idleLabel, cancel, preview, activity, prepare, submit}) {
  if (activeRecorder) {
    if (button !== activeButton) return;
    button.disabled = true;
    if (activeRecorder.state !== "inactive") activeRecorder.stop();
    return;
  }
  if (!consent.checked || window.recordingBusy || !preview.hidden) return;
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    message.textContent = "Microphone recording requires localhost or HTTPS and a browser with MediaRecorder.";
    return;
  }
  const mimeType = formats.find(format => MediaRecorder.isTypeSupported(format));
  if (!mimeType) {
    message.textContent = "This browser has no supported recording format. Try another browser.";
    return;
  }
  setBusy(true);
  window.captureLocked = true;
  window.pauseRecordingPreviews();
  stopPlayback();
  playbackState("");
  prepare?.();
  message.textContent = "Waiting for microphone access…";
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio: true, video: false});
    const recorder = new MediaRecorder(stream, {mimeType});
    const chunks = [];
    let bytes = 0;
    let failure = "";
    let cancelled = false;
    let stopMonitor = () => {};
    let interval;
    let deadline;

    function release() {
      clearInterval(interval);
      clearTimeout(deadline);
      stream.getTracks().forEach(track => track.stop());
      activeRecorder = undefined;
      activeButton = undefined;
      indicator.hidden = true;
      cancel.hidden = true;
      cancel.onclick = null;
      delete button.dataset.recording;
      window.captureLocked = false;
      stopMonitor();
      button.querySelector("span").textContent = idleLabel;
    }

    recorder.addEventListener("dataavailable", event => {
      bytes += event.data.size;
      if (bytes > maxBytes) {
        failure = "Recording exceeds 8 MiB. Try a shorter recording.";
        if (recorder.state !== "inactive") recorder.stop();
      } else if (event.data.size) {
        chunks.push(event.data);
      }
    });
    recorder.addEventListener("error", () => {
      failure = "The microphone stopped unexpectedly. Try again.";
      if (recorder.state !== "inactive") recorder.stop();
    });
    recorder.addEventListener("stop", () => {
      release();
      if (cancelled || failure || !bytes) {
        message.textContent = cancelled ? "Recording cancelled." : failure || "No audio was captured. Try again.";
        setBusy(false);
        button.focus();
        return;
      }
      stageRecording(new Blob(chunks, {type: recorder.mimeType || mimeType}), preview, message, submit);
    });

    recorder.start(250);
    activeRecorder = recorder;
    activeButton = button;
    stopMonitor = monitorMicrophone(stream, activity);
    cancel.hidden = false;
    cancel.onclick = () => {
      cancelled = true;
      if (recorder.state !== "inactive") recorder.stop();
    };
    const started = performance.now();
    indicator.textContent = "Recording · 0:00";
    indicator.hidden = false;
    button.querySelector("span").textContent = "Stop recording";
    button.dataset.recording = "";
    button.disabled = false;
    message.textContent = "Recording your voice. Stop when you’re ready to review.";
    interval = setInterval(() => {
      const seconds = Math.min(60, Math.floor((performance.now() - started) / 1000));
      indicator.textContent = `Recording · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    }, 250);
    // Leave time for encoder padding under the server's 60-second decoded limit.
    deadline = setTimeout(() => {
      if (recorder.state !== "inactive") recorder.stop();
    }, 59500);
  } catch (error) {
    stream?.getTracks().forEach(track => track.stop());
    window.captureLocked = false;
    message.textContent = error.name === "NotAllowedError"
      ? "Microphone permission was denied. Allow access in your browser and try again."
      : "Could not start the microphone. Check that it is connected and available.";
    setBusy(false);
  }
}

fetch("/health")
  .then(response => {
    if (!response.ok) throw new Error("Health check failed");
    return response.json();
  })
  .then(health => {
    status.textContent = health.status === "ok" ? "Server running." : "Server problem.";
    if (!health.gemini_key_set) {
      for (const alert of document.querySelectorAll("[data-service-message]")) {
        alert.hidden = false;
        alert.textContent = "Voice feedback is unavailable until the server has a Gemini key. You can still explore the app and change settings.";
      }
      notice.style.display = "block";
      notice.textContent = "Set GEMINI_API_KEY on the server to enable speech analysis.";
    }
  })
  .catch(() => { status.textContent = "Cannot reach the server."; });
