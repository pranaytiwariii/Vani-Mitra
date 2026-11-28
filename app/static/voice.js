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

function setBusy(busy) {
  window.recordingBusy = busy;
  mic.disabled = busy || !consent.checked;
  consent.disabled = busy;
  languages.disabled = busy;
  setMemoryRecording(busy);
  setPracticeControls();
}

async function upload(audio, settings) {
  if (!audio.size || audio.size > maxBytes) {
    hint.textContent = audio.size ? "Recording exceeds 8 MiB. Try a shorter recording." : "No audio was captured. Try again.";
    return;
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
      return;
    }
    renderAnalysis(data, settings);
    if (session) await refreshMemory();
    hint.textContent = data.transcript_reliable ? "Analysis complete." : "Try a clearer recording.";
  } catch (error) {
    hint.textContent = error.name === "TimeoutError"
      ? "The request timed out. Try again."
      : "Could not complete the request. Check your connection and try again.";
  }
}

consent.addEventListener("change", () => setBusy(false));
mic.addEventListener("click", () => captureAnswer({
  button: mic, indicator: timer, message: hint, idleLabel: "Start recording",
  prepare: clearAnalysis, submit: audio => upload(audio, currentLanguages()),
}));

function currentLanguages() {
  const settings = new URLSearchParams();
  for (const select of languages.querySelectorAll("select")) {
    settings.set(select.name, select.value);
  }
  return settings;
}

async function captureAnswer({button, indicator, message, idleLabel, prepare, submit}) {
  if (activeRecorder) {
    if (button !== activeButton) return;
    button.disabled = true;
    if (activeRecorder.state !== "inactive") activeRecorder.stop();
    return;
  }
  if (!consent.checked || window.recordingBusy) return;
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
  stopPlayback();
  playbackState("");
  prepare();
  message.textContent = "Waiting for microphone access…";
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio: true, video: false});
    const recorder = new MediaRecorder(stream, {mimeType});
    const chunks = [];
    let bytes = 0;
    let failure = "";
    let interval;
    let deadline;

    function release() {
      clearInterval(interval);
      clearTimeout(deadline);
      stream.getTracks().forEach(track => track.stop());
      activeRecorder = undefined;
      activeButton = undefined;
      indicator.hidden = true;
      button.textContent = idleLabel;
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
    recorder.addEventListener("stop", async () => {
      release();
      setBusy(true);
      try {
        if (failure || !bytes) {
          message.textContent = failure || "No audio was captured. Try again.";
        } else {
          await submit(new Blob(chunks, {type: recorder.mimeType || mimeType}));
        }
      } finally {
        setBusy(false);
      }
    });

    recorder.start(250);
    activeRecorder = recorder;
    activeButton = button;
    const started = performance.now();
    indicator.textContent = "Recording · 0:00";
    indicator.hidden = false;
    button.textContent = "Stop recording";
    button.disabled = false;
    message.textContent = "Speak, then stop to submit the recording.";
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
      notice.style.display = "block";
      notice.textContent = "Set GEMINI_API_KEY on the server to enable speech analysis.";
    }
  })
  .catch(() => { status.textContent = "Cannot reach the server."; });
