# Vaani Coach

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

## Verify M2 with a microphone

1. Open the app on localhost. Select Hindi as native, English as target and
   Hindi as feedback. Tick the consent checkbox, allow microphone access,
   and check that the recording timer is visible.
2. Say “Yesterday I go college.” The original transcript should keep the
   spoken words. Expect “Yesterday, I went to college” as the correction,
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

Correct sentences and unreliable recordings return `corrected_sentence: null`
and an empty mistake list. Unreliable recordings can still show the audible
portion of the original transcript and ask the learner to try again. Gemini
transcribes and analyses the recording in one request. Transcript fidelity
and language judgments need real-recording checks, including Hinglish and
regional English.

## Data

Record your voice only. Stopping a recording sends it to the backend and then
to Gemini for transcription and language feedback. The app processes
audio in memory. SQLite lives at `./data/app.db` (mounted at `/data`), and
the voice pipeline does not write transcripts or feedback there.
