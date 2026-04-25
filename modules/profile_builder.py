import time
import os
import shutil
import json
import logging
from modules.voice_manager import _load_index, _save_index, VOICES_DIR, get_voice_clips
import config
from modules.openvoice_backend import build_openvoice_profile, OPENV_AVAILABLE

logger = logging.getLogger(__name__)

def build_voice_background(voice_id):
    index = _load_index()
    if voice_id not in index:
        return
    
    # Set status to training
    index[voice_id]["status"] = "training"
    _save_index(index)
    
    logger.info(f"Started profile building for voice {voice_id}")
    
    voice_dir = os.path.join(VOICES_DIR, voice_id)
    clips = get_voice_clips(voice_id)
    
    if not clips:
        logger.error(f"No clips found for voice {voice_id}")
        index = _load_index()
        index[voice_id]["status"] = "error"
        _save_index(index)
        return
        
    clip_paths = [os.path.join(voice_dir, "clips", c['filename']) for c in clips if c['filename'].endswith('.wav')]
    
    success = False
    model_path = None
    
    try:
        # Build Profile (Extract SE via OpenVoice)
        model_path = build_openvoice_profile(voice_id, clip_paths, voice_dir)
        success = True
    except Exception as e:
        logger.error(f"Failed to build voice profile: {e}")
            
    # Refresh index because it might have been modified by recordings
    index = _load_index()
    if success and model_path:
        index[voice_id]["has_model"] = True
        index[voice_id]["model_path"] = model_path
        index[voice_id]["status"] = "trained"
        logger.info(f"Profile building completed for voice {voice_id}")
    else:
        index[voice_id]["status"] = "error"
        logger.error(f"Profile building failed for voice {voice_id}")
        
    _save_index(index)
