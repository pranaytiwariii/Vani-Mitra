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

function setBusy(busy) {
  mic.disabled = busy || !consent.checked;
  consent.disabled = busy;
  languages.disabled = busy;
  setMemoryRecording(busy);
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
mic.addEventListener("click", async () => {
  if (activeRecorder) {
    mic.disabled = true;
    if (activeRecorder.state !== "inactive") activeRecorder.stop();
    return;
  }
  if (!consent.checked) return;
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    hint.textContent = "Microphone recording requires localhost or HTTPS and a browser with MediaRecorder.";
    return;
  }
  const mimeType = formats.find(format => MediaRecorder.isTypeSupported(format));
  if (!mimeType) {
    hint.textContent = "This browser has no supported recording format. Try another browser.";
    return;
  }
  const settings = new URLSearchParams();
  for (const select of languages.querySelectorAll("select")) {
    settings.set(select.name, select.value);
  }

  setBusy(true);
  clearAnalysis();
  hint.textContent = "Waiting for microphone access…";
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
      timer.hidden = true;
      mic.textContent = "Start recording";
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
      if (failure) {
        hint.textContent = failure;
      } else {
        await upload(new Blob(chunks, {type: recorder.mimeType || mimeType}), settings);
      }
      setBusy(false);
    });

    recorder.start(250);
    activeRecorder = recorder;
    const started = performance.now();
    timer.textContent = "Recording · 0:00";
    timer.hidden = false;
    mic.textContent = "Stop recording";
    mic.disabled = false;
    hint.textContent = "Speak naturally, then stop to send your recording.";
    interval = setInterval(() => {
      const seconds = Math.min(60, Math.floor((performance.now() - started) / 1000));
      timer.textContent = `Recording · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    }, 250);
    // Leave time for encoder padding under the server's 60-second decoded limit.
    deadline = setTimeout(() => {
      if (recorder.state !== "inactive") recorder.stop();
    }, 59500);
  } catch (error) {
    stream?.getTracks().forEach(track => track.stop());
    hint.textContent = error.name === "NotAllowedError"
      ? "Microphone permission was denied. Allow access in your browser and try again."
      : "Could not start the microphone. Check that it is connected and available.";
    setBusy(false);
  }
});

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
