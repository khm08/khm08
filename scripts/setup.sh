#!/usr/bin/env bash
# One-time studio setup (macOS or Linux). Safe to re-run.
# Checks ffmpeg + Node, creates the Python venv, installs pipeline deps,
# installs Remotion deps, and pre-downloads the Whisper model.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

missing=0
need() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "MISSING: $1 — install with: $2"
    missing=1
  else
    echo "ok: $1 ($(command -v "$1"))"
  fi
}
need ffmpeg "brew install ffmpeg   (Mac)  |  apt-get install ffmpeg (Linux)"
need ffprobe "comes with ffmpeg"
need node "brew install node   (Mac)  |  https://nodejs.org"
need python3 "brew install python   (Mac)"
[ "$missing" -eq 1 ] && { echo "Install the missing tools above, then re-run."; exit 1; }

if [ ! -x .venv/bin/python ]; then
  echo "creating Python venv..."
  python3 -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q faster-whisper "opencv-python-headless>=4.9,<5" numpy
echo "ok: python deps (faster-whisper, opencv)"

if [ ! -d motion/node_modules ]; then
  echo "installing Remotion deps..."
  (cd motion && npm install --no-fund --no-audit)
fi
echo "ok: remotion deps"

echo "pre-downloading whisper model (first run only)..."
MODEL="$(.venv/bin/python -c 'import json;print(json.load(open("style.json"))["transcription"]["model"])')"
HF_HUB_DISABLE_XET=1 .venv/bin/python - <<EOF
from faster_whisper import WhisperModel
WhisperModel("$MODEL", device="cpu", compute_type="int8", download_root=".models")
print("ok: whisper model $MODEL")
EOF

mkdir -p raw work out assets/music assets/sfx assets/broll
echo
echo "Setup complete. Drop footage in raw/ and run:  ./edit raw/clip.mp4"
