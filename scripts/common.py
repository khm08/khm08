"""Shared helpers for the edit pipeline. No third-party imports here."""
import json
import os
import re
import shlex
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "work")
OUT = os.path.join(ROOT, "out")
STYLE_PATH = os.path.join(ROOT, "style.json")


def load_style():
    with open(STYLE_PATH) as f:
        return json.load(f)


def stem_of(path):
    return os.path.splitext(os.path.basename(path))[0]


def work_path(src, suffix):
    os.makedirs(WORK, exist_ok=True)
    return os.path.join(WORK, f"{stem_of(src)}{suffix}")


def run(cmd, quiet=False, check=True):
    """Run a command (list), stream stderr tail on failure."""
    if not quiet:
        print("  $", " ".join(shlex.quote(c) for c in cmd[:12]) + (" ..." if len(cmd) > 12 else ""))
    p = subprocess.run(cmd, capture_output=True, text=True)
    if check and p.returncode != 0:
        sys.stderr.write(p.stderr[-4000:] + "\n")
        raise SystemExit(f"command failed ({p.returncode}): {cmd[0]}")
    return p


def ffprobe_json(path):
    p = run(["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", path], quiet=True)
    return json.loads(p.stdout)


def probe_summary(path):
    """Normalized probe info; width/height are as DISPLAYED (rotation applied)."""
    info = ffprobe_json(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if v is None:
        raise SystemExit(f"no video stream in {path}")
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(sd["rotation"])
    rotation = rotation % 360
    w, h = int(v["width"]), int(v["height"])
    if rotation in (90, 270):
        w, h = h, w
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    fps = (float(num) / float(den)) if float(den) else 0.0
    duration = float(info["format"].get("duration") or v.get("duration") or 0)
    transfer = v.get("color_transfer", "")
    return {
        "path": path,
        "duration": duration,
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "rotation": rotation,
        "video_codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "color_transfer": transfer,
        "is_hdr": transfer in ("smpte2084", "arib-std-b67"),
        "has_audio": a is not None,
        "audio_codec": a.get("codec_name") if a else None,
        "audio_channels": a.get("channels") if a else 0,
        "audio_sample_rate": int(a["sample_rate"]) if a and a.get("sample_rate") else 0,
    }


def measure_loudness(path):
    """Integrated LUFS and true peak via ebur128 (decodes audio only)."""
    p = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path,
             "-map", "a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
            quiet=True, check=False)
    text = p.stderr
    i = re.findall(r"I:\s*(-?[\d.]+)\s*LUFS", text)
    tp = re.findall(r"Peak:\s*(-?[\d.]+)\s*dBFS", text)
    return {
        "integrated_lufs": float(i[-1]) if i else None,
        "true_peak_db": float(tp[-1]) if tp else None,
    }


def save_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)
    print(f"  wrote {os.path.relpath(path, ROOT)}")


def load_json(path):
    with open(path) as f:
        return json.load(f)


def fmt_t(sec):
    m, s = divmod(max(0.0, sec), 60)
    return f"{int(m):02d}:{s:05.2f}"
