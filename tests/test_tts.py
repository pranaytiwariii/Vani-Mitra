import io
import os
import unittest
import wave
from unittest.mock import AsyncMock, MagicMock, patch

from google.genai import errors, types
from httpx2 import ASGITransport, AsyncClient

from app import main, tts


class SpeechFallbackTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.env = self.enterContext(patch.dict(os.environ, {
            "GEMINI_API_KEY": "test-key", "GEMINI_TTS_ENABLED": "true",
        }))
        self.client = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=main.app), base_url="http://testserver",
        ))
        client = self.enterContext(patch.object(tts.genai, "Client")).return_value
        client.aio = MagicMock()
        self.generate = AsyncMock()
        client.aio.__aenter__.return_value.models.generate_content = self.generate

    async def request(self, text="नमस्ते।", language="Hindi"):
        return await self.client.post("/api/tts", json={"text": text, "language": language})

    def provider_audio(self, data, mime_type="audio/wav"):
        self.generate.return_value = types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(parts=[
                types.Part.from_bytes(data=data, mime_type=mime_type),
            ]))],
        )

    async def test_returns_playable_wav_with_selected_language(self):
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x01\x02" * 240)
        self.provider_audio(output.getvalue())
        response = await self.request()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "audio/wav")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.content, output.getvalue())
        self.assertEqual(self.generate.await_args.kwargs["config"].speech_config.language_code, "hi")

    async def test_rejects_invalid_input_and_disabled_or_missing_key(self):
        self.assertEqual((await self.request(text=" ")).status_code, 422)
        self.assertEqual((await self.request(language="invalid")).status_code, 422)
        self.env["GEMINI_TTS_ENABLED"] = "false"
        self.assertEqual((await self.request()).status_code, 503)
        self.env["GEMINI_TTS_ENABLED"] = "true"
        self.env.pop("GEMINI_API_KEY")
        self.assertEqual((await self.request()).status_code, 503)
        self.generate.assert_not_awaited()

    async def test_surfaces_invalid_audio_and_sanitizes_provider_errors(self):
        for data, mime in [(b"bad WAV", "audio/wav"), (b"wrong format", "audio/l16")]:
            self.provider_audio(data, mime)
            self.assertEqual((await self.request()).status_code, 502)
        self.generate.side_effect = errors.ClientError(429, {"message": "private provider details"})
        response = await self.request()
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("private provider details", response.text)
