#!/usr/bin/env python3
"""Step A — probe a clip: duration, resolution, fps, rotation, HDR, audio levels.

Usage: probe.py <video>
Writes work/<name>.probe.json and prints a summary.
"""
import sys

from common import ROOT, fmt_t, load_json, measure_loudness, probe_summary, save_json, work_path


def main():
    src = sys.argv[1]
    info = probe_summary(src)
    info["loudness"] = measure_loudness(src) if info["has_audio"] else {}
    save_json(work_path(src, ".probe.json"), info)

    print("\n== PROBE ==")
    print(f"  file        {src}")
    print(f"  duration    {fmt_t(info['duration'])} ({info['duration']:.2f}s)")
    print(f"  displayed   {info['width']}x{info['height']} @ {info['fps']} fps (rotation {info['rotation']}°)")
    print(f"  video       {info['video_codec']} {info['pix_fmt']}  HDR={info['is_hdr']} ({info['color_transfer'] or 'n/a'})")
    if info["has_audio"]:
        l = info["loudness"]
        lufs = f"{l.get('integrated_lufs')} LUFS" if l.get("integrated_lufs") is not None else "n/a"
        print(f"  audio       {info['audio_codec']} {info['audio_channels']}ch {info['audio_sample_rate']}Hz, integrated {lufs}, peak {l.get('true_peak_db')} dBFS")
    else:
        print("  audio       NONE — pipeline needs speech audio")
        raise SystemExit(2)
    if info["duration"] > 90:
        print("  note: source is long for a <60s reel; expect heavy trimming")


if __name__ == "__main__":
    main()
