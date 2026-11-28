
# VoiceMitra

## Vision

Instead of asking people to make time for language
learning, make language learning a part of their
everyday lives.

VoiceMitra is a voice-first AI communication coach
that transforms real-world speaking habits into
personalised learning opportunities.

## Problem

Indian users often understand a language but struggle
to communicate confidently due to grammatical errors,
pronunciation difficulties, hesitation and differences
between their native and target languages.

Traditional language-learning applications rely on
generic curricula instead of the learner's actual
communication difficulties.

## Target users

- Students
- Migrant workers
- Working professionals
- Multilingual communities

## Languages

| Role | Primary development and demonstration |
| --- | --- |
| Native language | Hindi |
| Target language | English |
| Feedback language | Hindi |

Keep all three language settings independently configurable. Preserve
multilingual support so the same coaching flow can serve other pairs.
Marathi is the secondary support priority. Tamil, Tanglish and Tamil–Hindi
code-switching remain part of the future multilingual vision.

Use Hindi and English for all initial manual testing and demonstrations,
with feedback validated in Hindi. The current evaluator cannot reliably
validate Tamil feedback.

## Core learning modes

### Everyday Conversation

1. Obtain recording consent.
2. Record a learner-controlled speaking session.
3. Stop recording.
4. Transcribe speech without correcting mistakes.
5. Analyse grammatical and communication difficulties.
6. Compare detected patterns with historical memory.
7. Provide personalised spoken feedback.
8. Update spontaneous learning progress.

Round 2 uses single-speaker natural speech sessions.
Multi-speaker conversations are future scope.

### Guided Practice

1. Select a previously identified learning pattern.
2. Generate a personalised verbal exercise.
3. Speak instructions in the configured feedback language.
4. Record the learner's answer.
5. Evaluate the response.
6. Explain mistakes or acknowledge success.
7. Save practice history.

Guided practice does not count as spontaneous mastery.

## Adaptive memory

Identify underlying linguistic patterns rather than
individual sentences.

Example:
- She go to work every day → She goes to work every day
- He play cricket on Sundays → He plays cricket on Sundays

Both represent subject–verb agreement in the simple present.

Track:
- Pattern identifier
- Original expressions
- Corrections
- Mistake frequency
- Practice attempts
- Correct spontaneous uses
- Distinct spontaneous sessions
- Recurrences
- Learning status
- Last observed timestamp

Pattern states:
- Identified
- Practised
- Recurring
- Improving
- Mastered

Mastered requires five correct spontaneous uses
across at least three separate sessions without
recurrence.

Reset the current mastery evidence on recurrence.

## Application screens

1. Onboarding
2. Home
3. Listening session
4. Feedback and practice
5. Progress dashboard

## Voice commands

- Start listening
- Stop listening
- What mistakes did I make?
- Explain in Hindi
- Repeat slowly
- Give me another example
- Help me practise

## Reliability

Handle noise, uncertain transcripts, microphone errors,
network failures and provider rate limits.

Respect Indian English accents and preserve intentional Hinglish
code-switching. Distinguish grammatical mistakes from acceptable
regional linguistic variations.

Do not claim reliable phoneme-level pronunciation
assessment without adequate validation.

## Privacy

User-controlled recording only.
Visible recording indicator.
Explicit consent.
No permanent raw audio storage by default.
Ability to delete personal learning data.

## Round 2 success

Demonstrate the complete learning cycle:

Spontaneous speech -> mistake detection ->
persistent memory -> personalised practice ->
new spontaneous speech -> improvement or recurrence.

A working narrow prototype is more important than
a large collection of incomplete features.
