const transcript = document.getElementById("transcript");
const result = document.getElementById("result");
const correction = document.getElementById("correction");
const corrected = document.getElementById("corrected");
const listenCorrection = document.getElementById("listen-correction");
const listenFeedback = document.getElementById("listen-feedback");
const mistakeSection = document.getElementById("mistake-section");
const mistakeList = document.getElementById("mistakes");
const playback = document.getElementById("playback");
const repeat = document.getElementById("repeat");
const repeatSlowly = document.getElementById("repeat-slowly");
const playbackStatus = document.getElementById("playback-status");

const languageTags = {Hindi: "hi-IN", English: "en-IN", Marathi: "mr-IN"};
let lastSpeech;
let activeUtterance;

function cancelPlayback() {
  activeUtterance = undefined;
  window.speechSynthesis?.cancel();
}

function speakFeedback(text, language, rate = 1) {
  cancelPlayback();
  playbackStatus.textContent = "";
  lastSpeech = {text, language};
  repeat.disabled = false;
  repeatSlowly.disabled = false;

  const synthesis = window.speechSynthesis;
  if (!synthesis || !window.SpeechSynthesisUtterance) {
    playbackStatus.textContent = "Speech playback is unavailable in this browser.";
    return;
  }
  const tag = languageTags[language];
  const voices = synthesis.getVoices().filter(voice => voice.localService);
  const voice = voices.find(item => item.lang.toLowerCase() === tag.toLowerCase())
    || voices.find(item => item.lang.toLowerCase().split("-")[0] === tag.split("-")[0]);
  if (!voice) {
    playbackStatus.textContent = `No system voice is available for ${language}. You can read the feedback above.`;
    return;
  }

  const utterance = new SpeechSynthesisUtterance(text);
  activeUtterance = utterance;
  utterance.lang = tag;
  utterance.voice = voice;
  utterance.rate = rate;
  utterance.onend = () => {
    if (activeUtterance === utterance) activeUtterance = undefined;
  };
  utterance.onerror = () => {
    if (activeUtterance !== utterance) return;
    activeUtterance = undefined;
    playbackStatus.textContent = "Speech playback failed. Try again or read the feedback above.";
  };
  synthesis.speak(utterance);
}

repeat.addEventListener("click", () => {
  if (lastSpeech) speakFeedback(lastSpeech.text, lastSpeech.language);
});
repeatSlowly.addEventListener("click", () => {
  if (lastSpeech) speakFeedback(lastSpeech.text, lastSpeech.language, 0.75);
});

function clearAnalysis() {
  cancelPlayback();
  lastSpeech = undefined;
  repeat.disabled = true;
  repeatSlowly.disabled = true;
  playbackStatus.textContent = "";
  transcript.textContent = "";
  result.textContent = "";
  correction.hidden = true;
  listenCorrection.onclick = null;
  listenFeedback.hidden = true;
  listenFeedback.onclick = null;
  mistakeSection.hidden = true;
  mistakeList.replaceChildren();
  playback.hidden = true;
}

function renderAnalysis(data, settings) {
  const target = settings.get("target");
  const feedback = settings.get("feedback");
  transcript.textContent = data.speech_detected ? data.transcript : "No intelligible speech detected.";
  result.textContent = data.feedback;
  result.lang = languageTags[feedback];
  listenFeedback.hidden = false;
  listenFeedback.onclick = () => speakFeedback(data.feedback, feedback);
  playback.hidden = false;
  if (!data.transcript_reliable) return;

  correction.hidden = !data.corrected_sentence;
  corrected.textContent = data.corrected_sentence || "";
  corrected.lang = languageTags[target];
  listenCorrection.onclick = () => speakFeedback(data.corrected_sentence, target);

  mistakeSection.hidden = !data.mistakes.length;
  for (const mistake of data.mistakes) {
    const card = document.createElement("article");
    card.className = "mistake";
    const heading = document.createElement("h3");
    const original = document.createElement("span");
    original.className = "original-expression";
    original.textContent = mistake.original_expression;
    const replacement = document.createElement("span");
    replacement.className = "corrected-expression";
    replacement.textContent = mistake.corrected_expression;
    heading.lang = languageTags[target];
    heading.append(original, " → ", replacement);

    const explanation = document.createElement("p");
    explanation.textContent = mistake.explanation;
    explanation.lang = languageTags[feedback];
    const example = document.createElement("p");
    const exampleText = document.createElement("span");
    exampleText.textContent = mistake.additional_example;
    exampleText.lang = languageTags[target];
    example.append("Example · ", exampleText);

    const listen = document.createElement("button");
    listen.type = "button";
    listen.className = "listen";
    listen.textContent = "Listen to explanation";
    listen.addEventListener("click", () => speakFeedback(mistake.explanation, feedback));
    card.append(heading, explanation, example, listen);
    mistakeList.append(card);
  }
}
