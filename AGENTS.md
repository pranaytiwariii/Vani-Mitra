# VoiceMitra — Agent Instructions

## Role
Act as a senior full-stack software engineer.
Build a reliable voice-first communication coach
for the Build for Bharat hackathon.

## Project context
- Read PRODUCT.md before making product decisions.
- Read TASKS.md before starting implementation.
- Preserve the existing working implementation.
- Round 2 deadline: November 30, 2026.

## Technology stack
- Python and FastAPI
- Existing frontend
- Gemini API
- FFmpeg
- SQLite
- Browser MediaRecorder
- Browser SpeechSynthesis
- Docker and Docker Compose

Do not introduce additional frameworks or services
unless necessary and approved.

## Product principles
- Voice is the primary interaction medium.
- Learn from the user's actual communication habits.
- Respect regional accents and linguistic identities.
- Do not treat intentional code-switching as an error.
- Preserve grammatical errors in original transcripts.
- Explain mistakes in the user's native language.
- Detect recurring linguistic patterns.
- Generate personalised exercises.
- Distinguish practice from spontaneous speech.
- Never equate practice completion with mastery.

## Learning memory
Maintain these pattern states:
- Identified
- Practised
- Recurring
- Improving
- Mastered

Mastery requires at least five correct spontaneous
uses across three separate sessions without recurrence.

Guided practice must not count towards spontaneous
mastery requirements.

Reactivate mastered patterns if mistakes recur.

## Privacy and security
- Never hardcode or commit API keys.
- Keep all provider credentials on the backend.
- Require explicit consent before recording.
- Always show recording indicators.
- Record only the learner in Round 2.
- Do not persist raw audio by default.
- Provide learning-data deletion controls.
- Validate all uploaded audio and AI responses.
- Do not log secrets or private speech content.

## Hackathon requirements
- App must start using docker compose up.
- App must display its main screen without API keys.
- A missing .env file must not crash the application.
- Provide .env.example with placeholder values.
- Maintain a clear README.
- Use real functionality, not hardcoded AI responses.

## Engineering workflow
For every task:

1. Read relevant existing files.
2. Understand the current implementation.
3. Make a minimal implementation plan.
4. Implement only the requested task.
5. Run relevant tests.
6. Fix introduced regressions.
7. Update TASKS.md with verified progress.
8. Summarise modified files and test results.

## Restrictions
- Do not rewrite the entire codebase unnecessarily.
- Do not silently change API contracts.
- Do not mark untested features as complete.
- Do not fabricate test results.
- Do not push, deploy or delete important files
  without explicit approval.
- Prefer simple, maintainable solutions.
