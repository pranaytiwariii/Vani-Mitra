const practiceSection = document.getElementById("guided-practice");
const practicePattern = document.getElementById("practice-pattern");
const practiceType = document.getElementById("practice-type");
const practiceGenerate = document.getElementById("practice-generate");
const practiceMic = document.getElementById("practice-mic");
const practiceStatus = document.getElementById("practice-status");
const targetSelect = document.querySelector('#languages [name="target"]');

let practicePatterns = [];
let practiceRequestVersion = 0;
let practiceExercise;
let practiceEvaluation;
let practiceGenerationKey;
let practiceGenerating = false;

function setPracticeControls() {
  const busy = window.recordingBusy || practiceGenerating;
  practiceType.disabled = busy;
  practicePattern.disabled = busy || !practicePatterns.length;
  practiceGenerate.disabled = busy || !practicePattern.value;
  practiceMic.disabled = busy || !practiceExercise || !consent.checked;
}

function selectedPracticePattern() {
  return practicePatterns.find(pattern => pattern.pattern_id === practicePattern.value);
}

function showPracticeReason() {
  const pattern = selectedPracticePattern();
  document.getElementById("practice-reason").textContent = pattern
    ? [pattern.state, pattern.reason, `${pattern.successful_attempts} successful practice attempts`].filter(Boolean).join(" · ")
    : "";
}

function clearPracticeExercise() {
  practiceExercise = undefined;
  practiceEvaluation = undefined;
  practiceGenerationKey = undefined;
  document.getElementById("practice-exercise").hidden = true;
  document.getElementById("practice-result").hidden = true;
  practiceGenerate.textContent = "Generate exercise";
  practiceMic.textContent = "Record answer";
  setPracticeControls();
}

async function practiceRequest(path, options) {
  const response = await fetch(`/api/practice${path}`, {...options, signal: AbortSignal.timeout(85000)});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Practice request failed.");
  return data;
}

async function refreshPracticePatterns(preferred = practicePattern.value) {
  const version = ++practiceRequestVersion;
  if (!memoryProfile?.enabled) {
    practicePatterns = [];
    practicePattern.replaceChildren();
    clearPracticeExercise();
    showPracticeReason();
    practiceStatus.textContent = "Enable personalised learning memory to practise saved patterns.";
    return;
  }
  try {
    const data = await practiceRequest(`/recommendations?target=${encodeURIComponent(targetSelect.value)}`);
    if (version !== practiceRequestVersion) return;
    practicePatterns = data.patterns;
    const placeholder = new Option("Select a pattern", "");
    practicePattern.replaceChildren(placeholder);
    for (const pattern of practicePatterns) {
      const label = pattern.pattern_id.replaceAll("_", " ");
      practicePattern.add(new Option(pattern.reason ? `${label} (recommended)` : label, pattern.pattern_id));
    }
    const chosen = practicePatterns.find(pattern => pattern.pattern_id === preferred)
      || practicePatterns.find(pattern => pattern.reason);
    practicePattern.value = chosen?.pattern_id || "";
    showPracticeReason();
    setPracticeControls();
    if (!practicePatterns.length) {
      practiceStatus.textContent = "Complete an Everyday Conversation recording to find a pattern to practise.";
    } else if (!practiceExercise) {
      practiceStatus.textContent = "Choose a pattern and generate an exercise.";
    }
  } catch (error) {
    if (version === practiceRequestVersion) practiceStatus.textContent = error.message;
  }
}

async function choosePracticePattern(pattern) {
  if (window.recordingBusy || practiceGenerating) return;
  targetSelect.value = pattern.target;
  clearPracticeExercise();
  await refreshPracticePatterns(pattern.pattern_id);
  practiceSection.scrollIntoView({block: "start"});
}

function showPracticeExercise(exercise) {
  practiceExercise = exercise;
  practiceEvaluation = undefined;
  document.getElementById("practice-exercise").hidden = false;
  document.getElementById("practice-result").hidden = true;
  for (const id of ["practice-objective", "practice-instructions", "practice-prompt"]) {
    document.getElementById(id).lang = languageTags[exercise.feedback];
  }
  document.getElementById("practice-example").lang = languageTags[exercise.target];
  document.getElementById("practice-objective").textContent = exercise.objective;
  document.getElementById("practice-instructions").textContent = exercise.instructions;
  document.getElementById("practice-prompt").textContent = exercise.prompt;
  document.getElementById("practice-example").textContent = exercise.example_answer || "";
  document.getElementById("practice-listen-example").hidden = !exercise.example_answer;
  practiceGenerate.textContent = "Generate another exercise";
  practiceMic.textContent = "Record answer";
}

practiceGenerate.addEventListener("click", async () => {
  const pattern = selectedPracticePattern();
  if (!pattern) return;
  practiceGenerating = true;
  setBusy(true);
  stopPlayback();
  practiceStatus.textContent = "Generating an exercise…";
  practiceGenerationKey ||= crypto.randomUUID();
  try {
    const exercise = await practiceRequest("/exercises", {
      method: "POST",
      headers: {"Content-Type": "application/json", "Idempotency-Key": practiceGenerationKey},
      body: JSON.stringify({
        ...Object.fromEntries(currentLanguages()), pattern_id: pattern.pattern_id, exercise_type: practiceType.value,
      }),
    });
    practiceGenerationKey = undefined;
    showPracticeExercise(exercise);
    practiceStatus.textContent = "Exercise ready.";
  } catch (error) {
    practiceStatus.textContent = error.message;
  } finally {
    practiceGenerating = false;
    setBusy(false);
  }
});

practicePattern.addEventListener("change", () => {
  clearPracticeExercise();
  showPracticeReason();
});
practiceType.addEventListener("change", clearPracticeExercise);
document.getElementById("languages").addEventListener("change", () => {
  clearPracticeExercise();
  refreshPracticePatterns();
});

document.getElementById("practice-listen").addEventListener("click", () => {
  if (!practiceExercise) return;
  const {instructions, prompt, feedback} = practiceExercise;
  speakFeedback(instructions === prompt ? instructions : `${instructions} ${prompt}`, feedback);
});
document.getElementById("practice-listen-example").addEventListener("click", () => {
  if (practiceExercise?.example_answer) speakFeedback(practiceExercise.example_answer, practiceExercise.target);
});
document.getElementById("practice-listen-feedback").addEventListener("click", () => {
  if (practiceEvaluation) speakFeedback(practiceEvaluation.feedback, practiceExercise.feedback);
});

practiceMic.addEventListener("click", () => captureAnswer({
  button: practiceMic,
  indicator: document.getElementById("practice-timer"),
  message: practiceStatus,
  idleLabel: practiceEvaluation ? "Retry answer" : "Record answer",
  prepare() {
    document.getElementById("practice-result").hidden = true;
  },
  async submit(audio) {
    practiceStatus.textContent = "Evaluating your answer…";
    try {
      const evaluation = await practiceRequest(`/exercises/${practiceExercise.exercise_id}/attempts`, {
        method: "POST", body: audio, headers: {"X-Recording-Consent": "true"},
      });
      practiceEvaluation = evaluation;
      const label = evaluation.outcome.replaceAll("_", " ");
      document.getElementById("practice-outcome").textContent = label[0].toUpperCase() + label.slice(1);
      document.getElementById("practice-transcript").textContent = evaluation.transcript;
      document.getElementById("practice-explanation").textContent = evaluation.explanation;
      const evidence = document.getElementById("practice-evidence");
      evidence.hidden = !evaluation.supporting_expression;
      evidence.textContent = evaluation.supporting_expression || "";
      const corrected = document.getElementById("practice-corrected-section");
      corrected.hidden = !evaluation.corrected_expression;
      document.getElementById("practice-correction").textContent = evaluation.corrected_expression || "";
      document.getElementById("practice-correction").lang = languageTags[practiceExercise.target];
      for (const id of ["practice-explanation", "practice-feedback"]) {
        document.getElementById(id).lang = languageTags[practiceExercise.feedback];
      }
      document.getElementById("practice-feedback").textContent = evaluation.feedback;
      document.getElementById("practice-result").hidden = false;
      practiceMic.textContent = "Retry answer";
      practiceStatus.textContent = "Practice feedback ready.";
      await refreshMemory();
    } catch (error) {
      practiceStatus.textContent = error.message;
    }
  },
}));
