import asyncio
import io
import os
import wave
from typing import Annotated

from aiohttp import ClientError
from fastapi import APIRouter, HTTPException, Response
from google import genai
from google.genai import errors, types
from httpx2 import HTTPError
from pydantic import BaseModel, ConfigDict, StringConstraints

from .voice import Language

router = APIRouter()
MODEL = "gemini-3.8-flash-lite-tts"
LANGUAGE_CODES = {Language.hindi: "hi", Language.english: "en", Language.marathi: "mr"}
MAX_AUDIO_BYTES = 16 * 1024 * 1024


class SpeechRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    language: Language


def wav_audio(response: types.GenerateContentResponse) -> bytes:
    for part in response.parts or []:
        blob = part.inline_data
        if not blob or (blob.mime_type or "").lower().split(";")[0] != "audio/wav":
            continue
        data = blob.data
        if not data or len(data) > MAX_AUDIO_BYTES:
            break
        try:
            with wave.open(io.BytesIO(data), "rb") as audio:
                frames = audio.getnframes()
                if frames and len(audio.readframes(frames)) == frames * audio.getsampwidth() * audio.getnchannels():
                    return data
        except (wave.Error, EOFError):
            break
    raise HTTPException(502, "Gemini TTS returned invalid or missing WAV audio.")


@router.post("/api/tts", response_class=Response, responses={
    200: {"content": {"audio/wav": {}}, "description": "Generated speech"},
})
async def generate_speech(speech: SpeechRequest):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or os.environ.get("GEMINI_TTS_ENABLED", "").strip().lower() != "true":
        raise HTTPException(503, "Gemini audio requires a server API key and GEMINI_TTS_ENABLED=true.")

    try:
        async with asyncio.timeout(40):
            async with genai.Client(
                api_key=key, vertexai=False, http_options=types.HttpOptions(api_version="v1beta"),
            ).aio as client:
                response = await client.models.generate_content(
                    model=MODEL,
                    contents=speech.text,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            language_code=LANGUAGE_CODES[speech.language],
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore"),
                            ),
                        ),
                    ),
                )
    except TimeoutError:
        raise HTTPException(504, "Gemini audio generation timed out.") from None
    except errors.APIError as exc:
        if exc.code == 429:
            raise HTTPException(429, "Gemini audio quota or rate limit reached. Check Google AI Studio.") from None
        if exc.code in (401, 403, 404):
            raise HTTPException(503, "Gemini TTS access is unavailable for this project.") from None
        raise HTTPException(502, "Gemini audio generation failed.") from None
    except (ClientError, HTTPError, ValueError):
        raise HTTPException(502, "Gemini audio generation failed.") from None

    return Response(wav_audio(response), media_type="audio/wav", headers={"Cache-Control": "no-store"})
