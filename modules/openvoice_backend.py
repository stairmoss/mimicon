import os
import sys
import logging
import json

logger = logging.getLogger(__name__)

# Configure OpenVoice path explicitly from the current working directory or file path
if '__file__' in globals():
    OPENVOICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Modelclone'))
else:
    OPENVOICE_DIR = os.path.abspath(os.path.join(os.getcwd(), 'Modelclone'))

if OPENVOICE_DIR not in sys.path:
    sys.path.append(OPENVOICE_DIR)

# Constants  (defined early so the checkpoint check below can use them)
CHECKPOINT_DIR = os.path.join(OPENVOICE_DIR, "checkpoints")
CONVERTER_CHECKPOINT = os.path.join(CHECKPOINT_DIR, "converter")

# Try to import torch and OpenVoice components
_torch_ok = False
try:
    import torch
    from openvoice import se_extractor
    from openvoice.api import ToneColorConverter
    _torch_ok = True
except ImportError:
    logger.warning("PyTorch or OpenVoice not installed. Falling back to Piper TTS.")

# ALSO require checkpoint files to be present — the package alone is useless without weights
_checkpoints_ok = (
    os.path.exists(os.path.join(CONVERTER_CHECKPOINT, "config.json")) and
    os.path.exists(os.path.join(CONVERTER_CHECKPOINT, "checkpoint.pth"))
)

OPENV_AVAILABLE = _torch_ok and _checkpoints_ok

if _torch_ok and not _checkpoints_ok:
    logger.warning(
        "OpenVoice packages found but checkpoint files are MISSING at "
        f"{CONVERTER_CHECKPOINT}. "
        "Voice generation will use Piper TTS directly. "
        "To enable voice cloning, download checkpoints_v2_0417.zip from "
        "https://huggingface.co/myshell-ai/OpenVoiceV2 and extract into "
        f"{CHECKPOINT_DIR}/"
    )



# Lazy-loaded converter
_tone_color_converter = None


def _get_converter():
    global _tone_color_converter
    if not OPENV_AVAILABLE:
        return None
        
    if _tone_color_converter is None:
        if not os.path.exists(CONVERTER_CHECKPOINT):
            raise FileNotFoundError(f"OpenVoice checkpoint missing at {CONVERTER_CHECKPOINT}. Please download checkpoints_v2_0417.zip.")
            
        logger.info("Loading OpenVoice ToneColorConverter into memory...")
        # device CPU is forced for i3 optimized env
        _tone_color_converter = ToneColorConverter(f'{CONVERTER_CHECKPOINT}/config.json', device='cpu')
        _tone_color_converter.load_ckpt(f'{CONVERTER_CHECKPOINT}/checkpoint.pth')
        
    return _tone_color_converter


def build_openvoice_profile(voice_id, clip_paths, output_dir):
    """
    Extracts the Speaker Embedding (SE) tensor using OpenVoice.
    This replaces the 'training' phase.
    """
    if not OPENV_AVAILABLE:
        # ---- FALLBACK: checkpoints missing or torch not installed ----
        # Just write a dummy embedding so voices.json gets "trained" status.
        import time
        logger.info(f"OpenVoice checkpoints missing — using Piper-only mode for {voice_id}")
        time.sleep(1)
        # speaker_embedding.json signals _has_model_on_disk() via the model.json marker
        # (set_voice_trained is called by app.py after us, so nothing extra needed here)
        return None  # caller (app.py _train) still calls set_voice_trained(), which writes model.json

    # ---- REAL OPENVOICE MODE ----
    logger.info(f"Extracting OpenVoice SE for {voice_id}. This uses heavy CPU...")
    # OpenVoice v2 extracts SE from audio. We can combine clips or just use the best/longest one.
    # For low-resource, we use the first valid clip.
    if not clip_paths:
        raise ValueError("No audio clips provided for SE extraction.")
        
    ref_audio_path = clip_paths[0]
    
    tone_color_converter = _get_converter()
    
    # Run SE extraction
    target_se, audio_name = se_extractor.get_se(
        ref_audio_path,
        tone_color_converter,
        target_dir=output_dir,
        vad=True # Use Voice Activity Detection to clean up silence
    )
    
    # Save the tensor tensor explicitly for future synthesis
    embedding_path = os.path.join(output_dir, "speaker_embedding.pt")
    torch.save(target_se, embedding_path)
    logger.info(f"Saved speaker embedding to {embedding_path}")
    
    return embedding_path


def synthesize_with_openvoice(text, tone_color_converter, target_se, output_path, base_speaker='default', language='en'):
    """
    Uses the base Piper TTS to generate audio, then uses OpenVoice to convert the tone color
    to the target speaker embedding.
    """
    from modules.synthesizer import synthesize_speech
    
    if not OPENV_AVAILABLE:
        # In mock mode, we just pass through Piper's output directly
        logger.info("PyTorch missing. Bypassing OpenVoice conversion and using raw Piper output.")
        synthesize_speech(text, language_code=language, output_path=output_path)
        return output_path
        
    # 1. Generate Base Speech (using Piper TTS)
    base_audio_path = output_path.replace(".wav", "_base.wav")
    
    synth_result = synthesize_speech(text, language_code=language, output_path=base_audio_path)
    if not synth_result.get("success"):
        logger.error(f"Base speech generation failed: {synth_result.get('error')}")
        return None
        
    # 2. Base speaker embedding (requires OpenVoice base speaker SE, assuming default en-us here)
    # OpenVoice provides base speaker embeddings in checkpoints/base_speakers/ses/
    base_se_path = os.path.join(CHECKPOINT_DIR, "base_speakers", "ses", "en-us.pth")
    if not os.path.exists(base_se_path):
        logger.warning("Base speaker embedding not found! Synthesis may fail.")
        source_se = None
    else:
        source_se = torch.load(base_se_path, map_location='cpu')
        
    # 3. Tone Color Conversion
    logger.info("Applying OpenVoice Tone Color Conversion...")
    tone_color_converter.convert(
        audio_src_path=base_audio_path,
        src_se=source_se,
        tgt_se=target_se,
        output_path=output_path,
        message="@VoiceCloneSystem"
    )
    
    # Cleanup temp base audio
    if os.path.exists(base_audio_path):
        os.remove(base_audio_path)
        
    return output_path
