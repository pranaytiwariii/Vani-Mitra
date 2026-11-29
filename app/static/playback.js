const repeat = document.getElementById("repeat");
const repeatSlowly = document.getElementById("repeat-slowly");
const playbackStatus = document.getElementById("playback-status");
const audioPlayer = document.getElementById("playback-audio");
const diagnostics = document.getElementById("playback-diagnostics");
const diagnosticOutput = document.getElementById("diagnostic-output");
const synthesis = window.speechSynthesis;

let selection;
let attempt;
let voices = [];
let selectedVoice;
const audioCache = new Map();
const maxCachedClips = 8;
let lastError = "";

function updateDiagnostics() {
  if (!diagnostics.open) return;
  const state = synthesis && window.SpeechSynthesisUtterance
    ? `Available · paused: ${synthesis.paused} · speaking: ${synthesis.speaking} · queued: ${synthesis.pending}`
    : "Unavailable";
  diagnosticOutput.textContent = [
    `Browser speech: ${state}`,
    `Provider: ${selectedVoice?.provider || "none"}`,
    `Selected voice: ${selectedVoice?.name || "none"}`,
    `Voice location: ${selectedVoice?.location || "none"}`,
    `Last error: ${lastError || "none"}`,
    `Available voices (${voices.length}):`,
    ...voices.map(voice => `${voice.name} (${voice.lang}, ${voice.localService ? "local" : "remote"})`),
  ].join("\n");
}

function refreshVoices() {
  voices = synthesis?.getVoices() || [];
  updateDiagnostics();
}

synthesis?.addEventListener("voiceschanged", refreshVoices);
diagnostics.addEventListener("toggle", refreshVoices);
refreshVoices();

function playbackState(state, detail) {
  playbackStatus.toggleAttribute?.("data-playing", state === "Speaking");
  playbackStatus.textContent = detail ? `${state} — ${detail}` : state;
  updateDiagnostics();
}

function stopPlayback() {
  const previous = attempt;
  attempt = undefined;
  previous?.abort();
  synthesis?.cancel();
  audioPlayer.pause();
}

function resetPlayback() {
  stopPlayback();
  if (selection?.url) URL.revokeObjectURL(selection.url);
  selection = undefined;
  audioPlayer.removeAttribute("src");
  audioPlayer.hidden = true;
  repeat.disabled = true;
  repeatSlowly.disabled = true;
  audioCache.clear();
  selectedVoice = undefined;
  playbackState("");
}

function chooseVoice(tag) {
  const normalize = value => value.replaceAll("_", "-").toLowerCase();
  const wanted = normalize(tag);
  const exact = voices.filter(voice => normalize(voice.lang) === wanted);
  const compatible = exact.length ? exact : voices.filter(
    voice => normalize(voice.lang).split("-")[0] === wanted.split("-")[0],
  );
  return compatible.find(voice => voice.localService) || compatible[0];
}

function waitForVoice(tag, signal) {
  refreshVoices();
  const voice = chooseVoice(tag);
  if (voice || signal.aborted) return Promise.resolve(voice);
  return new Promise(resolve => {
    const finish = () => {
      clearTimeout(timeout);
      synthesis.removeEventListener("voiceschanged", changed);
      signal.removeEventListener("abort", finish);
      resolve(signal.aborted ? undefined : chooseVoice(tag));
    };
    const changed = () => {
      if (chooseVoice(tag)) finish();
    };
    const timeout = setTimeout(finish, 1500);
    synthesis.addEventListener("voiceschanged", changed);
    signal.addEventListener("abort", finish, {once: true});
  });
}

async function startPlayback(source, rate, fallbackReason) {
  stopPlayback();
  const controller = new AbortController();
  const {signal} = controller;
  attempt = controller;
  selection.source = source;
  const {text, language} = selection;
  let timer;
  const current = () => attempt === controller;
  const watch = (milliseconds, message) => {
    clearTimeout(timer);
    timer = setTimeout(() => fail(message), milliseconds);
  };
  const fail = message => {
    if (!current()) return;
    lastError = `${source === "native" ? "Browser voice" : "Gemini audio"}: ${message}`;
    if (source === "native") {
      startPlayback("cloud", rate, message);
      return;
    }
    stopPlayback();
    audioPlayer.hidden = true;
    playbackState("Failed", message);
  };
  signal.addEventListener("abort", () => clearTimeout(timer), {once: true});
  selectedVoice = source === "cloud"
    ? {provider: "Gemini TTS", name: "Kore", location: "remote"}
    : undefined;
  const preparing = source === "native" ? "Finding a browser voice…" : "Loading Gemini audio…";
  playbackState("Preparing", fallbackReason ? `${fallbackReason} ${preparing}` : preparing);

  if (source === "native") {
    audioPlayer.hidden = true;
    if (!synthesis || !window.SpeechSynthesisUtterance) {
      fail("SpeechSynthesis is unavailable.");
      return;
    }
    try {
      const voice = await waitForVoice(languageTags[language], signal);
      if (!current()) return;
      if (!voice) {
        fail(`No compatible ${language} browser voice was found.`);
        return;
      }
      selectedVoice = {
        provider: "Browser SpeechSynthesis",
        name: `${voice.name} (${voice.lang})`,
        location: voice.localService ? "local" : "remote",
      };
      updateDiagnostics();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = voice.lang;
      utterance.voice = voice;
      utterance.rate = rate;
      let started = false;
      signal.addEventListener("abort", () => {
        utterance.onstart = utterance.onend = utterance.onerror = null;
      }, {once: true});
      utterance.onstart = () => {
        if (!current()) return;
        started = true;
        playbackState("Speaking");
        watch(Math.max(15000, (text.length / rate) * 200), "The browser voice did not finish.");
      };
      utterance.onend = () => {
        if (!current()) return;
        if (!started) {
          fail("The browser ended playback before speech started.");
          return;
        }
        clearTimeout(timer);
        attempt = undefined;
        playbackState("Completed");
      };
      utterance.onerror = event => fail(`The browser voice reported ${event.error || "an unknown error"}.`);
      if (synthesis.paused) synthesis.resume();
      watch(5000, "The browser voice did not start.");
      synthesis.speak(utterance);
    } catch (error) {
      fail(`The browser voice could not play (${error.name}).`);
    }
    return;
  }

  try {
    if (!selection.url) {
      const cacheKey = JSON.stringify([language, text]);
      let audio = audioCache.get(cacheKey);
      if (audio) {
        audioCache.delete(cacheKey);
      } else {
        watch(45000, "Gemini audio did not arrive in time.");
        const response = await fetch("/api/tts", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({text, language}),
          signal,
        });
        if (!response.ok) {
          const {detail} = await response.json().catch(() => ({}));
          throw new Error(typeof detail === "string" ? detail : `Gemini audio request failed (HTTP ${response.status}).`);
        }
        audio = await response.blob();
        if (!current()) return;
        if (audio.type !== "audio/wav" || !audio.size) throw new Error("The server returned no playable WAV audio.");
      }
      audioCache.set(cacheKey, audio);
      if (audioCache.size > maxCachedClips) audioCache.delete(audioCache.keys().next().value);
      selection.url = URL.createObjectURL(audio);
      audioPlayer.src = selection.url;
    }
    audioPlayer.hidden = false;
    audioPlayer.currentTime = 0;
    audioPlayer.playbackRate = rate;
    audioPlayer.addEventListener("playing", () => {
      clearTimeout(timer);
      playbackState("Speaking");
    }, {signal});
    audioPlayer.addEventListener("ended", () => playbackState("Completed"), {signal});
    audioPlayer.addEventListener("waiting", () => {
      playbackState("Preparing", "Buffering audio…");
      watch(5000, "The browser audio player stopped buffering.");
    }, {signal});
    audioPlayer.addEventListener("pause", () => {
      if (audioPlayer.ended || !audioPlayer.paused) return;
      if (audioPlayer.currentTime > 0) {
        clearTimeout(timer);
        playbackState("Paused");
      }
    }, {signal});
    audioPlayer.addEventListener("error", () => fail(`The browser audio player reported error ${audioPlayer.error?.code || "unknown"}.`), {signal});
    watch(5000, "The browser audio player did not start.");
    try {
      await audioPlayer.play();
    } catch (error) {
      if (error.name !== "NotAllowedError") throw error;
      if (!current()) return;
      clearTimeout(timer);
      lastError = "Gemini audio: browser blocked automatic playback.";
      playbackState("Failed", "Automatic playback was blocked. Press Play on the audio player.");
    }
  } catch (error) {
    if (current()) {
      audioCache.delete(JSON.stringify([language, text]));
      if (selection.url) URL.revokeObjectURL(selection.url);
      selection.url = undefined;
      audioPlayer.removeAttribute("src");
    }
    fail(error.message || "The Gemini audio request failed.");
  }
}

function speakFeedback(text, language) {
  if (window.recordingBusy) return;
  window.pauseRecordingPreviews?.();
  const controls = document.getElementById("playback");
  controls.hidden = false;
  if (selection?.url) {
    audioPlayer.removeAttribute("src");
    URL.revokeObjectURL(selection.url);
  }
  selection = {text, language};
  lastError = "";
  repeat.disabled = false;
  repeatSlowly.disabled = false;
  startPlayback("native", 1);
}

repeat.addEventListener("click", () => {
  if (selection && !window.recordingBusy) startPlayback(selection.source, 1);
});
repeatSlowly.addEventListener("click", () => {
  if (selection && !window.recordingBusy) startPlayback(selection.source, 0.75);
});
