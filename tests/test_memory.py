import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException

from app.memory import Memory, distinct_evidence
from app.voice import Analysis, CorrectUse, MemoryAnalysis, Mistake, NaturalnessSuggestion, PatternID

PATTERN = PatternID.past_tense_usage
MISTAKE = Mistake(
    pattern_id=PATTERN, original_expression="I go", corrected_expression="I went",
    explanation="बीते समय के लिए went कहें।", additional_example="I went home.",
)


def result(transcript, *phrases, confident=True, mistakes=None):
    return MemoryAnalysis(
        transcript=transcript, speech_detected=bool(transcript), transcript_reliable=bool(transcript),
        corrected_sentence="I went yesterday." if mistakes else None,
        mistakes=mistakes or [], feedback="धन्यवाद।",
        correct_uses=[CorrectUse(pattern_id=PATTERN, expression=phrase, confident=confident) for phrase in phrases],
    )


class MemoryTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.memory = Memory(Path(folder) / "app.db")
        self.memory.initialize()
        self.memory.configure("learner", True)
        self.upload_count = 0

    def record(self, analysis, mode="spontaneous"):
        self.upload_count += 1
        session = self.memory.new_session("learner", mode)
        claim, history = self.memory.claim("learner", session, "English", str(self.upload_count))
        self.assertTrue(self.memory.complete("learner", session, claim, analysis, history))
        self.assertFalse(self.memory.complete("learner", session, claim, analysis, history))
        return session

    def pattern(self):
        return self.memory.snapshot("learner")["patterns"][0]

    def test_mastery_needs_five_distinct_uses_across_three_sessions_and_resets(self):
        self.record(result("I go yesterday.", "I went", mistakes=[MISTAKE]))
        self.assertEqual((self.pattern()["state"], self.pattern()["correct_uses"]), ("identified", 0))
        self.record(result(
            "I went home. I ate lunch. I saw him. I read it. I wrote a note.",
            "I went home", "I ate lunch", "I saw him", "I read it", "I wrote a note",
        ))
        self.assertEqual((self.pattern()["state"], self.pattern()["correct_uses"]), ("improving", 5))
        self.record(result("I went home. I did it.", "I went home", "I did it"))
        self.assertEqual((self.pattern()["correct_sessions"], self.pattern()["correct_uses"]), (2, 6))
        self.record(result("We drove home.", "We drove home"))
        self.assertEqual((self.pattern()["state"], self.pattern()["correct_sessions"]), ("mastered", 3))

        optional = NaturalnessSuggestion(
            original_expression="I consumed lunch", suggested_expression="I had lunch",
            explanation="यह बोलचाल में ज़्यादा आम है।",
        )
        self.record(Analysis(
            transcript="I consumed lunch.", speech_detected=True, transcript_reliable=True,
            corrected_sentence=None, mistakes=[], feedback="अच्छा!", naturalness_suggestions=[optional],
        ))
        self.assertEqual((self.pattern()["state"], self.pattern()["mistakes"]), ("mastered", 1))

        self.record(result("I go yesterday. I slept well.", "I slept well", mistakes=[MISTAKE]))
        pattern = self.pattern()
        self.assertEqual((pattern["state"], pattern["mistakes"], pattern["recurrences"]), ("recurring", 2, 1))
        self.assertEqual((pattern["correct_uses"], pattern["correct_sessions"]), (0, 0))

    def test_evidence_must_be_grounded_nonoverlapping_distinct_and_confident(self):
        self.record(result("I go yesterday.", mistakes=[MISTAKE]))
        self.record(result("I went home. I went home.", "I went home", "i went home!", "went home", "I ate lunch"))
        self.record(result("I ate lunch.", "I ate lunch", confident=False))
        self.assertEqual(self.pattern()["correct_uses"], 1)
        self.assertEqual(list(distinct_evidence("she went there", ["he went", "went"])), [])

    def test_practice_never_changes_spontaneous_evidence_or_mistake_counters(self):
        self.record(result("I go yesterday.", mistakes=[MISTAKE]))
        self.record(result("I went home.", "I went home"), mode="practice")
        self.record(result("I go yesterday.", mistakes=[MISTAKE]), mode="practice")
        pattern = self.pattern()
        self.assertEqual((pattern["state"], pattern["practice_attempts"]), ("practised", 2))
        self.assertEqual((pattern["mistakes"], pattern["correct_uses"]), (1, 0))
        self.assertEqual(self.memory.snapshot("learner")["sessions"][0]["mode"], "practice")

    def test_duplicate_claims_and_audio_replays_are_rejected(self):
        session = self.record(result("I go yesterday.", mistakes=[MISTAKE]))
        with self.assertRaises(HTTPException):
            self.memory.claim("learner", session, "English", "different")
        other = self.memory.new_session("learner")
        with self.assertRaises(HTTPException):
            self.memory.claim("learner", other, "English", "1")
        with self.assertRaises(HTTPException):
            self.memory.claim("another-learner", other, "English", "2")
        self.assertEqual(self.pattern()["mistakes"], 1)

    def test_opt_out_invalidates_old_sessions_and_delete_removes_progress(self):
        self.record(result("I go yesterday.", mistakes=[MISTAKE]))
        session = self.memory.new_session("learner")
        claim, history = self.memory.claim("learner", session, "English", "new")
        self.memory.configure("learner", False)
        self.memory.configure("learner", True)
        self.assertFalse(self.memory.complete("learner", session, claim, result("I went home.", "I went home"), history))
        self.memory.release(session, claim)
        self.assertEqual(self.pattern()["correct_uses"], 0)
        restored = Memory(self.memory.path)
        self.assertEqual(len(restored.snapshot("learner")["sessions"]), 1)
        restored.delete("learner")
        self.assertFalse(self.memory.snapshot("learner")["exists"])
        self.assertEqual(self.memory.snapshot("learner")["patterns"], [])
