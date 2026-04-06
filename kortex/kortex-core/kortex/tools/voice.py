"""
Voice Assistant Module for KORTEX.

Provides:
- Speech-to-Text (STT) using openai/whisper-base via faster-whisper
- Text-to-Speech (TTS) using facebook/mms-tts-eng via transformers
- Full voice-to-voice chat pipeline

Models are downloaded on first use and cached locally.
Runs entirely on CPU — no GPU required.
"""

import os
import io
import wave
import struct
import logging
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Lazy-loaded singletons
_stt_model = None
_tts_model = None
_tts_tokenizer = None

# Cache directory for downloaded models
MODELS_CACHE_DIR = os.environ.get(
    "KORTEX_MODELS_DIR",
    str(Path.home() / ".kortex" / "models"),
)


# ════════════════════════════════════════════════════════════════════════════════
# SPEECH-TO-TEXT (STT)
# ════════════════════════════════════════════════════════════════════════════════

def _get_stt_model():
    """Lazy-load the Whisper STT model."""
    global _stt_model
    if _stt_model is None:
        try:
            from faster_whisper import WhisperModel

            logger.info("Loading Whisper STT model (whisper-base)... first run downloads ~150MB")
            _stt_model = WhisperModel(
                "base",
                device="cpu",
                compute_type="int8",
                download_root=os.path.join(MODELS_CACHE_DIR, "whisper"),
            )
            logger.info("Whisper STT model loaded successfully")
        except ImportError:
            logger.error(
                "faster-whisper not installed. Install with: pip install faster-whisper"
            )
            raise
    return _stt_model


async def transcribe_audio(audio_bytes: bytes, language: str = "en") -> dict:
    """Transcribe audio bytes to text using Whisper.

    Args:
        audio_bytes: WAV audio data as bytes
        language: Language code (default: 'en')

    Returns:
        Dict with 'text', 'language', 'segments'
    """
    import asyncio

    model = _get_stt_model()

    # Write audio bytes to a temp file (faster-whisper needs a file path)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(audio_bytes)
        temp_path = f.name

    try:
        # Run in executor to avoid blocking the event loop
        def _transcribe():
            segments, info = model.transcribe(
                temp_path,
                language=language,
                beam_size=5,
                vad_filter=True,
            )
            segments_list = list(segments)
            full_text = " ".join(s.text.strip() for s in segments_list)
            return {
                "text": full_text,
                "language": info.language,
                "language_probability": info.language_probability,
                "segments": [
                    {
                        "start": s.start,
                        "end": s.end,
                        "text": s.text.strip(),
                    }
                    for s in segments_list
                ],
            }

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _transcribe)
        return result

    finally:
        try:
            os.unlink(temp_path)
        except OSError:
            pass


# ════════════════════════════════════════════════════════════════════════════════
# TEXT-TO-SPEECH (TTS)
# ════════════════════════════════════════════════════════════════════════════════

def _get_tts_pipeline():
    """Lazy-load the MMS TTS model and tokenizer."""
    global _tts_model, _tts_tokenizer
    if _tts_model is None:
        try:
            from transformers import VitsModel, AutoTokenizer
            import torch

            model_name = "facebook/mms-tts-eng"
            cache_dir = os.path.join(MODELS_CACHE_DIR, "tts")

            logger.info(f"Loading TTS model ({model_name})... first run downloads ~200MB")
            _tts_tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir)
            _tts_model = VitsModel.from_pretrained(model_name, cache_dir=cache_dir)
            logger.info("TTS model loaded successfully")
        except ImportError:
            logger.error(
                "transformers not installed. Install with: pip install transformers torch"
            )
            raise
    return _tts_model, _tts_tokenizer


async def synthesize_speech(text: str) -> bytes:
    """Convert text to speech audio (WAV format).

    Args:
        text: Text to speak

    Returns:
        WAV audio as bytes
    """
    import asyncio

    def _synthesize():
        import torch
        import numpy as np

        model, tokenizer = _get_tts_pipeline()

        inputs = tokenizer(text, return_tensors="pt")
        with torch.no_grad():
            output = model(**inputs)

        waveform = output.waveform[0].numpy()
        sample_rate = model.config.sampling_rate

        # Normalize to int16
        waveform = np.clip(waveform, -1.0, 1.0)
        waveform_int16 = (waveform * 32767).astype(np.int16)

        # Write to WAV bytes
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(waveform_int16.tobytes())

        return buf.getvalue()

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _synthesize)


# ════════════════════════════════════════════════════════════════════════════════
# STATUS / HEALTH
# ════════════════════════════════════════════════════════════════════════════════

def voice_status() -> dict:
    """Check availability of voice models.

    Returns:
        Dict with 'stt_available', 'tts_available', 'models_dir'
    """
    stt_available = False
    tts_available = False

    try:
        import faster_whisper
        stt_available = True
    except ImportError:
        pass

    try:
        from transformers import VitsModel
        tts_available = True
    except ImportError:
        pass

    return {
        "stt_available": stt_available,
        "tts_available": tts_available,
        "stt_model": "openai/whisper-base",
        "tts_model": "facebook/mms-tts-eng",
        "models_dir": MODELS_CACHE_DIR,
    }
