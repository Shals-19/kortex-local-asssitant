import io
import wave

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel


app = FastAPI(title="KORTEX Voice Service", version="4.0.0")

AVAILABLE_VOICES = [
    {"id": "af_heart", "name": "Heart", "gender": "female", "accent": "american"},
    {"id": "af_bella", "name": "Bella", "gender": "female", "accent": "american"},
    {"id": "am_adam", "name": "Adam", "gender": "male", "accent": "american"},
    {"id": "bf_emma", "name": "Emma", "gender": "female", "accent": "british"},
]


class TTSRequest(BaseModel):
    text: str
    voice: str = "af_heart"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "stt": "stub", "tts": "stub"}


@app.get("/voices")
async def voices() -> dict:
    """List available Kokoro voice profiles."""
    return {"voices": AVAILABLE_VOICES}


@app.post("/stt")
async def stt(audio: UploadFile = File(...)) -> dict[str, str | float]:
    """STT stub — returns empty transcript. Replace with Whisper implementation."""
    await audio.read()
    return {"transcript": "", "confidence": 0.0}


@app.post("/tts")
async def tts(payload: TTSRequest) -> Response:
    """TTS stub — returns silence WAV. Replace with Kokoro implementation."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 1600)
    return Response(content=buffer.getvalue(), media_type="audio/wav")
