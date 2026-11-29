const screens = new Map(
  [...document.querySelectorAll("main > .screen")].map(screen => [screen.dataset.view || screen.id, screen]),
);
const navigationLinks = document.querySelectorAll("[data-screen-link]");
const preferences = document.getElementById("preferences");
const recordingConsent = document.getElementById("recording-consent");
const preferencesKey = "voicemitra.preferences";
let activeScreen;

function readPreferences() {
  try {
    return JSON.parse(localStorage.getItem(preferencesKey)) || {};
  } catch {
    return {};
  }
}

function savePreferences() {
  const saved = {onboarded: readPreferences().onboarded, ...Object.fromEntries(currentLanguages())};
  try {
    localStorage.setItem(preferencesKey, JSON.stringify(saved));
  } catch {
    // The same preferences remain available for this visit.
  }
  return saved;
}

function updateLanguageRoute() {
  const settings = currentLanguages();
  document.getElementById("language-route").textContent = `${settings.get("native")} → ${settings.get("target")}`;
}

function showScreen(name, {focus = true} = {}) {
  if (name === activeScreen) return;
  window.pauseRecordingPreviews();
  document.getElementById("navigation-status").textContent = "";
  for (const [screenName, screen] of screens) screen.hidden = screenName !== name;
  activeScreen = name;
  document.body.dataset.screen = name;
  for (const link of navigationLinks) {
    const current = name === "feedback" ? "speaking" : name;
    if (link.dataset.screenLink === current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }

  const preferenceSlot = document.getElementById(name === "onboarding" ? "onboarding-preferences" : "settings-preferences");
  preferenceSlot.append(preferences);
  if (name === "speaking" || name === "practice") {
    document.getElementById(`${name}-consent`).append(recordingConsent);
    recordingConsent.hidden = false;
  }
  if (focus) {
    screens.get(name).querySelector("h1").focus({preventScroll: true});
    window.scrollTo({top: 0, behavior: "instant"});
  }
}

async function navigate(name) {
  if (name === activeScreen) return;
  if (window.captureLocked && !await stopRecordingForNavigation()) {
    if (location.hash !== `#${activeScreen}`) history.replaceState(null, "", `#${activeScreen}`);
    document.getElementById("navigation-status").textContent = "Finish the microphone permission prompt before leaving this screen.";
    return;
  }
  if (location.hash !== `#${name}`) history.pushState(null, "", `#${name}`);
  showScreen(name);
}

const savedPreferences = readPreferences();
for (const select of languages.querySelectorAll("select")) {
  if ([...select.options].some(option => option.value === savedPreferences[select.name])) {
    select.value = savedPreferences[select.name];
  }
}
updateLanguageRoute();
languages.addEventListener("change", () => {
  savePreferences();
  updateLanguageRoute();
  if (memoryProfile) showProgress(memoryProfile);
});
document.getElementById("onboarding-form").addEventListener("submit", event => {
  event.preventDefault();
  const saved = savePreferences();
  try {
    localStorage.setItem(preferencesKey, JSON.stringify({...saved, onboarded: true}));
  } catch {
    // Continuing does not depend on local storage.
  }
  navigate("home");
});
document.addEventListener("click", event => {
  const link = event.target.closest("a[href^='#']");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const name = link.hash.slice(1);
  if (name === "main-content") {
    event.preventDefault();
    document.getElementById("main-content").focus();
  } else if (screens.has(name)) {
    event.preventDefault();
    navigate(name);
  }
});
window.addEventListener("hashchange", () => {
  const name = location.hash.slice(1);
  if (window.captureLocked) {
    navigate(screens.has(name) ? name : "home");
    return;
  }
  showScreen(screens.has(name) ? name : "home");
});
const initialScreen = location.hash.slice(1);
showScreen(screens.has(initialScreen) ? initialScreen : savedPreferences.onboarded ? "home" : "onboarding", {focus: false});

document.getElementById("stop-playback").addEventListener("click", () => {
  stopPlayback();
  playbackState("Playback stopped.");
});
