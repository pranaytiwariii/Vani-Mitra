# VoiceMitra · Codex Evidence Pack

**GeeksforGeeks × OpenAI Build with Codex contest**  
Evidence reviewed December 5, 2026. Repository snapshot through [`09c20ff`](https://github.com/pranaytiwariii/Vani-Mitra/commit/09c20ff).

## 1. Project and problem

VoiceMitra is a voice-first communication coach for Indian learners who understand a language but struggle to speak it confidently. Generic lessons rarely reflect the mistakes a learner makes in everyday conversation. VoiceMitra lets learners speak naturally, review a verbatim transcript, hear explanations in their chosen feedback language, and practise patterns observed in their own speech.

The primary demo is Hindi-native, English-target, with Hindi feedback. The three language settings are independent. With opt-in learning memory, the application tracks genuine grammatical patterns across recordings and generates guided exercises. Practice results are separate from spontaneous mastery, which requires five distinct, confidently correct uses across at least three spontaneous sessions without recurrence. The prototype uses FastAPI, FFmpeg, Gemini, SQLite, browser recording and speech synthesis, and Docker Compose. [Product specification](PRODUCT.md) · [README](README.md)

## 2. Human and Codex contributions

| Contributor | Evidence of contribution |
| --- | --- |
| Project owner | Defined the target learners, primary demo languages, milestone scope, privacy requirements, and acceptance criteria. Supplied a real microphone example, reported silent playback on Omarchy, and compared browser voice availability and audible playback on Windows and Omarchy. Established the canonical checkout and directed Codex to leave system Docker permissions alone. |
| Codex | Audited the foundation, implemented the scoped M1–M5 changes recorded in the conversation, added and ran tests, investigated failures, and updated project documentation. It also built the M5 screens, generated the Home illustration with the built-in image tool, and captured browser screenshots with isolated fixtures. |
| Attribution boundary | The repository records commits under `pranaytiwariii`. Commit metadata establishes what landed. Session messages establish which implementation work Codex performed. The initial scaffold and Oracle provisioning commit are included as repository evidence without assigning their implementation to Codex. |

Sources reviewed include the local Git history, the connected GitHub repository, [README](README.md), [TASKS](TASKS.md), [PROJECT_STATUS](PROJECT_STATUS.md), and the conversation visible in this session. The prompt excerpts below are verbatim selections from that conversation. No separate conversation export or original M0 scaffold prompt was available.

## 3. Milestones, actual prompts, and resulting changes

| Milestone | Actual owner prompt excerpt or available direction | Implementation evidence |
| --- | --- | --- |
| M0 · Foundation | Original prompt unavailable. The retained project instructions specify FastAPI, Docker Compose, and a home screen that works without credentials. | Base application and Compose scaffold [`625d278`](https://github.com/pranaytiwariii/Vani-Mitra/commit/625d278). Product scope and agent workflow [`0fd729e`](https://github.com/pranaytiwariii/Vani-Mitra/commit/0fd729e). The later audit documented configuration and verification limits. |
| M1 · Voice pipeline | “Complete browser microphone recording, audio upload, Gemini analysis, verbatim transcription and validated structured responses.” | Consent-gated recording, timer, bounded uploads, FFmpeg conversion, in-memory Gemini audio analysis, strict response validation, and sanitized errors. [`4de6605`](https://github.com/pranaytiwariii/Vani-Mitra/commit/4de6605) |
| M2 · Coaching and playback | “Transform the existing verbatim transcription into actionable, personalised language feedback.” Follow-up: “Automatically fall back to Gemini TTS when no suitable browser voice exists or browser playback fails.” | The original transcript stays separate from corrections. Controlled pattern IDs and individual mistake cards support multiple errors. Playback gained browser voice matching, diagnostics, cached audio and automatic Gemini fallback when enabled. [`622b612`](https://github.com/pranaytiwariii/Vani-Mitra/commit/622b612) |
| M3 · Learning memory | “Validate that supporting expressions occur in the original transcript.” “Optional suggestions must never create learning patterns, increase mistake counts or reset mastery progress.” | Anonymous opt-in profiles, deletion, server-generated sessions, replay protection, grounded and deduplicated spontaneous evidence, and deterministic mastery and recurrence. Naturalness suggestions are rendered separately. The existing analysis call receives at most five relevant historical pattern IDs. [`655bf7d`](https://github.com/pranaytiwariii/Vani-Mitra/commit/655bf7d) |
| M4 · Guided Practice | “Use actual learning patterns stored in SQLite.” “Accept grammatically valid alternative answers.” | Ranked recommendations, three Gemini-generated exercise types, verbatim evaluation, isolated practice history, and idempotent retries. A successful practice attempt can mark an Identified pattern Practised. Practice cannot advance spontaneous mastery. [`a4be72e`](https://github.com/pranaytiwariii/Vani-Mitra/commit/a4be72e) |
| M5 · Product experience | “Preserve the learner's current session when navigating safely between screens.” “Do not display a fabricated live waveform as actual microphone input.” | Seven responsive screens, local language preferences, actual Web Audio microphone activity, cancel and preview controls, separate feedback and progress views, and a browser regression harness. Backend APIs, SQLite schema and mastery rules stayed unchanged during the UI work. [`09c20ff`](https://github.com/pranaytiwariii/Vani-Mitra/commit/09c20ff) · [Screenshot gallery](docs/screenshots/README.md) |

## 4. Bugs investigated and resolved

| Finding | Codex action and verification |
| --- | --- |
| Gemini returned schema-valid output that incorrectly claimed speech on synthetic digital silence. | Added a decoded-silence check before the provider request and regression coverage. The check applies to all-zero decoded audio. [M1 verification](PROJECT_STATUS.md#m1-verification) · [Voice tests](tests/test_voice.py) |
| Omarchy playback was silent. The original implementation sampled voices only at click time and lacked start-event tracking. Windows exposed a usable remote Hindi voice that the local-only filter would reject. | Added asynchronous voice detection, pause recovery, playback events and timeouts, local and remote language matching, and automatic Gemini WAV fallback. Headless Chromium verified fallback and replay. The updated app still needs audible testing on the physical devices. [Playback incident](PROJECT_STATUS.md#playback-incident-on-omarchy) · [Playback tests](tests/test_playback.js) |
| Mobile bottom navigation crowded the onboarding Continue button in screenshot review. | Hid the main navigation on onboarding and recaptured the mobile view. [Onboarding screenshot](docs/screenshots/onboarding-mobile.png) |

## 5. Testing and verification

- **Recorded automated baseline.** M5 reported 29 Python tests, four JavaScript playback tests, and a passing headless Chromium regression. The Python suite covers upload validation, structured provider errors, learner isolation, mastery transitions, practice outcomes and replay protection. Chromium exercised synthetic microphone input, previews, navigation, preferences, feedback, practice and progress at 360, 390, 768 and 1440 px. It also checked keyboard focus, dropdown contrast, reduced motion and startup without credentials. Screenshots used temporary fixture data. [Milestone test log](TASKS.md) · [Browser harness](tests/browser_m5.py)
- **Recorded live Gemini checks.** A public English speech sample matched the expected transcript and returned Hindi feedback. A short Hindi TTS request returned a valid mono 24 kHz WAV. Two synthetic English clips moved the past-tense and preposition patterns to Improving. A separate synthetic English practice answer received a correct evaluation after Hindi instructions, with spontaneous evidence unchanged. [Project status](PROJECT_STATUS.md)
- **Evidence-pack rerun.** Four playback tests passed and Compose configuration parsed with `--env-file /dev/null`. The audit environment's system Python lacked FastAPI, so the 29-test Python and Chromium results above are the recorded milestone runs. The Docker socket denied access during this audit. [Playback test entry point](tests/test_playback.js) · [Reproduction commands](README.md#ui-verification)

## 6. Owner feedback and manual validation

- The owner reported speaking “Yesterday I go college.” The app returned “Yesterday, I go college.” This demonstrated that the recording path preserved the grammatical errors. The feedback at that stage addressed clarity and encouragement, which prompted the M2 coaching work.
- The owner reported seven SpeechSynthesis voices in Windows Chrome and audible Hindi and English playback from the browser console. The available Hindi voice was `Google हिन्दी`, locale `hi-IN`, with `localService: false`. Omarchy Chromium returned zero voices. This informed the requirement for remote browser voices and automatic fallback. Console playback is evidence of voice availability on that device. The updated in-app playback still needs a separate physical check.
- The owner reported initial Docker startup and a working health endpoint in the normal terminal. Later Codex runs could validate Compose configuration and local application behavior, while container startup and restart were blocked by the agent environment's Docker socket access. [Foundation and playback records](PROJECT_STATUS.md)

## 7. Deployment and reproduction

Run locally from the repository root with Docker Compose. For a keyless check, use a fresh checkout with no `.env` and no exported Gemini variables. To enable analysis, configure the server-side `GEMINI_API_KEY` using [`.env.example`](.env.example). Set `GEMINI_TTS_ENABLED=true` to enable the cloud fallback.

```sh
docker compose up --build -d
curl --fail http://localhost:8000/health
curl --fail http://localhost:8000/api/practice/recommendations
```

Open `http://localhost:8000`. Compose builds a Python 3.12 image with FFmpeg and bind-mounts `./data` into `/data` for SQLite. The project status documents an isolated container restart and persistence check. [Dockerfile](Dockerfile) · [Compose configuration](docker-compose.yml) · [Isolated verification procedure](PROJECT_STATUS.md#docker-verification-in-the-normal-terminal)

**Cloud evidence.** Commit [`a78ff82`](https://github.com/pranaytiwariii/Vani-Mitra/commit/a78ff82) added an Oracle provisioning retry workflow. The GitHub connector returned two completed scheduled runs for the reviewed application commit, both marked failed. No successful cloud deployment or working public HTTPS endpoint was verified. [Provisioning workflow](.github/workflows/oracle-retry.yml) · [Run 4](https://github.com/pranaytiwariii/Vani-Mitra/actions/runs/46331290981) · [Run 5](https://github.com/pranaytiwariii/Vani-Mitra/actions/runs/46394421046)

## 8. Limitations and evidence to supply

- **Physical demo validation.** Add a dated recording or checklist showing the current UI with a real microphone and audible feedback on the demo device, intentional Hinglish, acceptable regional English, and the full speaking → practice → spontaneous progress loop. Include a screen-reader check if performed.
- **Deployment proof.** Add a clean-clone Docker run and restart log showing SQLite persistence, plus the public HTTPS URL and a successful deployment record if hosted. The source repository is visible to the connected GitHub account. Judge access to it was not checked.
- **Submission artifacts.** Add the final demo video, pitch deck, and any contest-required share links. Add earlier Codex conversation excerpts or an export if you want to document the scaffold or provisioning work. Keep credentials and private learner audio out of shared evidence.
- **Future product work.** Voice commands and submission preparation remain open in the repository checklist. Marathi is secondary and Tamil is roadmap work. Browser voices and Gemini availability vary, noisy or unclear speech can require a retry, and the prototype provides grammatical coaching without validated phoneme-level scoring. [Remaining tasks](TASKS.md) · [Project boundaries](PROJECT_STATUS.md#current-boundaries)
