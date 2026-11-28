const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {test} = require("node:test");
const vm = require("node:vm");

const script = readFileSync(new URL("../app/static/playback.js", require("node:url").pathToFileURL(__filename)), "utf8");
const remoteHindi = {name: "Google हिन्दी", lang: "hi-IN", localService: false};
const localEnglish = {name: "English", lang: "en-IN", localService: true};

function browser(voices) {
  const elements = new Map();
  const spoken = [];
  const requests = [];
  const synthesis = new EventTarget();
  let currentUtterance;
  synthesis.getVoices = () => voices;
  synthesis.cancel = () => {
    currentUtterance?.onerror?.({error: "canceled"});
    currentUtterance = undefined;
  };
  synthesis.speak = utterance => {
    assert.equal(currentUtterance, undefined);
    currentUtterance = utterance;
    spoken.push(utterance);
    utterance.onstart();
  };
  function element(id) {
    if (!elements.has(id)) {
      const node = new EventTarget();
      node.open = true;
      node.removeAttribute = attribute => { delete node[attribute]; };
      node.pause = () => { node.paused = true; };
      node.play = async () => {
        node.paused = false;
        node.dispatchEvent(new Event("playing"));
        node.dispatchEvent(new Event("ended"));
      };
      elements.set(id, node);
    }
    return elements.get(id);
  }
  const context = vm.createContext({
    document: {getElementById: element},
    window: {speechSynthesis: synthesis, SpeechSynthesisUtterance: Object},
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    languageTags: {Hindi: "hi-IN", English: "en-IN"},
    AbortController, URL, setTimeout, clearTimeout,
    fetch: async (path, options) => {
      assert.equal(path, "/api/tts");
      requests.push(JSON.parse(options.body));
      return {ok: true, blob: async () => new Blob(["audio"], {type: "audio/wav"})};
    },
  });
  vm.runInContext(script, context);
  return {
    element, spoken, requests,
    select(text, language) { context.speakFeedback(text, language); },
    reset() { context.resetPlayback(); },
  };
}

async function waitFor(condition) {
  const deadline = Date.now() + 2500;
  while (!condition() && Date.now() < deadline) await new Promise(resolve => setTimeout(resolve, 10));
  assert.ok(condition());
}

test("remote-only Hindi voice speaks via the browser and reports its provider", async t => {
  const app = browser([remoteHindi, localEnglish]);
  t.after(app.reset);
  app.select("नमस्ते", "Hindi");
  await waitFor(() => app.spoken.length === 1);
  assert.equal(app.spoken[0].voice, remoteHindi);
  assert.match(app.element("diagnostic-output").textContent, /Provider: Browser SpeechSynthesis[\s\S]*Google हिन्दी \(hi-IN\)[\s\S]*Voice location: remote/);
  assert.equal(app.requests.length, 0);
});

test("exact locale wins over variants, and local English wins an exact tie", async t => {
  const app = browser([
    {...localEnglish, name: "Remote English", localService: false},
    {...remoteHindi, name: "Hindi variant", lang: "hi", localService: true},
    localEnglish, remoteHindi,
  ]);
  t.after(app.reset);
  app.select("Hello", "English");
  await waitFor(() => app.spoken.length === 1);
  assert.equal(app.spoken[0].voice, localEnglish);
  assert.match(app.element("diagnostic-output").textContent, /Voice location: local/);
  app.select("नमस्ते", "Hindi");
  await waitFor(() => app.spoken.length === 2);
  assert.equal(app.spoken[1].voice, remoteHindi);
  assert.equal(app.requests.length, 0);
});

test("zero voices trigger automatic Gemini playback and cache repeated selections", async t => {
  const voices = [];
  const app = browser(voices);
  t.after(app.reset);
  app.select("नमस्ते", "Hindi");
  await waitFor(() => app.element("playback-status").textContent === "Completed");
  assert.deepEqual(app.requests, [{text: "नमस्ते", language: "Hindi"}]);
  assert.match(app.element("diagnostic-output").textContent, /Provider: Gemini TTS[\s\S]*Selected voice: Kore[\s\S]*Voice location: remote/);
  app.element("repeat-slowly").dispatchEvent(new Event("click"));
  assert.equal(app.element("playback-audio").playbackRate, 0.75);
  voices.push(localEnglish);
  app.select("Hello", "English");
  await waitFor(() => app.spoken.length === 1);
  app.select("नमस्ते", "Hindi");
  await waitFor(() => app.element("playback-status").textContent === "Completed");
  assert.equal(app.requests.length, 1);
  assert.equal(app.spoken.length, 1);
});

test("browser synthesis errors fall back in the same language", async t => {
  const app = browser([localEnglish]);
  t.after(app.reset);
  app.select("Hello", "English");
  await waitFor(() => app.spoken.length === 1);
  app.spoken[0].onerror({error: "synthesis-failed"});
  await waitFor(() => app.element("playback-status").textContent === "Completed");
  assert.deepEqual(app.requests, [{text: "Hello", language: "English"}]);
  assert.match(app.element("diagnostic-output").textContent, /synthesis-failed/);
});
