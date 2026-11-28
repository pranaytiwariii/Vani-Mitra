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
If a matching local system voice is unavailable, the text remains readable
and the app shows a playback message.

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
  unset GEMINI_API_KEY GEMINI_MODEL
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
app has no authentication. Learning memory, practice, and
data deletion belong to later milestones.
