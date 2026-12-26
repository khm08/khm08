#!/usr/bin/env bash
# Generate a soft placeholder music pad (70s) into assets/music/.
# Replace with a licensed track for real posts.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/assets/music/placeholder_pad.m4a"
ffmpeg -nostdin -hide_banner -loglevel error -y -f lavfi -i \
  "aevalsrc=0.14*sin(2*PI*110*t)+0.11*sin(2*PI*164.81*t)+0.09*sin(2*PI*220*t)+0.05*sin(2*PI*329.63*t):s=44100:d=70" \
  -af "tremolo=f=0.13:d=0.35,lowpass=f=900,afade=t=in:d=2" \
  -c:a aac -b:a 160k "$OUT"
echo "wrote $OUT"
