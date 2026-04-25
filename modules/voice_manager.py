"""
Voice Manager — Manages named voice profiles for cloning.
Each voice profile has:
  - A name (e.g., "Adarsh", "MyVoice")
  - A folder of recorded WAV clips
  - A metadata.csv with transcriptions
  - (Optionally) a trained .onnx model
"""
import os
import json
import shutil
import logging
from datetime import datetime

import config

logger = logging.getLogger(__name__)

VOICES_DIR = os.path.join(config.BASE_DIR, "voices")
VOICES_INDEX = os.path.join(VOICES_DIR, "voices.json")
VOICE_MODEL_MARKER = "model.json"


def ensure_voices_dir():
    """Create voices directory if needed."""
    os.makedirs(VOICES_DIR, exist_ok=True)
    if not os.path.exists(VOICES_INDEX):
        _save_index({})


def _load_index():
    """Load the voices index file."""
    if os.path.exists(VOICES_INDEX):
        try:
            with open(VOICES_INDEX, "r") as f:
                content = f.read().strip()
                if not content:
                    return {}
                return json.loads(content)
        except Exception as e:
            logger.error(f"Error reading voices index: {e}")
            return {}
    return {}


def _save_index(index):
    """Save the voices index file."""
    os.makedirs(VOICES_DIR, exist_ok=True)
    with open(VOICES_INDEX, "w") as f:
        json.dump(index, f, indent=2)


def create_voice(name, description=""):
    """
    Create a new named voice profile.

    Args:
        name: Human-readable voice name (e.g., "Adarsh")
        description: Optional description

    Returns:
        dict with voice info.
    """
    # Create a safe folder name
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name).lower()
    voice_id = f"{safe_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    voice_dir = os.path.join(VOICES_DIR, voice_id)

    os.makedirs(os.path.join(voice_dir, "clips"), exist_ok=True)

    voice_info = {
        "id": voice_id,
        "name": name,
        "description": description,
        "created": datetime.now().isoformat(),
        "clips_count": 0,
        "has_model": False,
        "model_path": None,
        "status": "recording",  # recording, ready, training, trained
    }

    # Update index
    index = _load_index()
    index[voice_id] = voice_info
    _save_index(index)

    # Create empty metadata
    meta_path = os.path.join(voice_dir, "metadata.csv")
    with open(meta_path, "w") as f:
        pass  # Empty file

    logger.info(f"Created voice profile: {name} ({voice_id})")
    return voice_info


def delete_voice(voice_id):
    """Delete a voice profile and all its data."""
    index = _load_index()
    if voice_id in index:
        voice_dir = os.path.join(VOICES_DIR, voice_id)
        if os.path.exists(voice_dir):
            shutil.rmtree(voice_dir)
        del index[voice_id]
        _save_index(index)
        logger.info(f"Deleted voice profile: {voice_id}")
        return True
    return False


def _has_model_on_disk(voice_dir):
    """Check if a voice directory has any trained model artefact."""
    # model.json  — mock/XTTS marker written by set_voice_trained()
    if os.path.exists(os.path.join(voice_dir, VOICE_MODEL_MARKER)):
        return True
    # speaker_embedding.pt — real OpenVoice mode
    if os.path.exists(os.path.join(voice_dir, "speaker_embedding.pt")):
        return True
    return False


def list_voices():
    """List all voice profiles (self-healing: re-adds dirs missing from index)."""
    index = _load_index()

    # ── Filesystem scan: recover voices missing from the index ──
    if os.path.isdir(VOICES_DIR):
        for entry in os.listdir(VOICES_DIR):
            if entry == "voices.json" or entry.startswith("."):
                continue
            voice_dir = os.path.join(VOICES_DIR, entry)
            if not os.path.isdir(voice_dir):
                continue
            if entry not in index:
                # Re-build a minimal info dict from what's on disk
                clips_dir = os.path.join(voice_dir, "clips")
                clip_count = len([f for f in os.listdir(clips_dir) if f.endswith(".wav")]) if os.path.isdir(clips_dir) else 0
                has_model = _has_model_on_disk(voice_dir)
                model_p = os.path.join(voice_dir, VOICE_MODEL_MARKER) if has_model else None
                # Try to recover a human name from the dir name (strip timestamp suffix)
                recovered_name = "_".join(entry.split("_")[:-1]) or entry
                index[entry] = {
                    "id": entry,
                    "name": recovered_name,
                    "description": "",
                    "created": "",
                    "clips_count": clip_count,
                    "has_model": has_model,
                    "model_path": model_p,
                    "status": "trained" if has_model else "recording",
                }
                logger.info(f"Recovered voice from disk (was missing from index): {entry}")

    voices = []
    for vid, info in index.items():
        voice_dir = os.path.join(VOICES_DIR, vid)

        # Refresh clip count from disk
        clips_dir = os.path.join(voice_dir, "clips")
        if os.path.exists(clips_dir):
            clip_count = len([f for f in os.listdir(clips_dir) if f.endswith(".wav")])
            info["clips_count"] = clip_count

        # Check model artefacts (model.json OR speaker_embedding.pt)
        has_model = _has_model_on_disk(voice_dir)
        model_path = os.path.join(voice_dir, VOICE_MODEL_MARKER)
        info["has_model"] = has_model
        info["model_path"] = model_path if has_model else None
        info["status"] = "trained" if has_model else info.get("status", "recording")

        voices.append(info)

    # Persist refreshed data
    _save_index(index)
    return voices


def get_voice(voice_id):
    """Get a specific voice profile (also searches filesystem if missing from index)."""
    # Trigger the self-healing scan so the index is up-to-date
    list_voices()
    index = _load_index()
    if voice_id in index:
        info = index[voice_id]
        clips_dir = os.path.join(VOICES_DIR, voice_id, "clips")
        if os.path.exists(clips_dir):
            info["clips_count"] = len([f for f in os.listdir(clips_dir) if f.endswith(".wav")])
        voice_dir = os.path.join(VOICES_DIR, voice_id)
        info["has_model"] = _has_model_on_disk(voice_dir)
        return info
    return None


def add_clip_to_voice(voice_id, audio_data, original_filename=None, transcript=None):
    """
    Add a recorded clip to a voice profile.

    Args:
        voice_id: The voice profile ID.
        audio_data: File-like object with audio data.
        original_filename: Original filename.
        transcript: Pre-computed transcript (optional).

    Returns:
        dict with clip info.
    """
    from modules.transcriber import transcribe_audio
    import subprocess
    import tempfile

    index = _load_index()
    if voice_id not in index:
        return {"success": False, "error": "Voice profile not found."}

    voice_dir = os.path.join(VOICES_DIR, voice_id)
    clips_dir = os.path.join(voice_dir, "clips")
    os.makedirs(clips_dir, exist_ok=True)

    # Generate clip filename
    clip_num = len([f for f in os.listdir(clips_dir) if f.endswith(".wav")]) + 1
    clip_name = f"clip_{clip_num:04d}.wav"
    clip_path = os.path.join(clips_dir, clip_name)

    try:
        audio_bytes = audio_data.read()

        # Convert WebM to WAV if needed
        if original_filename and (original_filename.endswith(".webm") or original_filename.endswith(".ogg")):
            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name

            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-i", tmp_path,
                     "-ar", str(config.RECORDING_SAMPLE_RATE),
                     "-ac", "1", "-sample_fmt", "s16", clip_path],
                    capture_output=True, timeout=30
                )
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        else:
            with open(clip_path, "wb") as f:
                f.write(audio_bytes)

        if not os.path.exists(clip_path):
            return {"success": False, "error": "Failed to save audio clip."}

        # Transcribe
        if transcript is None:
            result = transcribe_audio(clip_path)
            transcript = result.get("text", "")

        # Append to voice metadata
        meta_path = os.path.join(voice_dir, "metadata.csv")
        with open(meta_path, "a", encoding="utf-8") as f:
            clean = transcript.replace("\n", " ").replace("|", " ").strip()
            f.write(f"{clip_name}|{clean}\n")

        # Update clip count in index
        clip_count = len([f for f in os.listdir(clips_dir) if f.endswith(".wav")])
        index[voice_id]["clips_count"] = clip_count
        _save_index(index)

        logger.info(f"Added clip {clip_name} to voice {voice_id}")

        return {
            "success": True,
            "clip_name": clip_name,
            "transcript": transcript,
            "clips_count": clip_count,
        }

    except Exception as e:
        logger.error(f"Error adding clip to voice: {e}")
        return {"success": False, "error": str(e)}


def get_voice_clips(voice_id):
    """Get all clips and transcriptions for a voice profile."""
    voice_dir = os.path.join(VOICES_DIR, voice_id)
    clips_dir = os.path.join(voice_dir, "clips")
    meta_path = os.path.join(voice_dir, "metadata.csv")

    clips = []

    # Load metadata
    meta_map = {}
    if os.path.exists(meta_path):
        with open(meta_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "|" in line:
                    parts = line.split("|", 1)
                    meta_map[parts[0]] = parts[1]

    # List clips
    if os.path.exists(clips_dir):
        for fname in sorted(os.listdir(clips_dir)):
            if fname.endswith(".wav"):
                fpath = os.path.join(clips_dir, fname)
                clips.append({
                    "filename": fname,
                    "size_kb": round(os.path.getsize(fpath) / 1024, 1),
                    "transcript": meta_map.get(fname, ""),
                })

    return clips


def get_voice_model_path(voice_id):
    """Get the model marker path for a trained voice (XTTS)."""
    model_path = os.path.join(VOICES_DIR, voice_id, VOICE_MODEL_MARKER)
    if os.path.exists(model_path):
        return model_path
    return None


def set_voice_trained(voice_id: str, reference_clip: str) -> bool:
    """Write model marker JSON pointing to the chosen reference clip."""
    index = _load_index()
    if voice_id not in index:
        return False

    voice_dir = os.path.join(VOICES_DIR, voice_id)
    os.makedirs(voice_dir, exist_ok=True)
    marker_path = os.path.join(voice_dir, VOICE_MODEL_MARKER)

    payload = {"backend": "xtts", "reference_clip": reference_clip}
    try:
        with open(marker_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to write voice marker: {e}")
        return False

    index[voice_id]["has_model"] = True
    index[voice_id]["model_path"] = marker_path
    index[voice_id]["status"] = "trained"
    _save_index(index)
    return True


def get_all_trained_voices():
    """Get all voices that have a trained model."""
    trained = []
    for voice in list_voices():
        if voice.get("has_model"):
            trained.append(voice)
    return trained


def update_voice_transcript(voice_id, clip_name, transcript):
    """Update the transcript of a specific clip."""
    voice_dir = os.path.join(VOICES_DIR, voice_id)
    meta_path = os.path.join(voice_dir, "metadata.csv")

    if not os.path.exists(meta_path):
        return False

    # Read all lines
    lines = []
    updated = False
    with open(meta_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip().startswith(f"{clip_name}|"):
                clean = transcript.replace("\n", " ").replace("|", " ").strip()
                lines.append(f"{clip_name}|{clean}\n")
                updated = True
            else:
                lines.append(line)

    if updated:
        with open(meta_path, "w", encoding="utf-8") as f:
            f.writelines(lines)

    return updated


def export_voice_dataset(voice_id):
    """
    Export a voice's clips + metadata in LJSpeech format for training.
    Returns the path to the voice directory.
    """
    voice_dir = os.path.join(VOICES_DIR, voice_id)
    if os.path.exists(voice_dir):
        return voice_dir
    return None
