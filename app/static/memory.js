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
  memoryPatterns.replaceChildren();
  for (const pattern of profile.patterns) {
    const item = document.createElement("li");
    const name = pattern.pattern_id.replaceAll("_", " ");
    item.textContent = `${pattern.target} · ${name} · ${pattern.state} · ${pattern.correct_uses} correct uses across ${pattern.correct_sessions} sessions`;
    if (profile.enabled) {
      const practice = document.createElement("button");
      practice.type = "button";
      practice.textContent = "Practice";
      practice.addEventListener("click", () => choosePracticePattern(pattern));
      item.append(" ", practice);
    }
    memoryPatterns.append(item);
  }
  setMemoryRecording(memoryRecording);
  refreshPracticePatterns();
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
