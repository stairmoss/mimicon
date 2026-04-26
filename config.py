"""
Voice Clone System - Configuration
Optimized for i3 CPU / 4GB RAM environments.
"""
import os

# ─── Base Paths ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_RAW_DIR = os.path.join(BASE_DIR, "dataset", "raw")
DATASET_WAVS_DIR = os.path.join(BASE_DIR, "dataset", "wavs")
MODELS_DIR = os.path.join(BASE_DIR, "models")
TEMP_AUDIO_DIR = os.path.join(BASE_DIR, "temp_audio")
METADATA_FILE = os.path.join(BASE_DIR, "dataset", "metadata.csv")

# ─── Faster-Whisper (STT) ────────────────────────────────────
WHISPER_MODEL_SIZE = "tiny.en"        # ~150MB RAM
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"         # Drastically reduces RAM
WHISPER_BEAM_SIZE = 1                 # Faster on low-end CPUs
WHISPER_VAD_FILTER = True             # Skip silence for speed

# ─── Piper TTS ────────────────────────────────────────────────
# Default models per language (medium quality for i3 balance)
PIPER_MODELS = {
    "en": {
        "name": "en_US-lessac-medium",
        "model": os.path.join(MODELS_DIR, "en_US-lessac-medium.onnx"),
        "config": os.path.join(MODELS_DIR, "en_US-lessac-medium.onnx.json"),
    },
    "hi": {
        "name": "hi_IN-swara-medium",
        "model": os.path.join(MODELS_DIR, "hi_IN-swara-medium.onnx"),
        "config": os.path.join(MODELS_DIR, "hi_IN-swara-medium.onnx.json"),
    },
    "ml": {
        "name": "ml-msc-medium",
        "model": os.path.join(MODELS_DIR, "ml-msc-medium.onnx"),
        "config": os.path.join(MODELS_DIR, "ml-msc-medium.onnx.json"),
    },
}

# Custom cloned voice (user fine-tuned .onnx)
CUSTOM_VOICE_MODEL = os.path.join(MODELS_DIR, "custom_voice.onnx")
CUSTOM_VOICE_CONFIG = os.path.join(MODELS_DIR, "custom_voice.onnx.json")

# ─── Audio Settings ──────────────────────────────────────────
SAMPLE_RATE = 22050                   # Piper default
RECORDING_SAMPLE_RATE = 16000         # Whisper expects 16kHz
MAX_RECORDING_SECONDS = 15            # Cap clip length
AUDIO_FORMAT = "wav"

# ─── Server ──────────────────────────────────────────────────
HOST = "0.0.0.0"
PORT = 3000
DEBUG = False                         # Waitress doesn't use this

# ─── Memory Management ──────────────────────────────────────
MAX_TEMP_FILES = 50                   # Auto-cleanup threshold
CLEANUP_ON_STARTUP = True             # Clear temp_audio on boot
USE_BYTESIO_FOR_SHORT_CLIPS = True    # < 5s clips use memory
SHORT_CLIP_THRESHOLD_SECONDS = 5
