#!/usr/bin/env python3
"""Generate a synthetic 'iPhone-style' talking-head test clip into raw/.

16:9 4K frame, a real (public domain) face off-centre with gentle drift,
espeak-ng narration containing filler words, a false start, a repeated take,
long pauses and numbers — everything the pipeline must handle. Linux/macOS
(needs espeak-ng; brew install espeak-ng on Mac).

Usage: make_test_clip.py [out.mp4]   (default raw/sample_talkinghead.mp4)
"""
import os
import subprocess
import sys
import tempfile
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import ROOT, run  # noqa: E402

# public domain (NASA) test portrait, with a GitLab mirror as fallback
FACE_URLS = [
    "https://raw.githubusercontent.com/scikit-image/scikit-image/v0.18.3/skimage/data/astronaut.png",
    "https://gitlab.com/scikit-image/data/-/raw/master/astronaut.png",
]

# (sentence, pause_after_seconds)
SCRIPT = [
    ("Your dashboard is lying to you, and it took me one query to prove it.", 0.9),
    ("Um,", 0.25),
    ("so last week a client asked me why their revenue doubled overnight.", 0.7),
    ("The numbers were wrong.", 1.6),
    ("So the first thing,", 0.45),
    ("So the first thing you check is the join keys.", 0.8),
    ("Every duplicated key multiplies your revenue.", 0.6),
    ("Every duplicated key multiplies your revenue numbers.", 0.9),
    ("Three steps to catch it.", 0.7),
    ("Step one, count your rows before the join.", 0.7),
    ("Step two, count them after, if the count jumps 40 percent, you have a fan out.", 0.8),
    ("Uh,", 0.25),
    ("step three, check the grain of both tables.", 0.9),
    ("That one check saved my client 12 thousand dollars a month.", 0.8),
    ("Follow for more data checks that actually hold up.", 0.4),
]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "raw", "sample_talkinghead.mp4")
    tmp = tempfile.mkdtemp(prefix="testclip_")

    # narration: one wav per sentence + silence gaps, concat losslessly
    parts = []
    for i, (text, pause) in enumerate(SCRIPT):
        wav = os.path.join(tmp, f"s{i:02d}.wav")
        run(["espeak-ng", "-v", "en-us", "-s", "160", "-w", wav, text], quiet=True)
        norm = os.path.join(tmp, f"n{i:02d}.wav")
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", wav,
             "-ar", "44100", "-ac", "1", norm], quiet=True)
        parts.append(norm)
        if pause > 0:
            sil = os.path.join(tmp, f"sil{i:02d}.wav")
            run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi",
                 "-i", f"anullsrc=r=44100:cl=mono", "-t", f"{pause:.2f}", sil], quiet=True)
            parts.append(sil)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    voice = os.path.join(tmp, "voice.wav")
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", lst, "-c", "copy", voice], quiet=True)
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", voice]).strip())

    # face image (its own empty dir; used only as ffmpeg overlay input)
    face = os.path.join(tmp, "face", "astronaut.png")
    os.makedirs(os.path.dirname(face), exist_ok=True)
    for url in FACE_URLS:
        try:
            urllib.request.urlretrieve(url, face)
            break
        except Exception as e:  # noqa: BLE001
            print(f"  face download failed ({e}) from {url}")
    else:
        print("  no face image available; using faceless background "
              "(reframe will centre-crop)")
        face = None

    os.makedirs(os.path.dirname(out), exist_ok=True)
    if face:
        fc = ("[1:v]scale=1100:1100[face];"
              "[0:v][face]overlay=x='1150+30*sin(t/5)':y='520+18*sin(t/3.7)'[v]")
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", f"color=c=0x23262E:s=3840x2160:r=30:d={dur:.2f}",
               "-loop", "1", "-i", face, "-i", voice,
               "-filter_complex", fc, "-map", "[v]", "-map", "2:a",
               "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out]
    else:
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", f"color=c=0x23262E:s=3840x2160:r=30:d={dur:.2f}",
               "-i", voice, "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "fast",
               "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out]
    run(cmd)
    print(f"wrote {out} ({dur:.1f}s)")


if __name__ == "__main__":
    main()
