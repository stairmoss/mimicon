"""
Voice Clone System - Flask Application
Optimized for i3 CPU / 4GB RAM environments.

Models are loaded ONCE at startup (not per-request).
Uses Waitress as production WSGI server.
"""
import os
import sys
import logging
from flask import (
    Flask, render_template, request, jsonify,
    send_file, send_from_directory
)

import config
from modules.utils import (
    ensure_directories, cleanup_temp_audio,
    get_metadata_entries, get_memory_usage_mb, force_gc
)
from modules.transcriber import init_whisper, transcribe_audio
from modules.synthesizer import init_synthesizer, synthesize_speech, get_model_info
from modules.recorder import save_recording, get_recordings
from modules.voice_manager import (
    ensure_voices_dir, create_voice, delete_voice, list_voices,
    get_voice, add_clip_to_voice, get_voice_clips,
    get_all_trained_voices, update_voice_transcript, export_voice_dataset,
    set_voice_trained
)
from modules.xtts_backend import init_xtts, xtts_available, xtts_status, synthesize_xtts_to_file

# ─── Logging ──────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)-18s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("voice_clone")

# ─── Flask App ────────────────────────────────────────────────
app = Flask(
    __name__,
    static_folder="static",
    template_folder="templates",
)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB upload limit


# ═══════════════════════════════════════════════════════════════
# STARTUP - Load models once
# ═══════════════════════════════════════════════════════════════
def startup():
    """Run all initialization tasks."""
    logger.info("=" * 60)
    logger.info("  VOICE CLONE SYSTEM - Starting Up")
    logger.info("  Optimized for i3 CPU / 4GB RAM")
    logger.info("=" * 60)

    # 1. Create directories
    ensure_directories()
    ensure_voices_dir()

    # 2. Clean temp folder (prevent SSD swap issues)
    cleanup_temp_audio()

    # 3. Load Whisper model (singleton, ~150MB)
    logger.info("Loading STT engine (Faster-Whisper tiny.en/int8)...")
    init_whisper()

    # 4. Initialize Piper TTS
    logger.info("Initializing TTS engine (Piper ONNX)...")
    init_synthesizer()

    # 4b. Initialize XTTS cloning in background (download can be slow)
    try:
        import threading
        logger.info("Initializing voice cloning engine (XTTS via coqui-tts) in background...")
        t = threading.Thread(target=init_xtts, kwargs={}, daemon=True)
        t.start()
    except Exception as e:
        logger.warning(f"XTTS background init failed: {e}")

    # 5. Report memory usage
    mem = get_memory_usage_mb()
    if mem > 0:
        logger.info(f"Startup complete. Memory usage: {mem:.0f} MB")
    else:
        logger.info("Startup complete.")

    logger.info("=" * 60)


# ═══════════════════════════════════════════════════════════════
# ROUTES - Pages
# ═══════════════════════════════════════════════════════════════
@app.route("/")
def index():
    """Main UI page."""
    return render_template("index.html")


# ═══════════════════════════════════════════════════════════════
# API - Voice Profiles (NEW — Named Voice Management)
# ═══════════════════════════════════════════════════════════════
@app.route("/api/voices", methods=["GET"])
def api_list_voices():
    """List all voice profiles."""
    voices = list_voices()
    return jsonify({"voices": voices})


@app.route("/api/voices", methods=["POST"])
def api_create_voice():
    """Create a new named voice profile."""
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    description = data.get("description", "").strip()

    if not name:
        return jsonify({"success": False, "error": "Voice name is required."}), 400

    voice = create_voice(name, description)
    return jsonify({"success": True, "voice": voice})


@app.route("/api/voices/<voice_id>", methods=["GET"])
def api_get_voice(voice_id):
    """Get a specific voice profile."""
    voice = get_voice(voice_id)
    if not voice:
        return jsonify({"success": False, "error": "Voice not found."}), 404
    clips = get_voice_clips(voice_id)
    return jsonify({"success": True, "voice": voice, "clips": clips})


@app.route("/api/voices/<voice_id>", methods=["DELETE"])
def api_delete_voice(voice_id):
    """Delete a voice profile."""
    if delete_voice(voice_id):
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Voice not found."}), 404


@app.route("/api/voices/<voice_id>/record", methods=["POST"])
def api_record_to_voice(voice_id):
    """Record a clip directly to a voice profile."""
    voice = get_voice(voice_id)
    if not voice:
        return jsonify({"success": False, "error": "Voice not found."}), 404

    if "audio" not in request.files:
        return jsonify({"success": False, "error": "No audio file received."}), 400

    audio_file = request.files["audio"]
    result = add_clip_to_voice(voice_id, audio_file, audio_file.filename)
    return jsonify(result)


@app.route("/api/voices/<voice_id>/clips/<clip_name>/audio")
def api_voice_clip_audio(voice_id, clip_name):
    """Serve a voice clip audio file."""
    clips_dir = os.path.join(config.BASE_DIR, "voices", voice_id, "clips")
    return send_from_directory(clips_dir, clip_name, mimetype="audio/wav")


@app.route("/api/voices/<voice_id>/transcript", methods=["PUT"])
def api_update_transcript(voice_id):
    """Update a clip's transcript."""
    data = request.get_json(silent=True) or {}
    clip_name = data.get("clip_name", "")
    transcript = data.get("transcript", "")

    if not clip_name:
        return jsonify({"success": False, "error": "clip_name required."}), 400

    updated = update_voice_transcript(voice_id, clip_name, transcript)
    return jsonify({"success": updated})


@app.route("/api/voices/<voice_id>/export", methods=["GET"])
def api_export_voice(voice_id):
    """Get export path for voice dataset."""
    voice_dir = export_voice_dataset(voice_id)
    if voice_dir:
        return jsonify({"success": True, "path": voice_dir})
    return jsonify({"success": False, "error": "Voice not found."}), 404


@app.route("/api/voices/trained", methods=["GET"])
def api_trained_voices():
    """Get list of voices with trained models (for synthesis dropdown)."""
    trained = get_all_trained_voices()
    return jsonify({"voices": trained})


@app.route("/api/voices/<voice_id>/train", methods=["POST"])
def api_train_voice(voice_id):
    """Start background training for a voice."""
    voice = get_voice(voice_id)
    if not voice:
        return jsonify({"success": False, "error": "Voice not found."}), 404
        
    if voice.get("clips_count", 0) < 1:
        return jsonify({"success": False, "error": "Please record at least 1 clip before training."}), 400

    # Select the best reference clip
    clips = get_voice_clips(voice_id)
    if not clips:
        return jsonify({"success": False, "error": "No clips found."}), 400

    voice_clips_dir = os.path.join(config.BASE_DIR, "voices", voice_id, "clips")
    clips_sorted = sorted(clips, key=lambda c: c.get("size_kb", 0), reverse=True)
    ref_clip = os.path.join(voice_clips_dir, clips_sorted[0]["filename"])

    from modules.voice_manager import _load_index, _save_index, VOICES_DIR
    idx = _load_index()
    if voice_id in idx:
        idx[voice_id]["status"] = "training"
        _save_index(idx)

    import threading
    def _train():
        try:
            from modules.openvoice_backend import build_openvoice_profile
            out_dir = os.path.join(VOICES_DIR, voice_id)
            build_openvoice_profile(voice_id, [ref_clip], out_dir)
            set_voice_trained(voice_id, ref_clip)
        except Exception as e:
            logger.error(f"background training failed: {e}")
            idx2 = _load_index()
            if voice_id in idx2:
                idx2[voice_id]["status"] = "error"
                _save_index(idx2)

    threading.Thread(target=_train, daemon=True).start()

    return jsonify({"success": True, "message": "High-accuracy OpenVoice model building started in background."})


@app.route("/api/voices/<voice_id>/status", methods=["GET"])
def api_voice_status(voice_id):
    """Check the status of a voice profile (useful for polling during training)."""
    voice = get_voice(voice_id)
    if not voice:
        return jsonify({"success": False, "error": "Voice not found."}), 404
        
    return jsonify({"success": True, "status": voice.get("status", "recording")})


# ═══════════════════════════════════════════════════════════════
# API - Recording (Legacy — still works for quick recordings)
# ═══════════════════════════════════════════════════════════════
@app.route("/api/record", methods=["POST"])
def api_record():
    """
    Save a recorded audio clip and auto-transcribe it.
    Expects multipart/form-data with 'audio' file field.
    Optionally 'voice_id' to attach to a voice profile.
    """
    if "audio" not in request.files:
        return jsonify({"success": False, "error": "No audio file received."}), 400

    voice_id = request.form.get("voice_id")

    # If voice_id provided, save to the voice profile
    if voice_id:
        audio_file = request.files["audio"]
        result = add_clip_to_voice(voice_id, audio_file, audio_file.filename)
        return jsonify(result)

    # Legacy: save to dataset/raw/
    audio_file = request.files["audio"]
    result = save_recording(audio_file, audio_file.filename)
    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


@app.route("/api/recordings", methods=["GET"])
def api_recordings():
    """List all recorded clips and their metadata."""
    recordings = get_recordings()
    metadata = get_metadata_entries()

    # Merge transcripts into recordings
    meta_map = {m["filename"]: m["transcript"] for m in metadata}
    for rec in recordings:
        rec["transcript"] = meta_map.get(rec["filename"], "")

    return jsonify({
        "recordings": recordings,
        "total": len(recordings),
    })


# ═══════════════════════════════════════════════════════════════
# API - Transcription
# ═══════════════════════════════════════════════════════════════
@app.route("/api/transcribe", methods=["POST"])
def api_transcribe():
    """
    Transcribe an uploaded audio file.
    Expects multipart/form-data with 'audio' file field.
    """
    if "audio" not in request.files:
        return jsonify({"success": False, "error": "No audio file received."}), 400

    audio_file = request.files["audio"]
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        audio_file.save(tmp.name)
        tmp_path = tmp.name

    try:
        result = transcribe_audio(tmp_path)
        return jsonify({"success": True, **result})
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


# ═══════════════════════════════════════════════════════════════
# API - Voice Generation (TTS)
# ═══════════════════════════════════════════════════════════════
@app.route("/api/generate-voice", methods=["POST"])
def api_generate_voice():
    """
    Generate speech from text using Piper TTS.

    JSON body:
        text: str - The text to speak.
        language: str - Language code ('en', 'hi', 'ml', 'custom').
        use_custom: bool - Use custom cloned voice (optional).
        voice_id: str - Use a specific trained voice profile (optional).
    """
    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    language = data.get("language", "en")
    use_custom = data.get("use_custom", False)
    voice_id = data.get("voice_id")

    if not text:
        return jsonify({"success": False, "error": "No text provided."}), 400

    if len(text) > 5000:
        return jsonify({
            "success": False,
            "error": "Text too long (max 5000 chars). Split into smaller chunks for i3."
        }), 400

    # If a voice_id is specified, use cloning
    if voice_id:
        from modules.voice_manager import get_voice_model_path, VOICES_DIR
        marker_path = get_voice_model_path(voice_id)
        if not marker_path:
            return jsonify({
                "success": False,
                "error": "This voice isn't ready yet. Record at least 1 clip and click “Build Model”.",
            }), 400

        import uuid
        from modules.openvoice_backend import synthesize_with_openvoice, OPENV_AVAILABLE, _get_converter
        
        # Priority 1: Full OpenVoice cloning (needs checkpoints downloaded)
        if OPENV_AVAILABLE:
            output_filename = f"ov_{uuid.uuid4().hex[:8]}.wav"
            output_path = os.path.join(config.TEMP_AUDIO_DIR, output_filename)
            import torch
            try:
                converter = _get_converter()
                se_path = os.path.join(VOICES_DIR, voice_id, "speaker_embedding.pt")
                if not os.path.exists(se_path):
                    return jsonify({"success": False, "error": "Model embedding missing. Re-train the voice instance."}), 400
                target_se = torch.load(se_path, map_location='cpu')
                
                result_path = synthesize_with_openvoice(text, converter, target_se, output_path, base_speaker='default', language=language)
                if result_path is None:
                    return jsonify({"success": False, "error": "OpenVoice synthesis failed internally."}), 500
                    
                result = {"success": True, "filename": output_filename}
            except Exception as e:
                logger.error(f"OpenVoice synthesis error: {e}")
                return jsonify({"success": False, "error": str(e)}), 500
                
        # Priority 2: XTTS cloning
        elif xtts_available():
            import json as _json
            try:
                with open(marker_path, "r", encoding="utf-8") as f:
                    marker = _json.load(f)
                ref_clip = marker.get("reference_clip")
            except Exception:
                ref_clip = None

            output_filename = f"xtts_{uuid.uuid4().hex[:8]}.wav"
            output_path = os.path.join(config.TEMP_AUDIO_DIR, output_filename)

            result = synthesize_xtts_to_file(
                text=text,
                speaker_wav=ref_clip,
                language=language,
                output_path=output_path,
            )
            
        # Priority 3: Piper TTS fallback (no cloning, but ALWAYS works)
        else:
            logger.warning("No cloning engine available — falling back to Piper TTS.")
            result = synthesize_speech(text, language, use_custom=False)
            
    else:
        # Default (non-cloned) voice uses Piper
        result = synthesize_speech(text, language, use_custom)

    if result["success"]:
        return jsonify({
            "success": True,
            "filename": result["filename"],
            "audio_url": f"/api/audio/{result['filename']}",
        })
    else:
        return jsonify({"success": False, "error": result["error"]}), 500


@app.route("/api/audio/<filename>")
def api_serve_audio(filename):
    """Serve a generated audio file."""
    return send_from_directory(
        config.TEMP_AUDIO_DIR,
        filename,
        mimetype="audio/wav",
    )


@app.route("/api/recording-audio/<filename>")
def api_serve_recording(filename):
    """Serve a recorded audio clip for playback."""
    return send_from_directory(
        config.DATASET_RAW_DIR,
        filename,
        mimetype="audio/wav",
    )


# ═══════════════════════════════════════════════════════════════
# API - System Info
# ═══════════════════════════════════════════════════════════════
@app.route("/api/models", methods=["GET"])
def api_models():
    """List available voice models."""
    return jsonify({"models": get_model_info()})


@app.route("/api/status", methods=["GET"])
def api_status():
    """System health check."""
    mem = get_memory_usage_mb()
    voices = list_voices()
    return jsonify({
        "status": "ok",
        "memory_mb": round(mem, 1) if mem > 0 else "N/A",
        "recordings_count": len(get_recordings()),
        "voices_count": len(voices),
        "models": get_model_info(),
        "xtts": xtts_status(),
    })


# ═══════════════════════════════════════════════════════════════
# API - Process (Combined STT + TTS Pipeline)
# ═══════════════════════════════════════════════════════════════
@app.route("/process", methods=["POST"])
def process_audio():
    """
    Full pipeline: Receive audio → Transcribe → Synthesize → Return.
    """
    if "audio" not in request.files:
        return jsonify({"success": False, "error": "No audio file received."}), 400

    audio_file = request.files["audio"]
    language = request.form.get("language", "en")

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        audio_file.save(tmp.name)
        tmp_path = tmp.name

    try:
        # Step 1: Transcribe (and translate if spoken language != target language)
        transcript = transcribe_audio(tmp_path, language=language)
        text = transcript.get("text", "")

        if not text or text.startswith("["):
            return jsonify({
                "success": False,
                "error": f"Transcription failed: {text}",
                "transcript": text,
            }), 500

        # Step 2: Synthesize
        synth_result = synthesize_speech(text, language)

        if synth_result["success"]:
            return jsonify({
                "success": True,
                "transcript": text,
                "filename": synth_result["filename"],
                "audio_url": f"/api/audio/{synth_result['filename']}",
            })
        else:
            return jsonify({
                "success": False,
                "transcript": text,
                "error": synth_result["error"],
            }), 500

    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        force_gc()


# ═══════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    startup()

    # Use Waitress if available (much more stable for low-resource setups)
    try:
        from waitress import serve
        logger.info(f"Starting Waitress server on http://{config.HOST}:{config.PORT}")
        serve(app, host=config.HOST, port=config.PORT, threads=2)
    except ImportError:
        logger.warning("Waitress not installed. Falling back to Flask dev server.")
        logger.warning("For production, install: pip install waitress")
        app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
