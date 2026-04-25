"""
Module 1: Transcriber - Faster-Whisper STT Engine
Loaded once at startup. Uses tiny.en model with int8 quantization.
RAM usage: ~150MB
"""
import io
import os
import logging
import numpy as np

import config

logger = logging.getLogger(__name__)

# ─── Singleton Model Instance ─────────────────────────────────
_whisper_model = None


def init_whisper():
    """
    Initialize the Faster-Whisper model once at startup.
    This is the single most important optimization — never reload this.
    """
    global _whisper_model

    if _whisper_model is not None:
        logger.info("Whisper model already loaded, skipping re-init.")
        return

    try:
        from faster_whisper import WhisperModel

        logger.info(
            f"Loading Faster-Whisper model: {config.WHISPER_MODEL_SIZE} "
            f"(device={config.WHISPER_DEVICE}, compute_type={config.WHISPER_COMPUTE_TYPE})"
        )

        _whisper_model = WhisperModel(
            config.WHISPER_MODEL_SIZE,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
            cpu_threads=2,            # Limit threads on i3 (2 cores / 4 threads)
            num_workers=1,            # Single worker to save RAM
        )
        logger.info("Faster-Whisper model loaded successfully.")

    except ImportError:
        logger.warning(
            "faster-whisper not installed. Transcription will be unavailable. "
            "Install with: pip install faster-whisper"
        )
    except Exception as e:
        logger.error(f"Failed to load Whisper model: {e}")


def transcribe_audio(audio_path, language=None):
    """
    Transcribe an audio file using the pre-loaded Faster-Whisper model.

    Args:
        audio_path: Path to a WAV/MP3/WebM audio file.
        language: Language code (optional). If None, auto-detects.

    Returns:
        dict with 'text' (full transcript) and 'segments' (timestamped chunks).
    """
    global _whisper_model

    if _whisper_model is None:
        return {"text": "[Whisper model not loaded]", "segments": []}

    try:
        segments_gen, info = _whisper_model.transcribe(
            audio_path,
            beam_size=config.WHISPER_BEAM_SIZE,
            vad_filter=config.WHISPER_VAD_FILTER,
            vad_parameters=dict(
                min_silence_duration_ms=500,
                speech_pad_ms=200,
            ),
            language=language,
            without_timestamps=False,
        )

        segments = []
        full_text_parts = []

        for seg in segments_gen:
            segments.append({
                "start": round(seg.start, 2),
                "end": round(seg.end, 2),
                "text": seg.text.strip(),
            })
            full_text_parts.append(seg.text.strip())

        full_text = " ".join(full_text_parts)

        logger.info(
            f"Transcribed {audio_path}: lang={info.language}, "
            f"prob={info.language_probability:.2f}, "
            f"duration={info.duration:.1f}s"
        )

        return {"text": full_text, "segments": segments}

    except Exception as e:
        logger.error(f"Transcription error: {e}")
        return {"text": f"[Error: {str(e)}]", "segments": []}


def transcribe_bytes(audio_bytes, format_hint="wav"):
    """
    Transcribe from in-memory bytes (for short clips via BytesIO).

    Args:
        audio_bytes: Raw audio bytes.
        format_hint: File extension hint.

    Returns:
        dict with 'text' and 'segments'.
    """
    import tempfile

    # Faster-whisper needs a file path, so write to a small temp file
    suffix = f".{format_hint}"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        result = transcribe_audio(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    return result
