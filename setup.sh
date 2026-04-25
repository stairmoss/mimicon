#!/bin/bash
# ═══════════════════════════════════════════════════════════
# Voice Clone System — Setup Script
# For i3 CPU / 4GB RAM environments
# ═══════════════════════════════════════════════════════════

set -e

echo "╔═══════════════════════════════════════════════════════╗"
echo "║     Voice Clone System — Setup                       ║"
echo "║     Optimized for i3 CPU / 4GB RAM                   ║"
echo "╚═══════════════════════════════════════════════════════╝"
echo ""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ─── 1. Create directories ──────────────────────────────────
echo "[1/6] Creating directories..."
mkdir -p dataset/raw dataset/wavs models temp_audio
echo "  ✓ Directories created"

# ─── 2. Python virtual environment ──────────────────────────
echo ""
echo "[2/6] Setting up Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  ✓ Virtual environment created"
else
    echo "  ✓ Virtual environment already exists"
fi
source venv/bin/activate

# ─── 3. Install Python dependencies ────────────────────────
echo ""
echo "[3/6] Installing Python dependencies..."
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
echo "  ✓ Python dependencies installed"

# ─── 4. System dependencies ─────────────────────────────────
echo ""
echo "[4/6] Checking system dependencies..."

# Check ffmpeg
if command -v ffmpeg &>/dev/null; then
    echo "  ✓ ffmpeg found: $(ffmpeg -version 2>&1 | head -1)"
else
    echo "  ⚠ ffmpeg not found. Install with:"
    echo "    sudo apt install ffmpeg"
fi

# Check espeak-ng (needed for Piper phonemization)
if command -v espeak-ng &>/dev/null; then
    echo "  ✓ espeak-ng found"
else
    echo "  ⚠ espeak-ng not found. Install with:"
    echo "    sudo apt install espeak-ng"
fi

# ─── 5. Piper TTS ───────────────────────────────────────────
echo ""
echo "[5/6] Checking Piper TTS..."

PIPER_VERSION="2023.11.14-2"
ARCH=$(uname -m)
PIPER_TAR="piper_linux_${ARCH}.tar.gz"

if command -v piper &>/dev/null || [ -f "models/piper" ]; then
    echo "  ✓ Piper TTS found"
else
    echo "  ⚠ Piper TTS not found."
    echo ""
    echo "  To install Piper, run:"
    echo "    # Download the latest release for your architecture"
    echo "    wget https://github.com/rhasspy/piper/releases/download/${PIPER_VERSION}/${PIPER_TAR}"
    echo "    tar -xzf ${PIPER_TAR}"
    echo "    cp piper/piper models/piper"
    echo "    chmod +x models/piper"
    echo ""
    echo "  Or install globally:"
    echo "    sudo cp piper/piper /usr/local/bin/piper"
fi

# ─── 6. Voice Models ────────────────────────────────────────
echo ""
echo "[6/6] Checking voice models..."

check_model() {
    local name=$1
    local file=$2
    if [ -f "models/$file" ]; then
        echo "  ✓ $name found"
    else
        echo "  ⚠ $name not found: models/$file"
    fi
}

check_model "English (US)" "en_US-lessac-medium.onnx"
check_model "Hindi"         "hi_IN-swara-medium.onnx"
check_model "Malayalam"     "ml-msc-medium.onnx"

echo ""
echo "  To download models, visit:"
echo "  https://github.com/rhasspy/piper/blob/master/VOICES.md"
echo ""
echo "  Quick download example (English):"
echo "    wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx -P models/"
echo "    wget https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json -P models/"

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  Setup complete!"
echo ""
echo "  To start the server:"
echo "    source venv/bin/activate"
echo "    python app.py"
echo ""
echo "  Then open: http://localhost:5000"
echo "═══════════════════════════════════════════════════════════"
