import asyncio
import hashlib
import io
import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from google.genai import errors
from httpx2 import ASGITransport, AsyncClient

from app import main, voice
from app.memory import COOKIE

PAST = "past_tense_usage"


def audio(amplitude=100):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(amplitude.to_bytes(2, "little", signed=True) * 16000)
    return output.getvalue()


class GuidedPracticeTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(main, DATA_DIR=directory, DB_PATH=directory / "app.db"))
        self.env = self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}))
        await self.enterAsyncContext(main.lifespan(main.app))
        self.client = await self.enterAsyncContext(self.browser())
        sdk = self.enterContext(patch.object(voice.genai, "Client")).return_value
        sdk.aio = MagicMock()
        self.generate = AsyncMock()
        sdk.aio.__aenter__.return_value.models.generate_content = self.generate

    def browser(self):
        return AsyncClient(transport=ASGITransport(app=main.app), base_url="http://testserver")

    async def enable(self):
        response = await self.client.put("/api/memory", json={"enabled": True})
        self.assertEqual(response.status_code, 200)
        self.learner = hashlib.sha256(self.client.cookies.get(COOKIE).encode()).hexdigest()

    def pattern(self, pattern_id=PAST, state="identified", mistakes=1):
        with main.app.state.memory.connect(write=True) as db:
            db.execute("""
                INSERT INTO learning_patterns (learner,target,pattern,state,mistakes,last_seen)
                VALUES (?,'English',?,?,?,1)
            """, (self.learner, pattern_id, state, mistakes))

    def provider(self, payload):
        self.generate.return_value = SimpleNamespace(text=json.dumps(payload, ensure_ascii=False))

    def exercise_data(self, **changes):
        self.provider({
            "instructions": "अंग्रेज़ी में जवाब दीजिए।",
            "prompt": "बताइए कि आपने पिछले रविवार को क्या किया था।",
            "objective": "भूतकाल का प्रयोग करें।",
            "criteria": ["रविवार की गतिविधि को भूतकाल में बताइए।"],
            "example_answer": "I went to college.",
            **changes,
        })

    def evaluation(self, **changes):
        self.provider({
            "transcript": "I visited my aunt.", "transcript_reliable": True,
            "outcome": "correct", "applied_correctly": True, "supporting_expression": "I visited my aunt",
            "explanation": "Visited सही भूतकाल है।", "corrected_expression": None,
            "feedback": "बहुत अच्छा। एक और उदाहरण आज़माएँ।",
            **changes,
        })

    async def generate_exercise(self, exercise_type="guided_verbal_response", key=None, pattern=PAST):
        return await self.client.post("/api/practice/exercises", headers={"Idempotency-Key": key or str(uuid4())},
                                      json={"pattern_id": pattern, "exercise_type": exercise_type})

    async def exercise(self):
        await self.enable()
        self.pattern()
        self.exercise_data()
        response = await self.generate_exercise()
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    async def attempt(self, exercise, amplitude=100, consent=True, client=None):
        headers = {"Content-Type": "audio/wav"}
        if consent:
            headers["X-Recording-Consent"] = "true"
        return await (client or self.client).post(
            f"/api/practice/exercises/{exercise['exercise_id']}/attempts", headers=headers, content=audio(amplitude),
        )

    async def progress(self):
        return (await self.client.get("/api/memory")).json()["patterns"][0]

    async def history(self):
        return (await self.client.get("/api/practice/history")).json()

    async def test_empty_history_and_recommendation_priority(self):
        self.assertEqual((await self.client.get("/api/practice/recommendations")).json(),
                         {"enabled": False, "patterns": []})
        await self.enable()
        self.assertEqual((await self.client.get("/api/practice/recommendations")).json(),
                         {"enabled": True, "patterns": []})
        for pattern, state in [
            (PAST, "improving"), ("preposition_usage", "recurring"), ("article_usage", "identified"),
            ("word_order", "practised"), ("pronoun_usage", "mastered"),
        ]:
            self.pattern(pattern, state, 3)
        response = (await self.client.get("/api/practice/recommendations")).json()
        self.assertEqual([item["state"] for item in response["patterns"]],
                         ["recurring", "identified", "practised", "improving", "mastered"])
        self.assertIn("recurred", response["patterns"][0]["reason"])
        self.assertNotIn("reason", response["patterns"][-1])
        self.assertEqual((await self.client.get("/api/practice/recommendations?target=Hindi")).json()["patterns"], [])
        self.generate.assert_not_awaited()

    async def test_generation_validation_idempotency_and_novelty(self):
        await self.enable()
        self.pattern()
        self.assertEqual((await self.generate_exercise(pattern="article_usage")).status_code, 404)
        self.exercise_data(criteria=[])
        self.assertEqual((await self.generate_exercise()).status_code, 502)
        self.exercise_data(example_answer=None)
        self.assertEqual((await self.generate_exercise("listen_and_repeat")).status_code, 502)
        key = str(uuid4())
        self.exercise_data()
        first = await self.generate_exercise(key=key)
        self.assertEqual(first.status_code, 201)
        self.assertEqual((await self.generate_exercise(key=key)).json(), first.json())
        self.assertEqual(self.generate.await_count, 3)
        self.assertEqual((await self.generate_exercise()).status_code, 409)
        self.exercise_data(example_answer="I drove to the station.")
        repeated = await self.generate_exercise("listen_and_repeat")
        self.assertEqual(repeated.status_code, 201)
        self.assertIn("पिछले रविवार", self.generate.await_args.kwargs["contents"][0])
        self.exercise_data(prompt="सोमवार की यात्रा के बारे में एक वाक्य बोलिए।")
        another = await self.generate_exercise("apply_the_rule")
        self.assertEqual(another.status_code, 201)
        self.assertNotEqual(first.json()["exercise_id"], another.json()["exercise_id"])

    async def test_valid_alternative_and_duplicate_do_not_advance_mastery(self):
        exercise = await self.exercise()
        self.evaluation()
        result = await self.attempt(exercise)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["transcript"], "I visited my aunt.")
        self.assertNotEqual(result.json()["transcript"], exercise["example_answer"])
        self.assertEqual(result.json()["outcome"], "correct")
        self.assertIn("Do not exact-match", self.generate.await_args.kwargs["contents"][0])
        self.assertEqual((await self.attempt(exercise)).json(), result.json())
        self.assertEqual(self.generate.await_count, 2)
        pattern = await self.progress()
        self.assertEqual((pattern["state"], pattern["practice_attempts"]), ("practised", 1))
        self.assertEqual((pattern["correct_uses"], pattern["correct_sessions"], pattern["recurrences"]), (0, 0, 0))
        history = await self.history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["supporting_expression"], "I visited my aunt")
        self.assertEqual(history[0]["exercise_id"], exercise["exercise_id"])

    async def test_incorrect_partial_unrelated_and_unclear_responses(self):
        exercise = await self.exercise()
        for amplitude, result in enumerate([
            {"transcript": "I go yesterday.", "outcome": "incorrect", "supporting_expression": "I go",
             "corrected_expression": "I went"},
            {"transcript": "I went outside and I eat lunch.", "outcome": "partially_correct",
             "supporting_expression": "I eat lunch", "corrected_expression": "I ate lunch"},
            {"transcript": "The table is blue.", "outcome": "incorrect", "supporting_expression": None},
            {"transcript": "I [inaudible].", "outcome": "insufficient_evidence", "transcript_reliable": False,
             "supporting_expression": None},
        ], start=101):
            self.evaluation(applied_correctly=False, **result)
            response = await self.attempt(exercise, amplitude)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["outcome"], result["outcome"])
        generation_calls = self.generate.await_count
        silent = await self.attempt(exercise, 0)
        self.assertEqual(silent.json()["outcome"], "insufficient_evidence")
        self.assertEqual(self.generate.await_count, generation_calls)
        pattern = await self.progress()
        self.assertEqual((pattern["state"], pattern["mistakes"], pattern["recurrences"]), ("identified", 1, 0))
        recommendations = (await self.client.get("/api/practice/recommendations")).json()["patterns"]
        self.assertEqual(recommendations[0]["needs_practice"], 3)
        self.assertEqual(recommendations[0]["successful_attempts"], 0)

    async def test_concurrent_duplicate_only_evaluates_and_saves_once(self):
        exercise = await self.exercise()
        self.evaluation()
        answer = self.generate.return_value
        started = asyncio.Event()
        finish = asyncio.Event()

        async def wait_for_release(**kwargs):
            started.set()
            await finish.wait()
            return answer

        self.generate.side_effect = wait_for_release
        first = asyncio.create_task(self.attempt(exercise))
        try:
            await asyncio.wait_for(started.wait(), timeout=5)
            self.assertEqual((await self.attempt(exercise)).status_code, 409)
        finally:
            finish.set()
            response = await first
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.generate.await_count, 2)
        self.assertEqual((await self.progress())["practice_attempts"], 1)

    async def test_invalid_provider_evidence_leaves_attempt_retryable(self):
        exercise = await self.exercise()
        for invalid in [
            {"supporting_expression": "I went to college"},
            {"transcript_reliable": False},
            {"applied_correctly": False},
        ]:
            self.evaluation(**invalid)
            self.assertEqual((await self.attempt(exercise)).status_code, 502)
        self.assertEqual(await self.history(), [])
        self.evaluation()
        self.assertEqual((await self.attempt(exercise)).status_code, 200)

    async def test_ownership_consent_opt_out_and_deletion(self):
        exercise = await self.exercise()
        self.evaluation()
        self.assertEqual((await self.attempt(exercise, consent=False)).status_code, 403)
        async with self.browser() as other:
            await other.put("/api/memory", json={"enabled": True})
            self.assertEqual((await self.attempt(exercise, client=other)).status_code, 404)
            self.assertEqual((await other.get("/api/practice/history")).json(), [])
        self.assertEqual((await self.attempt(exercise)).status_code, 200)
        await self.client.put("/api/memory", json={"enabled": False})
        self.assertEqual((await self.attempt(exercise, 102)).status_code, 409)
        self.assertEqual((await self.generate_exercise()).status_code, 409)
        await self.client.put("/api/memory", json={"enabled": True})
        self.assertEqual((await self.attempt(exercise, 102)).status_code, 404)
        self.assertEqual(len(await self.history()), 1)
        await self.client.delete("/api/memory")
        with main.app.state.memory.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM practice_exercises").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM practice_attempts").fetchone()[0], 0)

    async def test_withdrawing_memory_during_evaluation_prevents_saving(self):
        exercise = await self.exercise()
        self.evaluation()
        answer = self.generate.return_value

        async def withdraw(**kwargs):
            await self.client.put("/api/memory", json={"enabled": False})
            return answer

        self.generate.side_effect = withdraw
        self.assertEqual((await self.attempt(exercise)).status_code, 409)
        self.assertEqual(await self.history(), [])
        self.assertEqual((await self.progress())["practice_attempts"], 0)

    async def test_practice_preserves_improving_and_mastered_and_cannot_submit_as_spontaneous(self):
        exercise = await self.exercise()
        for amplitude, state in [(101, "improving"), (102, "mastered")]:
            with main.app.state.memory.connect(write=True) as db:
                db.execute("UPDATE learning_patterns SET state=? WHERE learner=?", (state, self.learner))
            self.evaluation()
            self.assertEqual((await self.attempt(exercise, amplitude)).status_code, 200)
            self.assertEqual((await self.progress())["state"], state)
        practice_session = main.app.state.memory.new_session(self.learner, mode="practice")
        for session in (exercise["exercise_id"], practice_session):
            response = await self.client.post("/api/analyze", content=audio(), headers={
                "Content-Type": "audio/wav", "X-Learning-Session": session,
            })
            self.assertEqual(response.status_code, 409)
        self.assertEqual((await self.progress())["correct_sessions"], 0)

    async def test_missing_key_and_rate_limits(self):
        await self.enable()
        self.pattern()
        self.generate.side_effect = errors.ClientError(429, {"message": "private details"})
        response = await self.generate_exercise()
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("private details", response.text)
        self.env.pop("GEMINI_API_KEY")
        self.assertEqual((await self.generate_exercise()).status_code, 503)
