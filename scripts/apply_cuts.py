#!/usr/bin/env python3
"""Step E — cut and join per the cut list, with micro audio fades at each join.

Each kept segment's audio gets an 8 ms fade-in/out (equal length on both sides
of every join), which removes clicks without the audio-video drift that true
crossfades introduce. Video joins are hard cuts.

Operates on the reframed mezzanine work/<name>.v916.mov so every generation
after the source is uniform SDR 1080x1920. Writes work/<name>.cut.mov.

Usage: apply_cuts.py <video>
"""
import os
import sys
import tempfile

from common import ROOT, load_json, probe_summary, run, work_path

BATCH = 40  # segments per ffmpeg invocation (keeps filter graphs sane)


def render_batch(mezz, segs, fade, dst):
    parts, labels = [], []
    for i, (s, e) in enumerate(segs):
        length = e - s
        f = min(fade, length / 4)
        parts.append(f"[0:v]trim=start={s:.4f}:end={e:.4f},setpts=PTS-STARTPTS[v{i}];")
        parts.append(
            f"[0:a]atrim=start={s:.4f}:end={e:.4f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={f:.4f},afade=t=out:st={max(0.0, length - f):.4f}:d={f:.4f}[a{i}];")
        labels.append(f"[v{i}][a{i}]")
    parts.append(f"{''.join(labels)}concat=n={len(segs)}:v=1:a=1[v][a]")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("".join(parts))
        script = fh.name
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-i", mezz, "-filter_complex_script", script,
         "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", dst])
    os.unlink(script)


def main():
    src = sys.argv[1]
    cuts = load_json(work_path(src, ".cuts.json"))
    mezz = work_path(src, ".v916.mov")
    if not os.path.exists(mezz):
        raise SystemExit(f"missing {mezz} — run reframe first")
    mezz_dur = probe_summary(mezz)["duration"]
    fade = cuts.get("declick_fade", 0.008)
    segs = [(min(s["start"], mezz_dur), min(s["end"], mezz_dur)) for s in cuts["segments"]]
    segs = [(s, e) for s, e in segs if e - s >= 0.1]

    dst = work_path(src, ".cut.mov")
    if len(segs) <= BATCH:
        render_batch(mezz, segs, fade, dst)
    else:
        chunks, tmps = [segs[i:i + BATCH] for i in range(0, len(segs), BATCH)], []
        for ci, chunk in enumerate(chunks):
            t = work_path(src, f".cutpart{ci}.mov")
            render_batch(mezz, chunk, fade, t)
            tmps.append(t)
        lst = work_path(src, ".concat.txt")
        with open(lst, "w") as f:
            for t in tmps:
                f.write(f"file '{t}'\n")
        run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst])
        for t in tmps:
            os.unlink(t)
        os.unlink(lst)

    got = probe_summary(dst)["duration"]
    print("\n== CUTS APPLIED ==")
    print(f"  {len(segs)} segments -> {os.path.relpath(dst, ROOT)} "
          f"({got:.2f}s, expected {cuts['duration_out']:.2f}s)")
    if abs(got - cuts["duration_out"]) > 0.3:
        print("  WARNING: output duration differs from cut list by "
              f"{abs(got - cuts['duration_out']):.2f}s")


if __name__ == "__main__":
    main()
