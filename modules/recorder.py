"""
Module 1b: Recorder - Audio Recording Pipeline
Handles saving recorded audio blobs from the frontend,
converting to WAV, and triggering auto-transcription.
"""
import os
import io
import wave
import logging
import subprocess
import tempfile

import config
from modules.utils import generate_filename, append_metadata
from modules.transcriber import transcribe_audio

logger = logging.getLogger(__name__)


def save_recording(audio_data, original_filename=None):
    """
    Save a recording blob from the frontend.

    Args:
        audio_data: File-like object (from request.files).
        original_filename: Original filename from the upload.

    Returns:
        dict with 'success', 'filename', 'path', 'transcript'.
    """
    filename = generate_filename(prefix="clip", ext="wav")
    raw_path = os.path.join(config.DATASET_RAW_DIR, filename)

    try:
        # Save raw audio
        audio_bytes = audio_data.read()

        # If the audio is webm (from browser), convert to WAV using ffmpeg
        if original_filename and original_filename.endswith(".webm"):
            raw_path = _convert_webm_to_wav(audio_bytes, filename)
        else:
            with open(raw_path, "wb") as f:
                f.write(audio_bytes)

        if not os.path.exists(raw_path):
            return {
                "success": False,
                "filename": None,
                "path": None,
                "transcript": None,
                "error": "Failed to save audio file.",
            }

        file_size = os.path.getsize(raw_path)
        logger.info(f"Saved recording: {filename} ({file_size} bytes)")

        # Auto-transcribe using Faster-Whisper
        transcript_result = transcribe_audio(raw_path)
        transcript = transcript_result.get("text", "")

        # Append to metadata.csv
        if transcript and transcript != "[Whisper model not loaded]":
            append_metadata(filename, transcript)

        return {
            "success": True,
            "filename": filename,
            "path": raw_path,
            "transcript": transcript,
            "error": None,
        }

    except Exception as e:
        logger.error(f"Error saving recording: {e}")
        return {
            "success": False,
            "filename": None,
            "path": None,
            "transcript": None,
            "error": str(e),
        }


def _convert_webm_to_wav(audio_bytes, output_filename):
    """
    Convert WebM audio bytes to WAV format using ffmpeg.
    This is necessary because browsers record in WebM/Opus format.
    """
    wav_path = os.path.join(config.DATASET_RAW_DIR, output_filename)

    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        cmd = [
            "ffmpeg", "-y",
            "-i", tmp_path,
            "-ar", str(config.RECORDING_SAMPLE_RATE),
            "-ac", "1",
            "-sample_fmt", "s16",
            wav_path,
        ]
        subprocess.run(cmd, capture_output=True, timeout=30)
        logger.info(f"Converted WebM to WAV: {output_filename}")

    except FileNotFoundError:
        logger.warning("ffmpeg not found — saving raw audio without conversion.")
        # Fallback: save raw bytes
        with open(wav_path, "wb") as f:
            f.write(audio_bytes)

    except Exception as e:
        logger.error(f"Conversion error: {e}")
        with open(wav_path, "wb") as f:
            f.write(audio_bytes)

    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    return wav_path


def get_recordings():
    """List all recordings in the dataset."""
    recordings = []
    if os.path.exists(config.DATASET_RAW_DIR):
        for fname in sorted(os.listdir(config.DATASET_RAW_DIR)):
            if fname.endswith(".wav"):
                fpath = os.path.join(config.DATASET_RAW_DIR, fname)
                recordings.append({
                    "filename": fname,
                    "size_kb": round(os.path.getsize(fpath) / 1024, 1),
                })
    return recordings
