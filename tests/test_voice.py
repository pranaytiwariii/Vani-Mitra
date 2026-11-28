import io
import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from httpx2 import ASGITransport, AsyncClient
from google.genai import errors, types

from app import main, voice


class VoicePipelineTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.audio = subprocess.check_output([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
            "-c:a", "libopus", "-f", "webm", "pipe:1",
        ])

    async def asyncSetUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(main, DATA_DIR=directory, DB_PATH=directory / "app.db"))
        self.env = self.enterContext(patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}))
        await self.enterAsyncContext(main.lifespan(main.app))
        self.client = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=main.app), base_url="http://testserver",
        ))
        sdk = self.enterContext(patch.object(voice.genai, "Client")).return_value
        sdk.aio = MagicMock()
        self.generate = AsyncMock()
        sdk.aio.__aenter__.return_value.models.generate_content = self.generate

    async def upload(self, body=None, mime="audio/webm;codecs=opus", query="", session=None):
        return await self.client.post(
            "/api/analyze" + query,
            content=self.audio if body is None else body,
            headers={"Content-Type": mime, **({"X-Learning-Session": session} if session else {})},
        )

    async def test_main_screen_and_health_without_key(self):
        self.env.pop("GEMINI_API_KEY", None)
        self.assertIn("Start recording", (await self.client.get("/")).text)
        self.assertEqual((await self.client.get("/health")).json(), {
            "status": "ok", "gemini_key_set": False, "db": True,
        })
        self.assertEqual((await self.upload()).status_code, 503)

    def provider_result(self, transcript, feedback="आपकी बात साफ़ थी।", **fields):
        payload = {
            "transcript": transcript,
            "feedback": feedback,
            "speech_detected": bool(transcript),
            "transcript_reliable": bool(transcript),
            "corrected_sentence": None,
            "mistakes": [],
            "naturalness_suggestions": [],
            **fields,
        }
        self.provider_text(json.dumps(payload))
        return payload

    def provider_text(self, text):
        self.generate.return_value = types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(parts=[types.Part(text=text)]))],
        )

    async def test_upload_converts_audio_and_uses_independent_languages(self):
        raw = "Um, I went to college yesterday, and, um, I met my friend."
        self.provider_result(raw)
        response = await self.upload(query="?native=Marathi&target=English&feedback=Hindi")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["transcript"], raw)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.generate.assert_awaited_once()
        request = self.generate.await_args.kwargs
        prompt, audio = request["contents"]
        self.assertIn("native language is Marathi", prompt)
        self.assertIn("target language is English", prompt)
        self.assertIn("feedback only in Hindi", prompt)
        self.assertEqual(audio.inline_data.mime_type, "audio/wav")
        with wave.open(io.BytesIO(audio.inline_data.data)) as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16000))

    async def test_multiple_mistakes_keep_original_transcript(self):
        expected = self.provider_result(
            "Yesterday, I go college.", corrected_sentence="Yesterday, I went to college.",
            mistakes=[
                {
                    "pattern_id": "past_tense_usage",
                    "original_expression": "go",
                    "corrected_expression": "went",
                    "explanation": "बीते समय के लिए ‘went’ का उपयोग करें।",
                    "additional_example": "Yesterday, I went home.",
                },
                {
                    "pattern_id": "preposition_usage",
                    "original_expression": "college",
                    "corrected_expression": "to college",
                    "explanation": "गंतव्य बताने के लिए ‘to’ लगाएँ।",
                    "additional_example": "I walked to school.",
                },
            ],
        )
        response = await self.upload()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    async def test_correct_sentences_and_intentional_code_switching(self):
        for transcript in [
            "Yesterday, I went to college.",
            "I was late, लेकिन मैंने काम पूरा किया, and then I went home.",
            "Let’s meet at half past four.",
        ]:
            with self.subTest(transcript=transcript):
                expected = self.provider_result(transcript)
                response = await self.upload()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), expected)
        prompt = self.generate.await_args.kwargs["contents"][0]
        self.assertIn("acceptable regional", prompt)
        self.assertIn("intentional Hinglish", prompt)

    async def test_unclear_speech_returns_partial_transcript_and_retry_feedback(self):
        expected = self.provider_result(
            "Yesterday, I [inaudible].",
            "कृपया किसी शांत जगह पर फिर से रिकॉर्ड करें।",
            transcript_reliable=False,
        )
        response = await self.upload()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    async def test_opt_in_memory_upload_and_private_idempotent_sessions(self):
        baseline = await self.client.get("/api/memory")
        self.assertFalse(baseline.json()["enabled"])
        self.assertEqual((await self.client.post("/api/memory/sessions")).status_code, 409)

        enabled = await self.client.put("/api/memory", json={"enabled": True})
        self.assertTrue(enabled.json()["enabled"])
        self.assertIn("HttpOnly", enabled.headers["set-cookie"])
        self.assertIn("SameSite=strict", enabled.headers["set-cookie"])
        session = (await self.client.post("/api/memory/sessions")).json()["session_id"]

        self.provider_result("I go yesterday.", corrected_sentence="I went yesterday.", mistakes=[
            {"pattern_id": "past_tense_usage", "original_expression": "I go", "corrected_expression": "I went",
             "explanation": "यह बीते समय की बात है।", "additional_example": "I went home."},
        ])
        response = await self.upload(session=session)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((await self.upload(session=session)).status_code, 409)
        self.generate.assert_awaited_once()

        distinct_audio = subprocess.check_output([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
            "-c:a", "libopus", "-f", "webm", "pipe:1",
        ])
        session = (await self.client.post("/api/memory/sessions")).json()["session_id"]
        self.provider_result("I went home.", correct_uses=[
            {"pattern_id": "past_tense_usage", "expression": "I went home", "confident": True},
        ])
        response = await self.upload(distinct_audio, session=session)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("correct_uses", response.json())
        self.assertIn("past_tense_usage", self.generate.await_args.kwargs["contents"][0])
        self.assertNotIn("I go yesterday.", self.generate.await_args.kwargs["contents"][0])
        progress = (await self.client.get("/api/memory")).json()
        self.assertEqual(progress["patterns"][0]["state"], "improving")
        self.assertEqual(len(progress["sessions"]), 2)

        async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://testserver") as guest:
            self.assertEqual((await guest.get("/api/memory")).json()["patterns"], [])
        await self.client.put("/api/memory", json={"enabled": False})
        self.provider_result("I made an effective choice.", naturalness_suggestions=[
            {"original_expression": "I made an effective choice", "suggested_expression": "I made a good choice",
             "explanation": "इस तरह कहना बोलचाल में अधिक आम है।"},
        ])
        response = await self.upload()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["naturalness_suggestions"]), 1)
        self.assertEqual(response.json()["mistakes"], [])
        self.assertNotIn("correct_uses", self.generate.await_args.kwargs["config"].response_json_schema["properties"])
        self.assertEqual(len((await self.client.get("/api/memory")).json()["sessions"]), 2)
        self.assertFalse((await self.client.delete("/api/memory")).json()["exists"])
        self.assertEqual((await self.client.get("/api/memory")).json()["patterns"], [])

    async def test_invalid_uploads_do_not_call_provider(self):
        for body, mime, code in [
            (b"garbage", "audio/webm", 422),
            (b"", "audio/webm", 400),
            (self.audio, "text/plain", 415),
            (b"0" * (voice.MAX_BYTES + 1), "audio/webm", 413),
        ]:
            with self.subTest(code=code):
                self.assertEqual((await self.upload(body, mime)).status_code, code)
        self.assertEqual((await self.upload(query="?native=Unknown")).status_code, 422)
        self.generate.assert_not_awaited()

    async def test_silent_and_overlong_audio_do_not_call_provider(self):
        for seconds, amplitude, code in [(1, 0, 422), (61, 100, 413)]:
            pcm = amplitude.to_bytes(2, "little") * voice.SAMPLE_RATE * seconds
            output = io.BytesIO()
            with wave.open(output, "wb") as wav:
                wav.setparams((1, 2, voice.SAMPLE_RATE, 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            with self.subTest(seconds=seconds):
                self.assertEqual((await self.upload(output.getvalue(), "audio/wav")).status_code, code)
        self.generate.assert_not_awaited()

    async def test_invalid_provider_responses(self):
        valid = self.provider_result("I go yesterday.")
        mistake = {
            "pattern_id": "past_tense_usage",
            "original_expression": "go",
            "corrected_expression": "went",
            "explanation": "यह बीते समय की बात है।",
            "additional_example": "Yesterday, I went home.",
        }
        with_correction = {**valid, "corrected_sentence": "I went yesterday.", "mistakes": [mistake]}
        for invalid in [
            {**valid, "speech_detected": "true"},
            {**valid, "speech_detected": False},
            {**valid, "feedback": " "},
            {**valid, "transcript": "I [inaudible]."},
            {**valid, "corrected_sentence": "I went yesterday."},
            {**with_correction, "transcript_reliable": False},
            {**with_correction, "mistakes": [{**mistake, "pattern_id": "free_text"}]},
            {**with_correction, "mistakes": [{**mistake, "original_expression": "walk"}]},
            {**with_correction, "mistakes": [{**mistake, "corrected_expression": "walked"}]},
        ]:
            with self.subTest(invalid=invalid):
                self.provider_text(json.dumps(invalid))
                self.assertEqual((await self.upload()).status_code, 502)
        for malformed in [None, "malformed", '{"transcript":"old response"}']:
            with self.subTest(malformed=malformed):
                self.provider_text(malformed)
                self.assertEqual((await self.upload()).status_code, 502)

    async def test_no_speech(self):
        expected = self.provider_result(
            "", "फिर से कोशिश करें।", transcript_reliable=False,
        )
        response = await self.upload()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    async def test_provider_failures_are_sanitized(self):
        for error, code in [
            (errors.ClientError(429, {"message": "sensitive"}), 429),
            (errors.ClientError(403, {"message": "sensitive"}), 503),
            (errors.ServerError(500, {"message": "sensitive"}), 502),
            (TimeoutError("sensitive"), 504),
        ]:
            with self.subTest(code=code):
                self.generate.side_effect = error
                response = await self.upload()
                self.assertEqual(response.status_code, code)
                self.assertNotIn("sensitive", response.text)
