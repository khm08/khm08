#!/usr/bin/env python3
"""Step D — build the cut list from the word-level transcript.

Removes: silences > cuts.maxSilenceSec, filler words, false starts, and
repeated takes (keeps the LAST clean take). Writes work/<name>.cuts.json and
prints a human summary. Nothing is cut until apply_cuts.py runs.

Usage: build_cuts.py <video>
"""
import difflib
import re
import sys

from common import fmt_t, load_json, load_style, save_json, work_path


def norm(s):
    return re.sub(r"[^a-z0-9' ]", "", s.lower()).strip()


def sentences_of(words, gap_break=0.7):
    sents, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        end_punct = bool(re.search(r"[.?!]$", w["w"]))
        gap = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 99
        if end_punct or gap > gap_break:
            sents.append(cur)
            cur = []
    if cur:
        sents.append(cur)
    return sents


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def main():
    src = sys.argv[1]
    style = load_style()
    cfg = style["cuts"]
    words = load_json(work_path(src, ".words.json"))["words"]
    probe = load_json(work_path(src, ".probe.json"))
    duration = probe["duration"]
    if not words:
        raise SystemExit("transcript has no words")

    drop = {}  # word index -> reason
    fillers = {norm(f) for f in cfg["fillerWords"]}
    if cfg.get("removeSoftFillers"):
        fillers |= {norm(f) for f in cfg.get("softFillers", []) if " " not in f}

    # 1) filler words
    for i, w in enumerate(words):
        if norm(w["w"]) in fillers:
            drop[i] = "filler"

    # 2) repeated takes & false starts (on sentences, ignoring dropped fillers)
    sents = sentences_of(words)
    sent_text = [norm(" ".join(words[i]["w"] for i in s if i not in drop)) for s in sents]
    dropped_sents = []
    for si in range(len(sents) - 1):
        a, b = sent_text[si], sent_text[si + 1]
        if not a or not b:
            continue
        la, lb = len(a.split()), len(b.split())
        reason = None
        if sim(a, b) >= cfg["retakeSimilarity"] and la >= 3:
            reason = "retake"
        elif la <= 5 and lb > la:
            prefix = " ".join(b.split()[:la])
            if sim(a, prefix) >= 0.7:
                reason = "false-start"
        if reason:
            for i in sents[si]:
                drop.setdefault(i, reason)
            dropped_sents.append((reason, si))

    kept = [i for i in range(len(words)) if i not in drop]
    if not kept:
        raise SystemExit("cut list would remove everything — check the transcript")

    # forbidden spans: audio that must not survive (dropped words)
    forbidden = sorted((words[i]["start"], words[i]["end"]) for i in drop)

    def forbidden_between(t0, t1):
        return any(f0 < t1 and f1 > t0 for f0, f1 in forbidden)

    # 3) keep segments: bridge gaps <= maxSilence unless dropped audio sits inside
    max_sil = cfg["maxSilenceSec"]
    segs = []
    cur = [words[kept[0]]["start"], words[kept[0]]["end"]]
    for i in kept[1:]:
        w = words[i]
        if (w["start"] - cur[1]) <= max_sil and not forbidden_between(cur[1], w["start"]):
            cur[1] = max(cur[1], w["end"])
        else:
            segs.append(cur)
            cur = [w["start"], w["end"]]
    segs.append(cur)

    # 4) pad, clamped so padding never re-enters dropped audio or the previous segment
    pb, pa = cfg["padBeforeSec"], cfg["padAfterSec"]
    padded = []
    for k, (s, e) in enumerate(segs):
        left_lim = 0.0 if k == 0 else segs[k - 1][1] + 0.02
        for f0, f1 in forbidden:
            if f1 <= s:
                left_lim = max(left_lim, f1 + 0.01)
        right_lim = duration if k == len(segs) - 1 else segs[k + 1][0] - 0.02
        for f0, f1 in forbidden:
            if f0 >= e:
                right_lim = min(right_lim, f0 - 0.01)
                break
        ns, ne = max(s - pb, left_lim, 0.0), min(e + pa, right_lim, duration)
        if ne - ns >= 0.15:
            padded.append([round(ns, 3), round(ne, 3)])
    segs = padded

    # 5) classify removed intervals for the summary
    removed = []
    cursor = 0.0
    bounds = segs + [[duration, duration]]
    for s, e in bounds:
        if s - cursor > 0.01:
            r0, r1 = cursor, s
            overl = [(i, drop[i]) for i in drop
                     if words[i]["start"] < r1 and words[i]["end"] > r0]
            if overl:
                by_reason = {}
                for i, reason in overl:
                    by_reason.setdefault(reason, []).append(words[i]["w"])
                for reason, toks in by_reason.items():
                    removed.append({"start": round(r0, 2), "end": round(r1, 2),
                                    "type": reason, "text": " ".join(toks)})
            else:
                removed.append({"start": round(r0, 2), "end": round(r1, 2),
                                "type": "silence", "text": ""})
        cursor = max(cursor, e)

    dur_out = sum(e - s for s, e in segs)
    cuts = {
        "source": src,
        "duration_in": round(duration, 3),
        "duration_out": round(dur_out, 3),
        "segments": [{"start": s, "end": e} for s, e in segs],
        "removed": removed,
        "counts": {
            "silences": sum(1 for r in removed if r["type"] == "silence"),
            "fillers": sum(1 for i in drop if drop[i] == "filler"),
            "retakes": sum(1 for r, _ in dropped_sents if r == "retake"),
            "false_starts": sum(1 for r, _ in dropped_sents if r == "false-start"),
        },
        "declick_fade": cfg["audioDeclickFadeSec"],
    }
    save_json(work_path(src, ".cuts.json"), cuts)

    c = cuts["counts"]
    print("\n== CUT LIST (not applied yet) ==")
    print(f"  duration    {fmt_t(duration)} -> {fmt_t(dur_out)}  "
          f"(-{duration - dur_out:.1f}s, {len(segs)} kept segments)")
    print(f"  removing    {c['silences']} silences, {c['fillers']} fillers, "
          f"{c['retakes']} repeated takes, {c['false_starts']} false starts")
    for r in removed:
        if r["type"] != "silence":
            print(f"    [{fmt_t(r['start'])}-{fmt_t(r['end'])}] {r['type']:11s} \"{r['text']}\"")
    big = [r for r in removed if r["type"] == "silence" and r["end"] - r["start"] > 1.5]
    for r in big:
        print(f"    [{fmt_t(r['start'])}-{fmt_t(r['end'])}] long silence ({r['end'] - r['start']:.1f}s)")


if __name__ == "__main__":
    main()
