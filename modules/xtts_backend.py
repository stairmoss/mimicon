"""
XTTS backend (Coqui TTS / coqui-tts) for voice cloning.

Works with Python 3.12 via the `coqui-tts` PyPI package (NOT the old `TTS` pkg).
"""

from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

_tts = None
_model_name = "tts_models/multilingual/multi-dataset/xtts_v2"
_loading = False
_last_error = None


def init_xtts(model_name: Optional[str] = None) -> None:
    """Load XTTS once at startup."""
    global _tts, _model_name, _loading, _last_error
    if _tts is not None or _loading:
        return

    if model_name:
        _model_name = model_name

    # Avoid interactive TOS prompt in server mode.
    # User is responsible for complying with Coqui's CPML/commercial licensing.
    os.environ.setdefault("COQUI_TOS_AGREED", "1")

    _loading = True
    _last_error = None

    try:
        from TTS.api import TTS  # provided by coqui-tts
    except Exception as e:
        _last_error = f"Import failed: {e}"
        logger.error(f"Failed to import XTTS API (coqui-tts). Error: {e}")
        _tts = None
        _loading = False
        return

    logger.info(f"Loading XTTS model: {_model_name} (cpu)")
    # coqui-tts TTS() supports gpu=True/False; keep CPU for broad compatibility
    try:
        _tts = TTS(model_name=_model_name, progress_bar=False, gpu=False)
        logger.info("XTTS loaded.")
    except Exception as e:
        # Common failures: no internet to download model, DNS issues, disk full.
        _last_error = str(e)
        logger.error(f"Failed to load/download XTTS model. Cloning disabled. Error: {e}")
        _tts = None
        _loading = False
        return
    finally:
        _loading = False


def xtts_available() -> bool:
    return _tts is not None


def xtts_status() -> dict:
    """Return a small status object for UI/health checks."""
    return {
        "available": _tts is not None,
        "loading": bool(_loading),
        "error": _last_error,
        "model": _model_name,
    }


def synthesize_xtts_to_file(
    *,
    text: str,
    speaker_wav: str,
    language: str,
    output_path: str,
) -> dict:
    """Clone voice from `speaker_wav` and write wav to `output_path`."""
    if _tts is None:
        return {"success": False, "filename": None, "audio_path": None, "error": "XTTS not loaded."}

    if not text.strip():
        return {"success": False, "filename": None, "audio_path": None, "error": "No text provided."}

    if not speaker_wav or not os.path.exists(speaker_wav):
        return {
            "success": False,
            "filename": None,
            "audio_path": None,
            "error": "Reference clip missing. Record at least 1 clip and click “Build Model”.",
        }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    try:
        _tts.tts_to_file(
            text=text,
            speaker_wav=speaker_wav,
            language=language,
            file_path=output_path,
        )
        if not os.path.exists(output_path):
            return {"success": False, "filename": None, "audio_path": None, "error": "No output produced."}
        return {
            "success": True,
            "filename": os.path.basename(output_path),
            "audio_path": output_path,
            "error": None,
        }
    except Exception as e:
        logger.exception("XTTS synthesis failed.")
        return {"success": False, "filename": None, "audio_path": None, "error": str(e)}

