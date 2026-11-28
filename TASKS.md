
# VoiceMitra — Development Tasks

## P0 — Required functionality

### M0: Foundation and repository audit
- [x] Initial Docker startup reported successful
- [x] Initial health endpoint reported successful
- [ ] Inspect existing codebase
- [ ] Verify SQLite persistence
- [ ] Verify startup without API keys
- [ ] Verify .gitignore and .env.example
- [ ] Document existing architecture

### M1: Voice pipeline
- [ ] Browser microphone recording
- [ ] Recording timer and visible indicator
- [ ] Upload audio to backend
- [ ] Convert audio using FFmpeg
- [ ] Gemini audio analysis
- [ ] Verbatim transcription
- [ ] Structured Pydantic response validation
- [ ] Test actual Hindi speech
- [ ] Handle invalid audio and API failures

### M2: Language analysis and feedback
- [ ] Grammar mistake detection
- [ ] Stable linguistic pattern identifiers
- [ ] Original and corrected expressions
- [ ] Native-language explanations
- [ ] Spoken feedback
- [ ] Repeat correction
- [ ] Handle uncertain transcription
- [ ] Respect accents and code-switching

### M3: Adaptive learning memory
- [ ] Persistent learner profile
- [ ] Session history
- [ ] Track linguistic patterns
- [ ] Detect recurring mistakes
- [ ] Separate practice and spontaneous attempts
- [ ] Implement learning state transitions
- [ ] Implement mastery criteria
- [ ] Reactivate mastered patterns on recurrence
- [ ] Unit tests for memory transitions

### M4: Personalised practice
- [ ] Select recurring learning pattern
- [ ] Generate relevant exercise
- [ ] Speak exercise
- [ ] Record learner response
- [ ] Evaluate answer
- [ ] Save practice results
- [ ] Generate a different example

## P1 — Experience and presentation

### M5: Application interface
- [ ] Onboarding
- [ ] Home with learning mode selection
- [ ] Listening screen
- [ ] Feedback and practice screen
- [ ] Progress dashboard
- [ ] Mobile responsiveness
- [ ] Loading and error states
- [ ] Consent and deletion controls

### M6: Voice commands
- [ ] Voice-based onboarding
- [ ] Start and stop listening
- [ ] Repeat correction
- [ ] Explain in native language
- [ ] Generate another exercise

## P0 — Submission readiness

### M7: Final validation
- [ ] Test clean GitHub clone
- [ ] Test Docker startup without .env
- [ ] Test with real API key locally
- [ ] Verify database persistence
- [ ] Test with real users
- [ ] Document limitations
- [ ] Complete README
- [ ] Publish GitHub repository
- [ ] Record YouTube demo under 3 minutes
- [ ] Prepare pitch deck PDF

## P2 — Optional improvements
- [ ] Public HTTPS deployment
- [ ] Additional language pairs
- [ ] Experimental pronunciation feedback
- [ ] Improved text-to-speech

## Progress log

Update after every implementation task.
Record actual test results and remaining blockers.
