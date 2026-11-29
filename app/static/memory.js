const memoryToggle = document.getElementById("memory-enabled");
const memoryStatus = document.getElementById("memory-status");
const memoryPatterns = document.getElementById("memory-patterns");
const deleteMemory = document.getElementById("delete-memory");

let memoryProfile;
let memoryRecording = false;
let memoryUpdating = false;

function setMemoryRecording(recording) {
  memoryRecording = recording;
  memoryToggle.disabled = !memoryProfile || memoryRecording || memoryUpdating;
  deleteMemory.disabled = !memoryProfile?.exists || memoryRecording || memoryUpdating;
}

async function memoryRequest(path = "", options) {
  const response = await fetch(`/api/memory${path}`, {
    ...options, signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) throw new Error("Learning memory request failed.");
  return response.json();
}

function showMemory(profile) {
  memoryProfile = profile;
  memoryToggle.checked = profile.enabled;
  memoryStatus.textContent = profile.enabled
    ? "Learning memory is on."
    : "Learning memory is off. Grammar feedback is still available.";
  showProgress(profile);
  updateAnalysisPatternNotes();
  setMemoryRecording(memoryRecording);
  refreshPracticePatterns();
}

function patternLabel(pattern) {
  const words = pattern.replaceAll("_", " ");
  return words[0].toUpperCase() + words.slice(1);
}

function showProgress(profile, recommendations = null) {
  const selectedTarget = document.querySelector('#languages [name="target"]').value;
  const patterns = profile.patterns.filter(pattern => pattern.target === selectedTarget);
  const recommended = recommendations?.find(pattern => pattern.reason);
  const mastered = patterns.filter(pattern => pattern.state === "mastered").length;
  document.getElementById("home-recommendation").textContent = recommended
    ? `Recommended next · ${patternLabel(recommended.pattern_id)}`
    : "Explore exercises from your saved speaking patterns.";
  document.getElementById("home-progress").textContent = patterns.length
    ? `${patterns.length} saved ${patterns.length === 1 ? "pattern" : "patterns"} · ${mastered} mastered`
    : profile.enabled ? "Your first saved patterns will appear after you speak." : "Enable learning memory whenever you’re ready to save progress.";

  document.getElementById("progress-scope").textContent = patterns.length
    ? `${selectedTarget} patterns${profile.enabled ? "" : " · Learning memory paused. Enable it to see practice success counts."}`
    : "";
  document.getElementById("progress-empty").hidden = Boolean(patterns.length);
  document.getElementById("progress-empty-message").textContent = profile.enabled
    ? `Record an Everyday Speaking session to start tracking patterns in ${selectedTarget}.`
    : "Enable learning memory in Settings to save your speaking progress.";
  const emptyLink = document.getElementById("progress-empty-link");
  emptyLink.href = profile.enabled ? "#speaking" : "#settings";
  emptyLink.textContent = profile.enabled ? "Start speaking" : "Open Settings";

  memoryPatterns.replaceChildren();
  for (const pattern of patterns) {
    const practiceStats = recommendations?.find(row => row.pattern_id === pattern.pattern_id);
    const card = document.createElement("article");
    card.className = "card progress-card";
    const heading = document.createElement("header");
    const title = document.createElement("h2");
    title.textContent = patternLabel(pattern.pattern_id);
    const state = document.createElement("span");
    state.className = "state";
    state.dataset.state = pattern.state;
    state.textContent = patternLabel(pattern.state);
    heading.append(title, state);
    const metrics = document.createElement("dl");
    metrics.className = "progress-metrics";
    for (const [label, value] of [
      ["Mistakes heard", pattern.mistakes],
      ["Successful practice attempts", practiceStats?.successful_attempts ?? "—"],
      ["Correct spontaneous uses", pattern.correct_uses],
      ["Distinct spontaneous sessions", pattern.correct_sessions],
    ]) {
      const row = document.createElement("div");
      const term = document.createElement("dt");
      const count = document.createElement("dd");
      term.textContent = label;
      count.textContent = value;
      row.append(term, count);
      metrics.append(row);
    }
    const meter = document.createElement("progress");
    meter.max = 5;
    meter.value = Math.min(pattern.correct_uses, 5);
    meter.setAttribute("aria-label", "Correct spontaneous uses toward the five-use minimum");
    card.append(heading, metrics, meter);
    if (profile.enabled) {
      const practice = document.createElement("button");
      practice.type = "button";
      practice.textContent = practiceStats?.reason ? "Recommended practice" : "Practise pattern";
      practice.addEventListener("click", () => choosePracticePattern(pattern));
      card.append(practice);
    }
    memoryPatterns.append(card);
  }
}

async function refreshMemory() {
  try {
    showMemory(await memoryRequest());
  } catch {
    memoryStatus.textContent = "Could not load learning progress.";
  }
}

async function changeMemory(options) {
  memoryUpdating = true;
  setMemoryRecording(memoryRecording);
  try {
    showMemory(await memoryRequest("", options));
  } catch {
    memoryToggle.checked = Boolean(memoryProfile?.enabled);
    memoryStatus.textContent = "Could not update learning memory.";
  } finally {
    memoryUpdating = false;
    setMemoryRecording(memoryRecording);
  }
}

memoryToggle.addEventListener("change", () => changeMemory({
  method: "PUT",
  headers: {"Content-Type": "application/json"},
  body: JSON.stringify({enabled: memoryToggle.checked}),
}));
deleteMemory.addEventListener("click", () => {
  if (window.confirm("Delete this browser’s saved learning data?")) changeMemory({method: "DELETE"});
});

async function createMemorySession() {
  if (!memoryProfile?.enabled) return null;
  try {
    const session = await memoryRequest("/sessions", {method: "POST"});
    return session.session_id;
  } catch {
    memoryStatus.textContent = "Learning progress could not be saved for this recording.";
    return null;
  }
}

refreshMemory();
