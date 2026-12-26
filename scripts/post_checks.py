#!/usr/bin/env python3
"""Step J — verify the final render: duration, resolution, fps, codecs, audio
presence/sync, loudness, black frames (outside intentional fades/end card),
and extract 6 frames for visual caption inspection.

Usage: post_checks.py <video>  (the ORIGINAL raw path; checks out/<name>_final.mp4)
"""
import os
import re
import subprocess
import sys

from common import OUT, ROOT, fmt_t, load_json, load_style, measure_loudness, probe_summary, run, stem_of, work_path


def main():
    src = sys.argv[1]
    style = load_style()
    final = os.path.join(OUT, f"{stem_of(src)}_final.mp4")
    if not os.path.exists(final):
        raise SystemExit(f"missing {final}")

    props = load_json(work_path(src, ".props.json"))
    expected = props["videoDurationSec"] + style["endCard"]["durationSec"]
    info = probe_summary(final)
    loud = measure_loudness(final)
    o = style["output"]

    checks = []
    def chk(name, ok, detail):
        checks.append((name, ok, detail))

    chk("resolution", (info["width"], info["height"]) == (o["width"], o["height"]),
        f"{info['width']}x{info['height']} (want {o['width']}x{o['height']})")
    chk("fps", abs(info["fps"] - o["fps"]) < 0.05, f"{info['fps']} (want {o['fps']})")
    chk("video codec", info["video_codec"] == "h264", info["video_codec"])
    chk("audio present", info["has_audio"], info["audio_codec"] or "NONE")
    chk("audio codec", info["audio_codec"] == "aac", str(info["audio_codec"]))
    chk("duration", abs(info["duration"] - expected) < 0.5,
        f"{info['duration']:.2f}s (expected {expected:.2f}s)")
    chk("under 60s", info["duration"] <= 61.0, f"{info['duration']:.1f}s")

    # a/v stream length agreement (sync proxy)
    p = run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
             "stream=duration", "-of", "csv=p=0", final], quiet=True)
    adur = float(p.stdout.strip() or 0)
    chk("a/v length match", abs(adur - info["duration"]) < 0.25,
        f"audio {adur:.2f}s vs container {info['duration']:.2f}s")

    lufs = loud["integrated_lufs"]
    chk("loudness ~-14 LUFS", lufs is not None and abs(lufs - style["audio"]["targetLufs"]) <= 1.5,
        f"{lufs} LUFS, peak {loud['true_peak_db']} dBFS")

    # black frames outside intentional windows (fade-in, fade-out + end card on ink)
    p = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", final,
             "-vf", "blackdetect=d=0.08:pix_th=0.10", "-an", "-f", "null", "-"],
            quiet=True, check=False)
    allowed = [(0.0, style["transitions"]["fadeInSec"] + 0.1),
               (props["videoDurationSec"] - style["transitions"]["fadeOutSec"] - 0.2,
                info["duration"] + 1)]
    bad = []
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", p.stderr):
        b0, b1 = float(m.group(1)), float(m.group(2))
        if not any(b0 >= a0 - 0.05 and b1 <= a1 + 0.05 for a0, a1 in allowed):
            bad.append((b0, b1))
    chk("no unexpected black frames", not bad,
        "none" if not bad else ", ".join(f"{a:.1f}-{b:.1f}s" for a, b in bad))

    # extract 6 frames for visual inspection
    fdir = os.path.join(ROOT, "work", "checks", stem_of(src))
    os.makedirs(fdir, exist_ok=True)
    span = max(0.1, info["duration"] - 1.6)
    times = [0.8 + span * i / 5 for i in range(6)]
    frames = []
    for t in times:
        fp = os.path.join(fdir, f"frame_{t:05.1f}s.png")
        run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", f"{t:.2f}", "-i", final, "-frames:v", "1",
             "-vf", "scale=540:-2", fp], quiet=True)
        frames.append(fp)

    print("\n== POST-RENDER CHECKS ==")
    failed = 0
    for name, ok, detail in checks:
        mark = "PASS" if ok else "FAIL"
        failed += (not ok)
        print(f"  [{mark}] {name:26s} {detail}")
    print(f"  frames for visual check: {os.path.relpath(fdir, ROOT)}/")
    for f in frames:
        print(f"    {os.path.relpath(f, ROOT)}")
    if failed:
        raise SystemExit(f"{failed} check(s) failed")
    print("  all automated checks passed")


if __name__ == "__main__":
    main()
