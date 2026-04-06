"""
Voice Assistant REST API routes for KORTEX.

Endpoints:
- POST /api/voice/stt     — Upload audio, get transcription
- POST /api/voice/tts     — Send text, get audio WAV
- POST /api/voice/chat    — Full voice-to-voice chat
- GET  /api/voice/status  — Check voice system availability
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["Voice"])


# ── Schemas ─────────────────────────────────────────────────────────────────────

class STTResponse(BaseModel):
    text: str
    language: str = "en"
    segments: list = []


class TTSRequest(BaseModel):
    text: str


class VoiceChatResponse(BaseModel):
    transcription: str
    response_text: str
    audio_available: bool = True


class VoiceStatusResponse(BaseModel):
    stt_available: bool
    tts_available: bool
    stt_model: str
    tts_model: str
    models_dir: str


# ── Routes ──────────────────────────────────────────────────────────────────────

@router.get("/status", response_model=VoiceStatusResponse)
async def get_voice_status():
    """Check voice system availability."""
    from kortex.tools.voice import voice_status
    return voice_status()


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    audio: UploadFile = File(..., description="WAV audio file"),
    language: str = "en",
):
    """Transcribe uploaded audio to text using Whisper.

    Accepts WAV audio files. Returns transcribed text.
    """
    try:
        audio_bytes = await audio.read()

        if len(audio_bytes) < 44:  # WAV header is 44 bytes minimum
            raise HTTPException(status_code=400, detail="Audio file too small or empty")

        from kortex.tools.voice import transcribe_audio

        result = await transcribe_audio(audio_bytes, language=language)

        return STTResponse(
            text=result["text"],
            language=result.get("language", language),
            segments=result.get("segments", []),
        )

    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Voice STT not available: {e}. Install faster-whisper: pip install faster-whisper",
        )
    except Exception as e:
        logger.exception(f"STT error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/tts")
async def text_to_speech(req: TTSRequest):
    """Convert text to speech audio.

    Returns WAV audio as binary response.
    """
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    try:
        from kortex.tools.voice import synthesize_speech

        audio_bytes = await synthesize_speech(req.text)

        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={"Content-Disposition": 'attachment; filename="speech.wav"'},
        )

    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Voice TTS not available: {e}. Install transformers + torch.",
        )
    except Exception as e:
        logger.exception(f"TTS error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat")
async def voice_chat(
    audio: UploadFile = File(..., description="WAV audio file"),
    project_id: Optional[str] = None,
):
    """Full voice-to-voice chat: upload audio → get response audio.

    1. Transcribes audio to text (STT)
    2. Sends text to Kortex chat (Ollama)
    3. Converts response to audio (TTS)
    4. Returns response audio + transcript
    """
    try:
        # 1. STT ─ Transcribe user audio
        audio_bytes = await audio.read()
        if len(audio_bytes) < 44:
            raise HTTPException(status_code=400, detail="Audio file too small")

        from kortex.tools.voice import transcribe_audio, synthesize_speech

        stt_result = await transcribe_audio(audio_bytes)
        user_text = stt_result["text"]

        if not user_text.strip():
            raise HTTPException(status_code=400, detail="Could not transcribe audio — try again")

        logger.info(f"Voice chat — user said: {user_text}")

        # 2. Chat ─ Send to Ollama via internal API
        import httpx

        async with httpx.AsyncClient(base_url="http://localhost:8420") as client:
            chat_payload = {"content": user_text, "role": "user"}
            if project_id:
                chat_payload["project_id"] = project_id

            resp = await client.post("/api/chat", json=chat_payload, timeout=30.0)
            resp.raise_for_status()
            response_text = resp.json().get("content", "I couldn't process that.")

        logger.info(f"Voice chat — Kortex says: {response_text[:100]}...")

        # 3. TTS ─ Convert response to audio
        response_audio = await synthesize_speech(response_text)

        # Return audio with transcript headers
        return Response(
            content=response_audio,
            media_type="audio/wav",
            headers={
                "Content-Disposition": 'attachment; filename="response.wav"',
                "X-Transcription": user_text[:500],
                "X-Response-Text": response_text[:500],
            },
        )

    except HTTPException:
        raise
    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Voice dependencies not available: {e}",
        )
    except Exception as e:
        logger.exception(f"Voice chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
