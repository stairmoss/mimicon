"""
Module 2: Synthesizer - Piper TTS Engine
Supports multiple languages (English, Hindi, Malayalam).
Supports switching between default and custom cloned voice.
Uses Piper CLI/subprocess for lightweight ONNX inference.
"""
import os
import io
import wave
import json
import shutil
import logging
import subprocess
import tempfile
from pathlib import Path

import config
from modules.utils import generate_filename, enforce_temp_limit

logger = logging.getLogger(__name__)

# ─── Piper Binary Path ────────────────────────────────────────
_piper_binary = None


def _find_piper():
    """Locate the Piper binary."""
    global _piper_binary

    # Check if piper is in PATH
    piper_path = shutil.which("piper")
    if piper_path:
        _piper_binary = piper_path
        logger.info(f"Piper found at: {piper_path}")
        return

    # Check in local models directory
    local_piper = os.path.join(config.MODELS_DIR, "piper")
    if os.path.exists(local_piper) and os.access(local_piper, os.X_OK):
        _piper_binary = local_piper
        logger.info(f"Piper found at: {local_piper}")
        return

    # Check common install locations
    for path in ["/usr/bin/piper", "/usr/local/bin/piper", os.path.expanduser("~/.local/bin/piper")]:
        if os.path.exists(path):
            _piper_binary = path
            logger.info(f"Piper found at: {path}")
            return

    logger.warning(
        "Piper binary not found. TTS will be unavailable. "
        "Install from: https://github.com/rhasspy/piper/releases"
    )


def init_synthesizer():
    """Initialize the synthesizer - find Piper binary and verify models."""
    _find_piper()

    # Log available models
    available = get_available_voices()
    if available:
        logger.info(f"Available Piper voices: {', '.join(available)}")
    else:
        logger.warning("No Piper voice models found in models/ directory.")


def get_available_voices():
    """List all available voice models (built-in + custom)."""
    voices = []
    for lang_code, model_info in config.PIPER_MODELS.items():
        if os.path.exists(model_info["model"]):
            voices.append(f"{lang_code}: {model_info['name']}")

    if os.path.exists(config.CUSTOM_VOICE_MODEL):
        voices.append("custom: Custom Cloned Voice")

    return voices


def get_model_for_language(language_code, use_custom=False):
    """
    Get the model path and config for a given language.

    Args:
        language_code: 'en', 'hi', 'ml', or 'custom'
        use_custom: If True, use the custom cloned voice model.

    Returns:
        Tuple of (model_path, config_path) or (None, None) if not found.
    """
    if use_custom or language_code == "custom":
        if os.path.exists(config.CUSTOM_VOICE_MODEL):
            return config.CUSTOM_VOICE_MODEL, config.CUSTOM_VOICE_CONFIG
        else:
            logger.warning("Custom voice model not found.")
            return None, None

    if language_code in config.PIPER_MODELS:
        model_info = config.PIPER_MODELS[language_code]
        if os.path.exists(model_info["model"]):
            return model_info["model"], model_info["config"]
        else:
            logger.warning(
                f"Model file not found for {language_code}: {model_info['model']}"
            )
            return None, None

    logger.warning(f"Unknown language code: {language_code}")
    return None, None


def synthesize_speech(
    text,
    language_code="en",
    use_custom=False,
    speaker_id=None,
    custom_model_path=None,
    output_path=None,
):
    """
    Generate speech from text using Piper TTS.

    Args:
        text: Input text to synthesize.
        language_code: 'en', 'hi', 'ml', or 'custom'.
        use_custom: Use the custom cloned voice model.
        speaker_id: Optional speaker ID for multi-speaker models.
        custom_model_path: Direct path to a .onnx model (for trained voice profiles).

    Returns:
        dict with 'success', 'audio_path', 'filename', and 'error'.
    """
    global _piper_binary

    # If Piper is missing, we will force gTTS fallback below instead of failing immediately.
    # If a specific model path is provided (e.g., from a trained voice profile), use it directly
    if custom_model_path and os.path.exists(custom_model_path):
        model_path = custom_model_path
        config_path = custom_model_path + ".json"
    else:
        model_path, config_path = get_model_for_language(language_code, use_custom)

    if not _piper_binary:
        logger.warning(f"Piper binary not found. Forcing gTTS fallback for {language_code}.")
        model_path = None  # Force fallback logic

    if not model_path:
        # Fallback to gTTS for languages without local Piper models (like Tamil, Telugu, missing Indian languages)
        try:
            from gtts import gTTS
            logger.info(f"Piper model not found for {language_code}. Falling back to gTTS.")
            
            if output_path:
                out_path = output_path
                out_filename = os.path.basename(out_path)
            else:
                lang_label = language_code
                out_filename = generate_filename(prefix=f"tts_{lang_label}", ext="wav")
                out_path = os.path.join(config.TEMP_AUDIO_DIR, out_filename)
                
            tmp_mp3 = out_path.replace(".wav", ".mp3")
            tts = gTTS(text=text, lang=language_code)
            tts.save(tmp_mp3)
            
            # Convert to WAV with ffmpeg (22050 Hz to match Piper)
            subprocess.run(["ffmpeg", "-y", "-i", tmp_mp3, "-ar", "22050", out_path],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                           
            if os.path.exists(tmp_mp3):
                os.remove(tmp_mp3)
                
            enforce_temp_limit()
            return {
                "success": True,
                "audio_path": out_path,
                "filename": out_filename,
                "error": None,
            }
        except Exception as e:
            return {
                "success": False,
                "audio_path": None,
                "filename": None,
                "error": f"No model available for language: {language_code} and gTTS fallback failed: {e}",
            }

    # Output path/filename
    if output_path:
        out_path = output_path
        out_filename = os.path.basename(out_path)
    else:
        lang_label = "custom" if (use_custom or custom_model_path) else language_code
        out_filename = generate_filename(prefix=f"tts_{lang_label}", ext="wav")
        out_path = os.path.join(config.TEMP_AUDIO_DIR, out_filename)

    try:
        # Build Piper command
        cmd = [
            _piper_binary,
            "--model", model_path,
            "--output_file", out_path,
        ]

        if config_path and os.path.exists(config_path):
            cmd.extend(["--config", config_path])

        if speaker_id is not None:
            cmd.extend(["--speaker", str(speaker_id)])

        logger.info(f"Piper synthesizing: lang={language_code}, text_len={len(text)}")

        # Run Piper with text piped to stdin
        process = subprocess.run(
            cmd,
            input=text,
            capture_output=True,
            text=True,
            timeout=60,  # 60s timeout for i3
        )

        if process.returncode != 0:
            error_msg = process.stderr.strip() if process.stderr else "Unknown Piper error"
            logger.error(f"Piper error: {error_msg}")
            return {
                "success": False,
                "audio_path": None,
                "filename": None,
                "error": error_msg,
            }

        if not os.path.exists(out_path):
            return {
                "success": False,
                "audio_path": None,
                "filename": None,
                "error": "Piper did not produce output file.",
            }

        # Enforce temp file limits
        enforce_temp_limit()

        logger.info(f"TTS complete: {out_filename}")
        return {
            "success": True,
            "audio_path": out_path,
            "filename": out_filename,
            "error": None,
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "audio_path": None,
            "filename": None,
            "error": "Piper timed out (>60s). Text may be too long for i3.",
        }
    except Exception as e:
        logger.error(f"Synthesis error: {e}")
        return {
            "success": False,
            "audio_path": None,
            "filename": None,
            "error": str(e),
        }


def synthesize_to_bytes(text, language_code="en", use_custom=False):
    """
    Synthesize speech and return as bytes (for BytesIO/in-memory use).

    Returns:
        bytes or None
    """
    result = synthesize_speech(text, language_code, use_custom)
    if result["success"] and result["audio_path"]:
        try:
            with open(result["audio_path"], "rb") as f:
                audio_bytes = f.read()
            # Optionally remove the temp file to save disk
            os.unlink(result["audio_path"])
            return audio_bytes
        except Exception as e:
            logger.error(f"Error reading synthesized audio: {e}")
    return None


def get_model_info():
    """Get info about all available models for the frontend."""
    models = []
    for lang_code, model_info in config.PIPER_MODELS.items():
        models.append({
            "code": lang_code,
            "name": model_info["name"],
            "available": os.path.exists(model_info["model"]),
        })

    # Add gTTS supported Indian languages
    extra_languages = [
        {"code": "ta", "name": "Tamil (gTTS)"},
        {"code": "te", "name": "Telugu (gTTS)"},
        {"code": "kn", "name": "Kannada (gTTS)"},
        {"code": "mr", "name": "Marathi (gTTS)"},
        {"code": "bn", "name": "Bengali (gTTS)"},
    ]
    for lang in extra_languages:
        models.append({
            "code": lang["code"],
            "name": lang["name"],
            "available": True, # gTTS is always available online
        })

    models.append({
        "code": "custom",
        "name": "Custom Cloned Voice",
        "available": os.path.exists(config.CUSTOM_VOICE_MODEL),
    })

    return models
