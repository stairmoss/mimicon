# Voice Clone — AI Voice Studio

This project gives you a working web app where you can:

- Record your voice in the browser (mic)
- Save clips into a **named voice profile**
- Type text and generate speech:
  - **Default voice** (fast, Piper)
  - **Cloned voice** (XTTS voice cloning using your recorded clip)

### Note
-**accurate** : this is only 68% accurate only for more accuracy try using quality mic's


## Tech stack (what is used, and why)

### Backend (Python)
- **Flask**: HTTP API + serves the web UI (`/`, `/api/...`)
- **Waitress**: production WSGI server (more stable than Flask dev server)
- **Faster-Whisper**: speech-to-text (transcribes your recorded clips)
- **Piper (binary)**: fast default text-to-speech (non-cloned “default voice”)
- **coqui-tts (XTTS-v2)**: voice cloning TTS (takes a reference voice clip + your text)
- **ffmpeg**: converts browser audio (`.webm` / Opus) into clean mono WAV for processing

### Frontend (browser)
- **HTML/CSS/JS**: single-page UI in `templates/index.html` + `static/`
- **MediaRecorder API**: records microphone audio inside the browser

### Storage (folders on disk)
- `voices/<voice_id>/clips/*.wav`: your recorded clips per voice profile
- `voices/<voice_id>/metadata.csv`: transcripts for those clips
- `voices/<voice_id>/model.json`: “trained/ready marker” pointing to the chosen reference clip
- `temp_audio/*.wav`: generated audio output files

## What you need (requirements)

- **Python**: 3.12 (your repo already has a `venv/`)
- **ffmpeg** installed (used to convert browser WebM → WAV)
- **Internet** (first run only) to download:
  - Faster-Whisper tiny model
  - XTTS-v2 model (for cloning)

## Quick start (run the app)

```bash
cd /home/adarsh/voice_clone
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open: `http://127.0.0.1:5000`

## Step-by-step: clone your voice and speak typed text

1) Go to **My Voices**
- Click **Create Voice**
- Click your voice card to open the recorder panel

2) Record a good reference clip
- Click record, speak clearly for 10–20 seconds, then stop
- Wait for transcription to finish (it auto-transcribes)

3) Click **Build Model**
- This caches your best clip as the reference for cloning (no heavy training)

4) Go to **Synthesizer**
- Type your text
- In **Voice Model**, pick your cloned voice under “Cloned Voices”
- Click **Generate Voice**

## How voice cloning works (what the software actually computes)

There are two different “speak text” paths in this app:

### 1) Default TTS (Piper) — not cloning
- You type text.
- Piper runs a text-to-speech neural network (ONNX model) to generate a WAV file.
- The output voice is the voice that came with that Piper model (not your voice).

### 2) Cloned TTS (XTTS-v2) — cloning from your reference clip
When you pick your voice profile and click “Generate Voice”, XTTS does **voice-conditioned TTS**.

What happens computationally:

- **Step A — Reference audio becomes a “speaker representation”**
  - Your reference WAV is converted into internal audio features (think: compact summaries of the sound).
  - XTTS extracts a **speaker embedding / conditioning vector** from those features.
  - This vector captures things like **timbre** (voice color), average pitch range, and some style cues.

- **Step B — Text becomes tokens**
  - Your text is turned into discrete symbols (“tokens”) the model can process.
  - The model uses these tokens to decide *what* to say and the timing/phonemes.

- **Step C — The model predicts the speech representation**
  - XTTS combines:
    - the **text tokens** (content)
    - the **speaker conditioning** (who it should sound like)
  - It predicts an intermediate speech representation (internally this is usually a sequence related to a spectrogram / acoustic features).

- **Step D — Vocoder / decoder generates waveform**
  - That intermediate representation is converted into a real audio waveform (the WAV file you download).

### Why it’s not “99% identical”
Even with good models, perfect identity is hard because:
- A short/noisy reference clip does not contain every sound your voice can make (phonemes, emotion, pacing).
- Models often copy **timbre** well but vary on **prosody** (rhythm, emphasis) and exact pitch contours.
- CPU inference settings often trade speed for quality.

## Troubleshooting

### Cloning says “not ready”
- XTTS downloads its model in the background on first run.
- Check `http://127.0.0.1:5000/api/status` and look at the `xtts` field:
  - `loading: true` → wait
  - `available: true` → cloning ready
  - `error: ...` → install missing deps or fix internet/DNS

### Hindi/Malayalam voices not available
Only English Piper model is included right now. Add more Piper `.onnx` models into `models/` if you want.

## Project structure

## 📋 Modules

### Module 1: Voice Recorder
- Browser-based recording via MediaRecorder API
- Real-time waveform visualization
- Auto-transcription via Faster-Whisper on save
- Outputs to `dataset/raw/` with `metadata.csv`

### Module 2: Multilingual Synthesizer
- **English** — `en_US-lessac-medium.onnx`
- **Hindi** — `hi_IN-swara-medium.onnx`
- **Malayalam** — `ml-msc-medium.onnx`
- Custom cloned voice support (`.onnx` hot-swap)

### Module 3: Full Pipeline
- Record → Transcribe → Synthesize in one step
- Audio player + WAV download

### Module 4: Optimizations
- Models loaded once at startup (singleton)
- `io.BytesIO` for short clips
- Medium-quality models for i3 balance
- Temp folder auto-cleanup
- Waitress WSGI (2 threads)

## 🚀 Quick Start

```bash
# 1. Setup (creates venv, installs deps)
chmod +x setup.sh && ./setup.sh

# 2. Activate venv
source venv/bin/activate

# 3. Start server
python app.py
```

Then open **http://localhost:5000**

```
voice_clone/
├── app.py                  # Flask server (all endpoints)
├── config.py               # Configuration constants
├── requirements.txt
├── setup.sh
├── modules/
│   ├── transcriber.py      # Faster-Whisper STT engine
│   ├── synthesizer.py      # Piper TTS wrapper
│   ├── recorder.py         # Audio recording pipeline
│   ├── xtts_backend.py      # XTTS voice cloning backend (coqui-tts)
│   └── utils.py            # Memory management
├── static/
│   ├── css/style.css       # Dark theme UI
│   └── js/
│       ├── app.js          # Main app logic
│       ├── recorder.js     # MediaRecorder API
│       └── ui.js           # UI state management
├── templates/index.html    # Single-page UI
├── models/                 # Piper binary + ONNX models
├── dataset/raw/            # Recorded voice clips
├── dataset/wavs/           # Processed clips
└── temp_audio/             # Generated TTS output
```

## API endpoints (useful)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Main UI |
| `POST` | `/api/record` | Save & transcribe recording |
| `GET` | `/api/recordings` | List all recordings |
| `POST` | `/api/generate-voice` | Text-to-speech synthesis |
| `POST` | `/process` | Full pipeline (STT → TTS) |
| `GET` | `/api/audio/<file>` | Serve generated audio |
| `GET` | `/api/status` | System health check |
| `GET` | `/api/models` | List available voices |
| `GET` | `/api/voices` | List voice profiles |
| `POST` | `/api/voices/<voice_id>/record` | Upload a clip to a voice profile |
| `POST` | `/api/voices/<voice_id>/train` | Mark voice “ready” for cloning |

## Optional: install more Piper voice models (Hindi/Malayalam)

```bash
# English (US)
wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx -P models/
wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json -P models/

# Hindi
wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/hi/hi_IN/swara/medium/hi_IN-swara-medium.onnx -P models/
wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/hi/hi_IN/swara/medium/hi_IN-swara-medium.onnx.json -P models/

# Malayalam (check available voices)
# Visit: https://github.com/rhasspy/piper/blob/master/VOICES.md
```

## 🎯 System Requirements

- **CPU**: Intel i3 or better
- **RAM**: 4GB minimum (system uses ~285MB)
- **Disk**: several GB recommended (XTTS model download is large)
- **OS**: Linux (Ubuntu 22.04+)
- **Dependencies**: ffmpeg, espeak-ng
