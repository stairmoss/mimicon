"""
Utility functions for memory management, cleanup, and audio helpers.
"""
import os
import gc
import glob
import shutil
import logging
from datetime import datetime

import config

logger = logging.getLogger(__name__)


def ensure_directories():
    """Create all required directories on startup."""
    dirs = [
        config.DATASET_RAW_DIR,
        config.DATASET_WAVS_DIR,
        config.MODELS_DIR,
        config.TEMP_AUDIO_DIR,
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    logger.info("All directories ensured.")


def cleanup_temp_audio():
    """Clear the temp_audio folder to free disk space on startup."""
    if not config.CLEANUP_ON_STARTUP:
        return
    if os.path.exists(config.TEMP_AUDIO_DIR):
        count = len(os.listdir(config.TEMP_AUDIO_DIR))
        if count > 0:
            shutil.rmtree(config.TEMP_AUDIO_DIR)
            os.makedirs(config.TEMP_AUDIO_DIR, exist_ok=True)
            logger.info(f"Cleaned up {count} temp audio files on startup.")


def enforce_temp_limit():
    """Remove oldest temp files if count exceeds threshold."""
    files = glob.glob(os.path.join(config.TEMP_AUDIO_DIR, "*.wav"))
    if len(files) > config.MAX_TEMP_FILES:
        files.sort(key=os.path.getmtime)
        to_remove = files[: len(files) - config.MAX_TEMP_FILES]
        for f in to_remove:
            try:
                os.remove(f)
            except OSError:
                pass
        logger.info(f"Pruned {len(to_remove)} old temp files.")


def generate_filename(prefix="clip", ext="wav"):
    """Generate a timestamped filename."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return f"{prefix}_{ts}.{ext}"


def get_memory_usage_mb():
    """Get current process memory usage in MB (Linux)."""
    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return usage.ru_maxrss / 1024  # Convert KB to MB
    except ImportError:
        return -1


def force_gc():
    """Force garbage collection to free memory."""
    collected = gc.collect()
    logger.debug(f"GC collected {collected} objects.")
    return collected


def append_metadata(filename, transcript):
    """Append a filename|transcript entry to metadata.csv."""
    os.makedirs(os.path.dirname(config.METADATA_FILE), exist_ok=True)
    with open(config.METADATA_FILE, "a", encoding="utf-8") as f:
        # Strip newlines from transcript
        clean = transcript.replace("\n", " ").replace("\r", "").strip()
        f.write(f"{filename}|{clean}\n")
    logger.info(f"Metadata appended: {filename}")


def get_metadata_entries():
    """Read all metadata entries."""
    entries = []
    if os.path.exists(config.METADATA_FILE):
        with open(config.METADATA_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "|" in line:
                    parts = line.split("|", 1)
                    entries.append({"filename": parts[0], "transcript": parts[1]})
    return entries
