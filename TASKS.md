
# VoiceMitra — Development Tasks

Primary development and demo use Hindi as the native and feedback languages
and English as the target language. Marathi is secondary support. Tamil is
part of the future multilingual roadmap. Use Hindi and English for all
initial manual testing and demonstrations.

## P0 — Required functionality

### M0: Foundation and repository audit
- [x] Initial Docker startup reported successful
- [x] Initial health endpoint reported successful
- [x] Inspect existing codebase
- [ ] Verify SQLite persistence
- [ ] Verify startup without API keys
- [x] Verify .gitignore and .env.example
- [x] Document existing architecture

### M1: Voice pipeline
- [x] Browser microphone recording
- [x] Recording timer and visible indicator
- [x] Upload audio to backend
- [x] Convert audio using FFmpeg
- [x] Gemini audio analysis
- [x] Verbatim transcription
- [x] Structured Pydantic response validation
- [x] Keep native, target and feedback languages independently configurable
- [x] Test actual English speech with Hindi feedback
- [ ] Test intentional Hinglish code-switching
- [x] Handle invalid audio and API failures

### M2: Language analysis and feedback
- [ ] Grammar mistake detection
- [x] Stable linguistic pattern identifiers
- [x] Original and corrected expressions
- [ ] Explanations in the configured feedback language, validated in Hindi
- [ ] Spoken feedback
- [x] Repeat correction
- [x] Handle uncertain transcription
- [ ] Respect Indian English accents and intentional Hinglish code-switching
- [ ] Distinguish grammar errors from acceptable regional linguistic variations

### M3: Adaptive learning memory
- [x] Persistent learner profile
- [x] Session history
- [x] Track linguistic patterns
- [x] Detect recurring mistakes
- [x] Separate practice and spontaneous attempts
- [x] Implement learning state transitions
- [x] Implement mastery criteria
- [x] Reactivate mastered patterns on recurrence
- [x] Unit tests for memory transitions

### M4: Personalised practice
- [x] Select recurring learning pattern
- [x] Generate relevant exercise
- [x] Speak exercise instructions in the configured feedback language
- [x] Record learner response
- [x] Evaluate answer
- [x] Save practice results
- [x] Generate a different example

## P1 — Experience and presentation

### M5: Application interface
- [x] Onboarding
- [x] Home with learning mode selection
- [x] Listening screen
- [x] Feedback and practice screen
- [x] Progress dashboard
- [x] Mobile responsiveness
- [x] Loading and error states
- [x] Consent and deletion controls

### M6: Voice commands
- [ ] Voice-based onboarding
- [ ] Start and stop listening
- [ ] Repeat correction
- [ ] Explain in the configured feedback language, including “Explain in Hindi” for the primary demo
- [ ] Generate another exercise

## P0 — Submission readiness

### M7: Final validation
- [ ] Test clean GitHub clone
- [ ] Test Docker startup without .env
- [ ] Test with real API key locally
- [ ] Verify database persistence
- [ ] Test with real users
- [ ] Validate the Hindi-to-English demo with Hindi feedback
- [ ] Document limitations
- [ ] Complete README
- [ ] Publish GitHub repository
- [ ] Record YouTube demo under 3 minutes
- [ ] Prepare pitch deck PDF

## P2 — Optional improvements
- [ ] Public HTTPS deployment
- [ ] Secondary Marathi support
- [ ] Future Tamil support and additional language pairs
- [ ] Experimental pronunciation feedback
- [ ] Improved text-to-speech

## Progress log

Update after every implementation task.
Record actual test results and remaining blockers.

### 2026-11-28 — M0 audit

- Reviewed the complete tracked source and documented the architecture, HTTP surface and gaps in [PROJECT_STATUS.md](PROJECT_STATUS.md).
- Verified that the Gemini example uses a placeholder and that Git ignores the local dotenv and SQLite files.
- Verified that Compose resolves with no dotenv or key and maps the isolated data directory to `/data`. A synthetic SQLite row survived initialization in two separate Python processes. The isolated Compose startup attempt was blocked by denied Docker socket access even outside the filesystem sandbox, so application startup without credentials and persistence across a container restart remain unchecked.
- Verified frontend health, missing-key and fetch-failure behavior with stubbed browser APIs. Verified standalone host FFmpeg conversion with synthetic WebM audio. The recording, upload and Gemini pipeline are absent, so M1 remains unchecked.
- Updated language requirements for Hindi-to-English development and demonstration with Hindi feedback. Source review found no Tamil-to-Hindi pair assumption. This documentation change leaves milestone verification status as recorded.

### 2026-11-28 — M1 implementation

- Added consent-gated recording, a live timer, audio upload and independent
  native, target and feedback language settings to the existing home screen.
- Added bounded audio validation, in-memory FFmpeg conversion, Gemini
  analysis and strict response validation. Seven ASGI integration tests
  passed with host FFmpeg and simulated Gemini responses, including the
  missing-key home screen and sanitized provider errors.
- Compose configuration validated with no dotenv or exported Gemini
  settings. The agent's Docker socket check returned permission denied.
  The canonical checkout and manual Docker checks are documented in
  [PROJECT_STATUS.md](PROJECT_STATUS.md).
- A live Gemini call accepted the structured request but incorrectly
  reported speech for digital silence. The pipeline now rejects all-zero
  decoded audio before sending it to Gemini, with regression coverage.
- Headless Chromium passed consent, fake microphone capture, the visible
  timer, stop and upload, and transcript and Hindi feedback rendering.
- The live analysis endpoint transcribed Google's public English speech
  sample with the expected words and returned Hindi feedback.
- At the end of M1 implementation, live microphone verification of English
  mistakes and intentional Hinglish was still pending.

### 2026-11-28 — M2 implementation

- The developer's M1 microphone test preserved “Yesterday, I go college.”
  Live intentional Hinglish verification remains open.
- Added grammar analysis, controlled pattern IDs, a reliability gate, and
  mistake cards with original and corrected expressions. Kept transcription
  and analysis in one Gemini request.
- Added browser SpeechSynthesis playback in the selected languages, repeat
  and slow repeat, cancellation, and a text fallback for missing system
  voices. Updated dropdown colors in light and dark themes.
- Ten ASGI tests passed with real FFmpeg and simulated provider responses.
  Cases cover two mistakes, clean and code-switched speech, unreliable
  transcripts, and invalid provider output. Headless Chromium passed fake
  microphone capture, result rendering and playback controls with simulated
  voices. A public English speech sample passed live Gemini transcription
  and returned Hindi feedback with zero mistakes.
- The live microphone check for both grammar mistakes and Hindi explanations,
  intentional Hinglish, acceptable regional English and audible device
  playback remains pending. Compose config resolves without credentials.
  The agent could not access the Docker socket. M3 and M4 were not started.

### 2026-11-28 — M2 playback investigation

- Confirmed the old app did not wait for `voiceschanged`, resume paused
  synthesis, or verify that speech started. The test environment has an
  eSpeak NG Hindi voice, but headless Chromium exposed zero browser voices.
  The cause on the developer’s interactive Omarchy browser is still open.
- Added lifecycle states and playback diagnostics, and an opt-in Gemini WAV
  fallback using the existing server key. Thirteen integration tests passed.
  A live Gemini request returned a nonempty mono 24 kHz Hindi WAV. Compose
  configuration resolved without keys, and access to the Docker socket was denied.
- Headless Chromium verified late voice loading, pause recovery, speech
  events, cancellation, failure diagnostics, blocked-autoplay recovery, and
  replay of the generated WAV without a second synthesis request.
- Audible output and browser diagnostics still need a check on the Omarchy
  laptop. M3 remains unstarted.

### 2026-11-28 — M2 Windows and Omarchy playback follow-up

- The developer verified Hindi and English speech in the Windows Chrome
  console. Its Hindi voice is the remote Google हिन्दी (hi-IN). Omarchy
  Chromium reports zero voices.
- Added remote browser voice support, automatic Gemini fallback when
  configured, voice/provider diagnostics, and an in-memory clip cache.
- Four playback regression tests and all 13 API integration tests passed.
  Headless Chromium automatically requested fallback with zero voices and
  replayed a real WAV without a second synthesis request.
- The updated app still needs an audible playback check on Windows and
  Omarchy. M3 remains unstarted.


### 2026-11-28 — M3 adaptive learning memory

- Added an opt-in anonymous profile, server-generated sessions, per-target
  pattern tracking, progress display, and deletion. Grammar analysis remains
  available with memory disabled.
- Kept the M2 audio and TTS pathways. Naturalness suggestions display apart
  from grammar mistakes. The provider receives at most five historical
  pattern IDs and checks for correct use in the existing analysis request.
- Added coverage for distinct, transcript-grounded evidence, the mastery
  threshold, recurrence, practice isolation, opt-out, deletion, and replay
  protection. Headless Chromium verified browser opt-in, progress display,
  opt-out, and deletion with a fake microphone and simulated Gemini.
- All 19 Python tests and four browser playback regression tests passed.
  In a live Gemini smoke test with synthetic English speech, both past
  tense and preposition patterns moved from Identified to Improving.
  Compose configuration validated without credentials. Container startup
  could not be checked because the Docker socket denied access.
- M4 remains unstarted.


### 2026-11-28 — M4 personalised verbal practice

- Added recommendations from saved patterns, all three Gemini exercise
  types, a separate verbatim practice evaluation flow, and the shared
  microphone and playback controls in Guided Practice.
- Added idempotent exercise and attempt tables. All 29 Python tests and four
  playback tests passed. The tests cover
  recommendation order, alternative answers, incorrect and partial
  answers, unrelated speech, unclear audio, deduplication, ownership,
  consent, deletion, and spontaneous mastery isolation.
- Live Gemini generated Hindi instructions and evaluated synthetic English
  speech. Headless Chromium verified selection from progress, both microphone
  modes, playback cancellation, evaluation and practice counts. Real-device
  microphone and speaker verification remains pending.
- Compose configuration validated without credentials. The agent Docker
  socket denied access, so container startup and restart remain unverified.
  M5 and M6 remain unstarted.


### 2026-11-29 — M5 application experience

- Organised the existing app into seven screens with mobile bottom navigation
  and a desktop header. Added onboarding language preferences, opt-in memory,
  real progress summaries, and Settings diagnostics.
- Added cancellation, an analyser-driven microphone display, an audio preview
  and an explicit send action to the shared capture flow. Feedback shows
  stored pattern information and separates optional wording suggestions.
  The backend and mastery rules were unchanged.
- Passed all 29 Python tests and four playback tests. Chromium verified the
  flow and layout at 360, 390, 768 and 1440 px, including light and dark
  contrast, reduced motion, keyboard focus, and the missing-credentials
  state. Captured and reviewed mobile and desktop
  [screenshots](docs/screenshots/README.md) with isolated synthetic data.
- Compose configuration resolved without credentials. The agent could not
  access the Docker socket to verify container startup. Physical microphone,
  speaker and assistive-technology checks remain open. M6 and M7 were not started.
