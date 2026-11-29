const transcript = document.getElementById("transcript");
const result = document.getElementById("result");
const correction = document.getElementById("correction");
const corrected = document.getElementById("corrected");
const listenCorrection = document.getElementById("listen-correction");
const listenFeedback = document.getElementById("listen-feedback");
const mistakeSection = document.getElementById("mistake-section");
const mistakeList = document.getElementById("mistakes");
const suggestionSection = document.getElementById("suggestion-section");
const suggestions = document.getElementById("suggestions");
const playback = document.getElementById("playback");
const languageTags = {Hindi: "hi-IN", English: "en-IN", Marathi: "mr-IN"};

function updateAnalysisPatternNotes() {
  for (const note of mistakeList.querySelectorAll(".pattern-note")) {
    const pattern = memoryProfile?.patterns.find(row => row.pattern_id === note.dataset.pattern && row.target === note.dataset.target);
    note.textContent = pattern
      ? `${patternLabel(pattern.state)} · ${pattern.mistakes} ${pattern.mistakes === 1 ? "mistake" : "mistakes"} heard · ${pattern.recurrences} ${pattern.recurrences === 1 ? "recurrence" : "recurrences"}`
      : "This recording";
  }
}

function clearAnalysis() {
  resetPlayback();
  transcript.textContent = "";
  result.textContent = "";
  correction.hidden = true;
  listenCorrection.onclick = null;
  listenFeedback.hidden = true;
  listenFeedback.onclick = null;
  mistakeSection.hidden = true;
  mistakeList.replaceChildren();
  suggestionSection.hidden = true;
  suggestions.replaceChildren();
  playback.hidden = true;
  document.getElementById("analysis-content").hidden = true;
  document.getElementById("analysis-empty").hidden = false;
}

function renderAnalysis(data, settings) {
  const target = settings.get("target");
  const feedback = settings.get("feedback");
  transcript.textContent = data.speech_detected ? data.transcript : "No intelligible speech detected.";
  result.textContent = data.feedback;
  result.lang = languageTags[feedback];
  listenFeedback.hidden = false;
  listenFeedback.onclick = () => speakFeedback(data.feedback, feedback);
  document.getElementById("analysis-empty").hidden = true;
  document.getElementById("analysis-content").hidden = false;
  document.getElementById("analysis-summary").textContent = !data.transcript_reliable
    ? "We couldn’t hear enough to assess this recording."
    : data.mistakes.length
      ? `${data.mistakes.length} ${data.mistakes.length === 1 ? "mistake" : "mistakes"} to explore`
      : "Nice work. No grammar mistakes detected.";
  document.getElementById("practise-mistakes").hidden = !data.transcript_reliable || !data.mistakes.length;
  if (!data.transcript_reliable) return;

  const optional = data.naturalness_suggestions || [];
  suggestionSection.hidden = !optional.length;
  for (const suggestion of optional) {
    const item = document.createElement("li");
    const expression = document.createElement("strong");
    expression.lang = languageTags[target];
    expression.textContent = `${suggestion.original_expression} → ${suggestion.suggested_expression}`;
    const explanation = document.createElement("p");
    explanation.lang = languageTags[feedback];
    explanation.textContent = suggestion.explanation;
    item.append(expression, explanation);
    suggestions.append(item);
  }

  correction.hidden = !data.corrected_sentence;
  corrected.textContent = data.corrected_sentence || "";
  corrected.lang = languageTags[target];
  listenCorrection.onclick = () => speakFeedback(data.corrected_sentence, target);

  mistakeSection.hidden = !data.mistakes.length;
  for (const mistake of data.mistakes) {
    const card = document.createElement("article");
    card.className = "card mistake";
    const patternTitle = document.createElement("h3");
    patternTitle.textContent = patternLabel(mistake.pattern_id);
    const patternNote = document.createElement("p");
    patternNote.className = "pattern-note";
    patternNote.dataset.pattern = mistake.pattern_id;
    patternNote.dataset.target = target;
    const heading = document.createElement("p");
    heading.className = "expressions";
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
    card.append(patternTitle, patternNote, heading, explanation, example, listen);
    mistakeList.append(card);
  }
  updateAnalysisPatternNotes();
}
