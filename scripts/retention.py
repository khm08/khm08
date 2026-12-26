#!/usr/bin/env python3
"""Retention-pass metrics (run after the cut list, before rendering).

Prints, on the CUT timeline:
  - pace: words/sec in sliding windows, flagging slow stretches
  - stretches > 5s with no planned visual change (no cut join, no number)
The 3 hook options themselves are editorial — written by whoever runs the
pipeline (Claude/you) from the transcript; this script supplies the numbers.

Usage: retention.py <video>
"""
import re
import sys

from common import fmt_t, load_json, work_path

WINDOW = 6.0
SLOW_WPS = 2.0


def main():
    src = sys.argv[1]
    words_src = load_json(work_path(src, ".words.json"))["words"]
    cuts = load_json(work_path(src, ".cuts.json"))

    # remap kept words onto the cut timeline; remember join points
    words, joins, off = [], [], 0.0
    for seg in cuts["segments"]:
        s, e = seg["start"], seg["end"]
        for w in words_src:
            if w["start"] >= s - 0.05 and w["end"] <= e + 0.1:
                words.append({"w": w["w"], "start": off + (w["start"] - s),
                              "end": off + (min(w["end"], e) - s)})
        off += e - s
        joins.append(off)
    dur = off

    print("== RETENTION METRICS (cut timeline) ==")
    print(f"  cut duration {fmt_t(dur)}, {len(words)} words "
          f"({len(words) / dur:.2f} words/sec overall)")

    # slow windows
    slow = []
    t = 0.0
    while t + WINDOW <= dur:
        n = sum(1 for w in words if t <= w["start"] < t + WINDOW)
        wps = n / WINDOW
        if wps < SLOW_WPS:
            text = " ".join(w["w"] for w in words if t <= w["start"] < t + WINDOW)
            slow.append((t, wps, text[:60]))
        t += 2.0
    merged = []
    for s in slow:  # merge overlapping windows
        if merged and s[0] - merged[-1][0] <= WINDOW:
            merged[-1] = (merged[-1][0], min(merged[-1][1], s[1]), merged[-1][2])
        else:
            merged.append(list(s))
    if merged:
        print("  slow sections (<2.0 words/sec):")
        for t0, wps, text in merged:
            print(f"    {fmt_t(t0)}-{fmt_t(min(dur, t0 + WINDOW))}  "
                  f"{wps:.1f} wps  \"{text}...\"")
    else:
        print("  no slow sections (all windows >= 2.0 words/sec)")

    # visual-change events: cut joins + number mentions (zooms are added on
    # top every 3-5s by the renderer, so this flags what the FOOTAGE offers)
    events = sorted(set(round(j, 2) for j in joins[:-1]) |
                    {round(w["start"], 2) for w in words if re.search(r"[\d%$]", w["w"])})
    static = []
    prev = 0.0
    for ev in events + [dur]:
        if ev - prev > 5.0:
            static.append((prev, ev))
        prev = ev
    if static:
        print("  stretches > 5s with no cut/number (zooms will cover them;")
        print("  consider b-roll or a trim if they drag):")
        for a, b in static:
            print(f"    {fmt_t(a)}-{fmt_t(b)} ({b - a:.1f}s)")
    else:
        print("  no stretch > 5s without a visual event")


if __name__ == "__main__":
    main()
