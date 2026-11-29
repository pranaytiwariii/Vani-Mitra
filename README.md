# VoiceMitra

Voice-first language coach for Indian learners.

## Run

```sh
cd ~/Projects/vaani-coach
docker compose up --build
```

Open http://localhost:8000. The home screen and http://localhost:8000/health work
without a key or a local `.env` file. To enable analysis, copy `.env.example`
to `.env` if needed, set `GEMINI_API_KEY`, and run the Compose command again.
Set `GEMINI_MODEL` to override the default model, `gemini-3.1-flash-lite`.

## Use VoiceMitra

On first visit, choose the native, target and feedback languages in onboarding.
The defaults are Hindi, English and Hindi. The browser remembers the choices.
Learning memory is off by default. Turn it on during onboarding or in Settings
to save progress on the server under the current anonymous browser profile.

- **Home** shows the speaking and practice shortcuts and progress for the
  selected target language.
- **Speak** opens Everyday Speaking. Consent, start recording, then stop to
  review. Preview or discard the clip before sending it for analysis. Use
  **Cancel recording** to discard an active take without uploading.
- **Feedback** opens after a successful submission and is also available
  through **View your last feedback** on the speaking screen. The original
  transcript, corrections, mistakes and optional suggestions have separate
  sections.
- **Practice** uses your saved patterns. Select a pattern, listen to the exercise,
  review your recorded response and submit it for evaluation.
- **Progress** shows practice success and spontaneous mastery evidence separately.
  Select a pattern to practise it. Practice success counts are available while
  memory is enabled.
- **Settings** contains the language preferences, memory pause and deletion
  controls, and expandable playback and service diagnostics.

Navigation keeps the current results, exercise and unsent previews for this
visit. Finish or cancel an active recording before switching screens.
Unsent audio stays in browser memory. Reloading discards transient recordings
and feedback.

### UI verification

From the project directory, install the existing Python requirements, then run
the tests below with Node, Chromium and FFmpeg on PATH.

```sh
python -m unittest discover -s tests -v
node tests/test_playback.js
PYTHONPATH=.:tests python tests/browser_m5.py docs/screenshots
```

The Chromium test runs with an isolated database and synthetic inputs. It
checks mobile widths of 360 and 390 px, tablet at 768 px, desktop at 1440 px,
keyboard focus, dropdown contrast, reduced motion, and the recording and
practice flows. The screenshots are available in the
[M5 screenshot index](docs/screenshots/README.md).

## Verify M2 with a microphone

1. Open the app on localhost. Select Hindi as native, English as target and
   Hindi as feedback. Tick the consent checkbox, allow microphone access,
   and check that the recording timer is visible.
2. Say “Yesterday I go college.” The original transcript should keep the
   spoken words. After stopping, select **Get feedback**. Expect “Yesterday, I went to college” as the correction,
   separate cards for past tense and preposition usage, and Hindi explanations.
   Listen to a card and the corrected sentence. Try **Repeat** and **Repeat
   slowly**. Playback uses a matching Hindi or English browser voice when available.
3. Say “Yesterday I went to college.” Expect positive feedback and no mistake
   cards. Then say “I was late, लेकिन मैंने काम पूरा किया, and then I went home.”
   Check that both languages remain in the transcript and the switches are
   accepted. Try an unclear recording and check that the app asks you to retry
   and hides corrections and cards.
4. To verify invalid audio rejection with a key configured, run

   ```sh
   curl -i -H 'Content-Type: audio/webm' --data-binary 'invalid audio' \
     http://localhost:8000/api/analyze
   ```

   Expect HTTP 422. A missing server key returns HTTP 503.

For automated tests, install the Python requirements in a virtual environment,
ensure FFmpeg is on PATH, and run `python -m unittest discover -s tests -v`.
The tests use synthetic audio and simulated Gemini replies. Run browser playback regression tests with `node --test tests/test_playback.js`.

## Troubleshoot spoken feedback

Open **Playback diagnostics** to see which voices the browser exposes, the
selected voice, whether browser speech is paused, and the last playback error.
After clicking **Listen**, the status moves through **Preparing**, **Speaking**,
and **Completed**, or shows **Failed** with the cause. **Completed** means the
browser reported an end event. Verify audibility on the device.

Playback tries the browser first. It supports both local and remote voices,
prefers an exact locale over a compatible variant, and chooses a local voice
when the locale match is equally good. Diagnostics identify the voice,
provider, and whether the voice is local or remote. Remote voices may send
the selected text to the browser's speech provider.

If no compatible voice is available or browser speech fails, the app
automatically requests Gemini audio when `GEMINI_TTS_ENABLED=true` and
`GEMINI_API_KEY` are set in `.env`. Rebuild with
`docker compose up --build -d` after editing the configuration. Keep the
enabled endpoint on a trusted local instance. If autoplay is blocked, press
Play on the audio player. Repeats and repeated selections can reuse up to
eight generated clips in memory for the current recording.

The opt-in sends the selected text to Gemini 3.8 Flash-Lite TTS. Google lists
English, Hindi and Marathi for the model. The published standard free tier is
quota-limited. Paid standard rates are $0.50 per million input text tokens and
$6 per million audio output tokens through December 31, 2026, rising to $1
and $12 on January 1, 2027. Check active project limits in Google AI Studio.
[Supported languages](https://ai.google.dev/gemini-api/docs/speech-generation#languages) ·
[Pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.8-flash-lite-tts) ·
[Active quota](https://aistudio.google.com/rate-limit)

## Analysis response

`POST /api/analyze` accepts raw audio and the same optional `native`,
`target` and `feedback` query parameters. The response retains
`transcript`, `speech_detected` and `feedback`. The latter now provides
overall communication feedback in the selected feedback language.
M2 adds `transcript_reliable`, `corrected_sentence` and `mistakes`.
A mistake contains `pattern_id`, `original_expression`,
`corrected_expression`, `explanation` and `additional_example`.
The stable IDs are defined by `PatternID` in `app/voice.py`.
Optional wording improvements appear in `naturalness_suggestions` and in a
separate section of the page. They carry no learning pattern ID.

Correct sentences and unreliable recordings return `corrected_sentence: null`
and an empty mistake list. Unreliable recordings can still show the audible
portion of the original transcript and ask the learner to try again. Gemini
transcribes and analyses the recording in one request. Transcript fidelity
and language judgments need real-recording checks, including Hinglish and
regional English.

## M3 learning memory

Open **Learning memory** and enable **Enable personalised learning memory**
to track spontaneous recordings. The app uses an anonymous browser token.
Disabling memory pauses new tracking and leaves previous progress available
for viewing or deletion. **Delete learning data** removes the associated
profile, history, and evidence. Grammar analysis works with memory disabled.

The current mastery streak requires five distinct, confidently correct
expressions from at least three spontaneous sessions. Evidence must occur in
the original transcript. Recurrence resets the streak. Optional wording
suggestions and guided practice cannot change spontaneous mastery. The
database can distinguish practice sessions, and the app currently offers
spontaneous recording only.

The browser obtains a server-generated ID from `POST /api/memory/sessions`
and sends it as `X-Learning-Session` on `POST /api/analyze`. Duplicate or
unavailable sessions return HTTP 409 before sending another Gemini request.
`GET /api/memory` returns progress and recent session metadata,
`PUT /api/memory` sets the preference and `DELETE /api/memory` deletes the
cookie's profile. The analysis request may include up to five previously
observed pattern IDs for the selected target language. It sends no previous
transcripts or stored examples.

## M4 personalised verbal practice

1. Enable **Personalised learning memory**, consent to recording, and use
   **Everyday Conversation** with Hindi native and feedback settings and
   English as the target. Say “Yesterday I go college.” Repeat the mistake
   in a separate recording if you want to verify the Recurring recommendation.
2. In **Guided Practice**, select the recommended pattern or click **Practice**
   next to a pattern in Learning memory. Choose **Listen and repeat**,
   **Apply the rule**, or **Guided verbal response**. Generate an exercise,
   listen to the instructions or example, and try **Repeat slowly**.
3. Record a relevant English answer, then select **Submit answer**. Check the verbatim transcript, outcome,
   Hindi explanation, and optional correction. Compare a valid alternative,
   a partly correct answer, an incorrect answer, and an off-topic answer.
   A quiet or unclear recording should ask for a clearer take.
4. Retry the same exercise, then generate another one. Verify that a correct
   attempt increments the success count and that spontaneous evidence remains
   unchanged. Disable memory to stop new practice. **Delete learning data**
   removes saved exercises and practice history as well as M3 progress.

Recommendations rank Recurring, Identified, Practised, then Improving for the
selected target language. Ties consider unsatisfactory attempts, recurrence,
last observation, and mistake frequency. Mastered patterns are available for
manual selection. A correct response can move Identified to Practised.
Guided answers leave Improving, Mastered and spontaneous recurrence unchanged.

### Practice API

| Method and path | Request and response |
| --- | --- |
| `GET /api/practice/recommendations?target=English` | Returns the anonymous browser profile's saved patterns, recommended reason, and practice counts. |
| `POST /api/practice/exercises` | JSON with `pattern_id`, `exercise_type`, `native`, `target`, and `feedback`, plus an `Idempotency-Key` UUID header. Returns a server-generated `exercise_id`, settings, instructions, prompt, objective, criteria, and optional example. |
| `POST /api/practice/exercises/{exercise_id}/attempts` | Raw audio in the same formats as Everyday Conversation and `X-Recording-Consent: true`. Returns the original transcript, reliability, outcome, correctness flag, supporting expression, explanation, optional correction, and feedback. |
| `GET /api/practice/history` | Returns up to 30 recent completed attempts for the current browser profile, with attempt and exercise IDs, pattern, target, type, evaluation, and timestamp. |

Evaluation outcomes are `correct`, `partially_correct`, `incorrect`, and
`insufficient_evidence`. A successful alternative must answer the exercise
and demonstrate the selected rule. The server validates the outcome and checks
that evidence occurs in the original transcript. It skips Gemini evaluation
for decoded digital silence. Exercise-generation retries with the same key
reuse the result. Resending the same decoded audio to an exercise reuses its
completed evaluation. Duplicate requests still in progress return HTTP 409.

SQLite adds `practice_exercises` and `practice_attempts` on startup using
idempotent migrations. The data is linked to the anonymous learner, with
deletion cascading to exercises and attempts. Practice retains the answer
transcript and structured evaluation when memory is enabled and recording was
consented to. Raw audio is processed in memory. A new exercise uses one Gemini
request and sees only the selected rule, language settings, and up to five
recent generated prompts or model sentences for that pattern. Each new,
audible answer uses one evaluation request.

### Docker verification

```sh
cd ~/Projects/vaani-coach
docker compose up --build -d
curl --fail http://localhost:8000/health
curl --fail http://localhost:8000/api/practice/recommendations
```

The recommendation endpoint returns an empty list for a fresh browser profile.
Use the isolated startup and persistence commands in
[PROJECT_STATUS.md](PROJECT_STATUS.md) to verify a run without credentials and
avoid changing your existing database. With a key configured, complete the
microphone checklist above. Browser and Gemini behavior can vary on unclear
audio, so verify real microphone input and audible playback on the demo device.

## Data

Record your voice only. Stopping a recording sends it to the backend and then
to Gemini for transcription and language feedback. The app processes
audio in memory. SQLite lives at `./data/app.db` (mounted at `/data`), and
opt-in memory stores pattern counters, selected expressions, deduplicated
evidence, and session metadata. Everyday Conversation keeps only selected
expressions. Guided Practice stores the answer transcript and evaluation.
Neither flow stores raw recordings.
