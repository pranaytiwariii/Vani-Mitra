# VoiceMitra project status

The canonical checkout is `~/Projects/vaani-coach`, moved from
`~/Downloads/vaani-coach`. Docker works in the developer's normal terminal,
and the developer belongs to the Docker group. The agent terminal received
permission denied from `/var/run/docker.sock`. Docker permissions were left
as configured.

## M0 foundation

The audit of `0fd729e` verified the ignored dotenv and SQLite files,
placeholder credentials, correctly resolved Compose settings with no
dotenv, and a synthetic SQLite row surviving two host Python processes.
The developer previously reported successful Docker startup and a health
response from the normal terminal. The agent could not verify container
startup without credentials or persistence across a container restart.

## M1 voice pipeline

The existing FastAPI app still serves the static home screen and health
endpoint. The browser asks for explicit consent, captures only audio with
MediaRecorder, shows a recording indicator and timer, then releases the
microphone and uploads the recording on stop. Native, target, and feedback
are independent settings. The primary setup is Hindi, English, Hindi.

`POST /api/analyze` accepts a raw WebM, Ogg, MP4, or WAV audio body and the
`native`, `target`, and `feedback` query parameters. Uploads are limited
to 8 MiB and 60 decoded seconds. FFmpeg validates the audio and converts
it in memory to mono 16 kHz PCM WAV. Gemini receives the audio inline and
returns JSON with `transcript`, `feedback`, and `speech_detected`.
Pydantic validates the result before it reaches the browser. The prompt
asks Gemini to preserve errors, fillers, repetitions and code-switching,
and to mark unclear words. M1 feedback describes recording clarity.
Audio, transcripts and feedback are processed without saving them to SQLite.
The existing database schema and health response are preserved.

## M1 verification

- All seven local ASGI integration tests passed with real FFmpeg and
  simulated Gemini responses. They cover upload, conversion, language settings, transcript
  preservation, missing credentials, invalid audio and provider failures.
  They also exercise startup and the main screen with the key unset.
- Headless Chromium passed the fake-microphone test for consent, capture,
  visible elapsed time, stop, upload and result rendering.
- The live analysis endpoint transcribed the expected words from Google's
  public English speech sample and returned Hindi feedback.
  [Google Cloud sample documentation](https://docs.cloud.google.com/speech-to-text/docs/v1/transcribe-api).
- A live Gemini call with synthetic digital silence returned a result that
  passed the response schema but incorrectly claimed speech. The pipeline
  now rejects all-zero decoded audio before making a provider call.
- The developer reported a successful real microphone recording. Spoken
  “Yesterday I go college” returned “Yesterday, I go college.” The transcript
  preserved both errors.
- Intentional Hinglish still needs a live microphone check.

## M2 language analysis and spoken feedback

The same `POST /api/analyze` route makes one Gemini request for verbatim
transcription and language analysis. It retains `transcript`,
`speech_detected` and `feedback`, with `feedback` now carrying overall
communication feedback. The added fields are `transcript_reliable`,
`corrected_sentence` and `mistakes`. Each mistake carries a controlled
`pattern_id`, original and corrected expressions, a feedback-language
explanation and a target-language example. Pydantic rejects invalid IDs,
expressions absent from their respective sentences, and assessments attached
to unreliable speech. The prompt preserves intentional language switches
and acceptable regional usage.

The browser displays the original transcript, correction and individual
mistake cards. SpeechSynthesis reads corrections in the recorded target
language and feedback and explanations in the recorded feedback language.
Repeat and slow repeat reuse the selected text and cancel any active playback.
The app prefers compatible browser voices and can fall back automatically
to Gemini audio.

Ten ASGI tests passed with real FFmpeg and simulated provider responses.
Headless Chromium passed fake microphone capture, mistake card rendering,
voice selection, normal and slow repeat, playback cancellation, and missing
voice handling using simulated system voices. The new schema also passed a
live Gemini check on a public English speech sample. The transcript matched
the known words and the result contained Hindi feedback and no mistakes.

The real M2 microphone check still needs to confirm both mistakes and their
Hindi explanations, clean Hinglish and regional English, and retry behavior
with unclear audio. Verify audible Hindi and English playback on the demo
device. Use the recordings in [README.md](README.md). The single-request
design is in use pending those fidelity checks.

### Playback incident on Omarchy

The developer reported silence from **Listen to feedback** and **Listen to
explanation**. The old code sampled the voice list only at click time, skipped
paused-state recovery, and lacked a start event or watchdog. These were
application gaps. Headless Chromium exposed zero voices in this environment,
although eSpeak NG listed a Hindi voice. The developer confirmed that Omarchy Chromium reports zero voices. Windows
Chrome exposes seven voices and played Hindi and English via the browser
console. Its Hindi voice, Google हिन्दी, is remote (hi-IN).

Playback listens for `voiceschanged`, selects browser voices by exact locale
or base language, and prefers a local voice only when equally suitable. It
resumes paused synthesis and cancels the prior
utterance, audio player or in-flight fetch before replacing it. Diagnostics
show available voices, browser queue and pause state, the selected voice,
and errors. Browser events drive the Preparing, Speaking, Completed and
Failed states, with timeouts for missing start and finish events.

`POST /api/tts` uses the same server key and returns validated WAV audio for the
browser player when `GEMINI_TTS_ENABLED=true`. The browser requests the
fallback automatically on missing or failed browser speech. Up to eight
clips are cached in memory for the current recording. Gemini 3.8 Flash-Lite TTS and 3.8 Flash TTS both support
English, Hindi and Marathi. The Lite model is the lower-cost read-aloud choice.
Google lists a standard free tier with project-specific quota and paid standard
rates of $0.50 per million input text tokens and $6 per million output audio
tokens through December 31, 2026. From January 1, 2027 those rates are $1 and
$12. The project's exact RPM, TPM and RPD limits are available in Google AI
Studio and were not measured by the smoke test.
[Supported languages](https://ai.google.dev/gemini-api/docs/speech-generation#languages) ·
[Pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.8-flash-lite-tts) ·
[Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

A live request using the configured Gemini key returned valid, nonempty
mono 24 kHz WAV for a short Hindi test sentence. All 13 integration tests
passed, including fallback configuration with no key, WAV validation, and
provider quota errors. Headless Chromium verified late voice loading, pause
recovery, speech events, cancellation, and manual recovery from blocked
autoplay. It played the generated WAV and reused it for slow replay. Verify audibility from the interactive browser on the
Omarchy laptop. M3 remains unstarted.

The follow-up passed four playback regression tests covering remote Hindi,
local English, zero voices and browser errors. Headless Chromium verified
automatic WAV fallback and replay with one synthesis request. The updated
app still needs an audible playback check on both desktop browsers.

## M3 adaptive learning memory

Learning memory is opt-in. The browser identifies the anonymous learner with
a random HttpOnly, SameSite cookie. SQLite stores a hash of the token. An
enabled client associates each upload with a server-generated session ID.
SQLite transactions prevent duplicate sessions or replays of the same decoded
audio for the same learner and target language. Disabling memory invalidates
open sessions and leaves saved progress available for viewing or deletion.

The existing Gemini analysis can include up to five recent, non-mastered
pattern IDs for the selected target language. It returns prospective correct
uses in the same call. The backend accepts only confident, grounded evidence
with distinct, non-overlapping expressions. At least five distinct correct
uses across three spontaneous sessions are required for mastery. A genuine
recurrence clears the current evidence and returns the pattern to recurring.
Optional naturalness suggestions and practice sessions are kept outside the
spontaneous counters. No full transcript or raw audio is stored in SQLite.

The test suite covers persistence, the five-use and three-session threshold,
recurrence, evidence filtering, repeat uploads, learner isolation, opt-out,
and deletion. Headless Chromium verified those browser controls with fake
microphone audio and a simulated Gemini response. A live Gemini smoke test
with two locally synthesized English clips identified past-tense and
preposition mistakes, then recorded grounded evidence and moved both
patterns to Improving. The live test used Hindi feedback and a temporary
database. A provider response that fails local validation returns HTTP
502 and leaves learning progress unchanged. M4 remains unstarted.

## M4 personalised verbal practice

Guided Practice ranks actual saved patterns for the currently selected target
language and shows a recommendation reason. Learners can choose a saved
pattern manually and generate a listen-and-repeat, rule application, or
open-ended response exercise. Browser playback and microphone capture use
the existing voice paths. The app cancels playback before opening the mic
and keeps Guided Practice submissions separate from Everyday Conversation.

The idempotent SQLite migration adds `practice_exercises` and
`practice_attempts`. Both use server-generated IDs. Generation retries
reuse the original exercise by request key. Answer retries are deduplicated
by exercise and decoded audio digest. Completed attempts retain the verbatim
answer and structured evaluation. Foreign keys cascade on profile deletion.
The server verifies the anonymous owner, active memory revision and recording
consent. Successful practice can move Identified to Practised. Practice
cannot create spontaneous evidence or recurrence or change mastery.

Live Gemini generated a Hindi listen-and-repeat exercise and returned a
correct, grounded evaluation for synthetic English speech. The isolated
SQLite database retained the attempt, and the Recurring state and zero
spontaneous evidence were unchanged. Headless Chromium with a fake
microphone and simulated Gemini verified Everyday Conversation, selection
from progress, exercise generation, spoken instructions and feedback,
playback cancellation before capture, and the displayed success count.
All 29 Python tests and four playback tests passed. The demo laptop still
needs a real microphone and audible playback check. M5 and M6 remain unstarted.

## M5 application experience

The existing single-page frontend now presents Onboarding, Home, Everyday
Speaking, Analysis and Feedback, Guided Practice, Learning Progress, and
Settings. `app/static/app.js` handles hash navigation and browser-local language
preferences. `index.html` and `styles.css` provide responsive navigation,
the light and dark themes, focus indicators, and reduced-motion styling.
The generated Home illustration is documented with the
[screenshot index](docs/screenshots/README.md).

The recording and practice scripts share consent, microphone capture, a
Web Audio analyser, cancellation and in-memory audio previews. The app
blocks navigation during capture and preserves staged previews when
switching screens. Feedback distinguishes optional wording from actual
mistakes and displays stored recurrence information. Home and Progress
read the existing memory and recommendation APIs. The backend, API
contracts, SQLite schema and mastery logic were unchanged.

Verification passed for the 29 Python tests, four playback tests, and the
headless Chromium regression in `tests/browser_m5.py`. Chromium verified
screen navigation, local preference persistence, microphone activity and
preview audio, cancellation, feedback, Guided Practice, progress, and a
simulated provider rate limit. It checked 360, 390, 768 and 1440 px layouts,
keyboard focus, dropdown contrast in both themes, reduced motion, and
startup without credentials. The screenshot fixtures use isolated
synthetic data. Actual device audio, assistive technology and Docker
container startup remain to be checked. M6 and M7 remain unstarted.

## Docker verification in the normal terminal

Run the full stack from the canonical checkout.

```sh
cd ~/Projects/vaani-coach
docker compose up --build
```

Use an isolated checkout copy for the missing-dotenv and persistence
checks. This keeps the existing database and credentials out of the test.

```sh
cd ~/Projects/vaani-coach
check_dir=$(mktemp -d)
cp -R app "$check_dir/"
cp Dockerfile requirements.txt .dockerignore "$check_dir/"
mkdir "$check_dir/data"
sed 's/"8000:8000"/"127.0.0.1:18000:8000"/' docker-compose.yml > "$check_dir/docker-compose.yml"
(
  set -eu
  cd "$check_dir"
  unset GEMINI_API_KEY GEMINI_MODEL GEMINI_TTS_ENABLED
  docker compose up --build -d
  curl --retry 10 --retry-connrefused --retry-delay 1 --fail http://localhost:18000/health
  curl --fail --silent http://localhost:18000/ | grep -F 'Start recording'
  docker compose exec -T app python -c "import sqlite3; db=sqlite3.connect('/data/app.db'); db.execute(\"INSERT INTO mistakes (pattern_tag) VALUES ('m0-persistence-check')\"); db.commit()"
  docker compose restart app
  curl --retry 10 --retry-connrefused --retry-delay 1 --fail http://localhost:18000/health
  docker compose exec -T app python -c "import sqlite3; db=sqlite3.connect('/data/app.db'); assert db.execute(\"SELECT count(*) FROM mistakes WHERE pattern_tag='m0-persistence-check'\").fetchone() == (1,)"
  docker compose down
)
```

Expect health to report `gemini_key_set: false` and `db: true`, the home
screen to load, and the synthetic row to survive a container restart.
Container startup and restart checks remain pending in the agent environment.

## Current boundaries

Compose runs one service with FFmpeg in the image and bind-mounts
`./data` into `/data`. The app uses a server-side Gemini key and defaults
to `gemini-3.1-flash-lite`. Compose publishes port 8000, and the current
app has no account authentication. The Guided Practice API uses the anonymous learner cookie.
