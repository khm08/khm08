#!/usr/bin/env python3
"""Step G — build Remotion props: captions (word-timed pages), punch-in zoom
events (on emphasis and every 3-5s), number callouts, hook title, lower third,
end card, all merged with style.json.

Also remaps transcript timestamps from the source timeline onto the cut
timeline, and hardlinks the master video into motion/public/ for staticFile().

Usage: build_props.py <video> [--hook "text"] [--accent word]
"""
import argparse
import os
import re
import shutil
import sys

from common import ROOT, load_json, load_style, probe_summary, save_json, work_path

NUMBERISH = re.compile(r"[\d%$]")
UNIT_WORDS = {"percent", "percentage", "dollars", "dollar", "thousand", "million",
              "billion", "bucks", "k", "x", "times", "hours", "minutes", "seconds",
              "days", "weeks", "months", "years", "rows", "steps"}


def clean(w):
    return re.sub(r"[^\w%$',.-]", "", w)


def remap_words(words, segments):
    out, off = [], 0.0
    for seg in segments:
        s, e = seg["start"], seg["end"]
        for w in words:
            if w["start"] >= s - 0.05 and w["end"] <= e + 0.1:
                ns = max(0.0, off + (w["start"] - s))
                ne = max(ns + 0.05, off + (min(w["end"], e) - s))
                out.append({"w": w["w"], "start": round(ns, 3), "end": round(ne, 3)})
        off += e - s
    return out, off


def is_numberish(tok):
    t = clean(tok).lower().rstrip(".,!?")
    return bool(NUMBERISH.search(t)) or t in UNIT_WORDS


def number_phrases(words):
    """Consecutive number-ish words -> callout phrases (must contain a digit/%/$)."""
    phrases, cur = [], []
    for w in words:
        if is_numberish(w["w"]) and (not cur or w["start"] - cur[-1]["end"] < 0.6):
            cur.append(w)
        else:
            if cur:
                phrases.append(cur)
            cur = [w] if is_numberish(w["w"]) else []
    if cur:
        phrases.append(cur)
    return [p for p in phrases if any(NUMBERISH.search(clean(t["w"])) for t in p)]


def phrase_text(p):
    txt = " ".join(clean(t["w"]).rstrip(".,!?") for t in p)
    txt = re.sub(r"(?i)\b(\d[\d,.]*)\s*percent\b", r"\1%", txt)
    txt = re.sub(r"(?i)\b(\d[\d,.]*)\s*thousand\s*dollars\b", r"$\1K", txt)
    txt = re.sub(r"(?i)\b(\d[\d,.]*)\s*thousand\b", r"\1K", txt)
    txt = re.sub(r"(?i)\b(\d[\d,.]*)\s*(million|m)\b", r"\1M", txt)
    txt = re.sub(r"(?i)\b(\d[\d,.]*)\s*dollars\b", r"$\1", txt)
    txt = re.sub(r"\s+([,.])", r"\1", txt)  # "12 ,000" -> "12,000"
    return txt.strip()


def build_pages(words, style, video_ms):
    cfg = style["captions"]
    per = cfg.get("wordsPerGroup", 3)
    pages, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap_next = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 99
        if len(cur) >= per or gap_next > 0.8 or re.search(r"[.?!]$", w["w"]):
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)

    out = []
    for pi, pw in enumerate(pages):
        kw = None
        nums = [t for t in pw if NUMBERISH.search(clean(t["w"]))]
        if nums:
            kw = pw.index(nums[0])
        else:
            longest = max(pw, key=lambda t: len(clean(t["w"])))
            if len(clean(longest["w"])) >= 6:
                kw = pw.index(longest)
        start_ms = int(pw[0]["start"] * 1000)
        next_start = int(pages[pi + 1][0]["start"] * 1000) if pi + 1 < len(pages) else video_ms
        end_ms = min(int(pw[-1]["end"] * 1000) + 350, next_start - 30, video_ms)
        tokens = [{
            "text": ("" if j == 0 else " ") + w["w"],
            "fromMs": int(w["start"] * 1000),
            "toMs": int(w["end"] * 1000),
            "keyword": j == kw,
        } for j, w in enumerate(pw)]
        out.append({"startMs": start_ms, "endMs": max(end_ms, start_ms + 200), "tokens": tokens})
    return out


def build_zooms(words, phrases, style, dur):
    zc = style["zoom"]
    candidates = sorted({round(p[0]["start"], 2) for p in phrases} |
                        {round(w["start"], 2) for w in words if len(clean(w["w"])) >= 8})
    events, last, zoomed = [], 0.0, False
    while last < dur - 2.0:
        lo, hi = last + zc["minGapSec"], last + zc["maxGapSec"]
        pick = next((c for c in candidates if lo <= c <= hi), None)
        t = pick if pick is not None else min(hi, dur - 1.5)
        if t <= last + 1.0:
            break
        zoomed = not zoomed
        events.append({"atSec": round(t, 2), "scale": zc["punchIn"] if zoomed else zc["base"]})
        last = t
    return events


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--hook", default=None)
    ap.add_argument("--accent", default=None)
    args = ap.parse_args()

    style = load_style()
    words_src = load_json(work_path(args.video, ".words.json"))["words"]
    cuts = load_json(work_path(args.video, ".cuts.json"))
    reframe = load_json(work_path(args.video, ".reframe.json"))
    master = work_path(args.video, ".master.mp4")
    dur = probe_summary(master)["duration"]

    words, _ = remap_words(words_src, cuts["segments"])
    video_ms = int(dur * 1000)
    pages = build_pages(words, style, video_ms)
    phrases = number_phrases(words)
    zooms = build_zooms(words, phrases, style, dur)

    # callouts: one per number phrase, spaced, not during the hook
    cc = style["callouts"]
    callouts, last_t = [], -99.0
    for p in phrases:
        t = p[0]["start"]
        text = phrase_text(p)
        if re.fullmatch(r"\d", text):  # bare single digit ("Step 1") is noise
            continue
        if t < style["hook"]["durationSec"] + 0.5 or t > dur - 1.2:
            continue
        if t - last_t < 3.5 or len(callouts) >= cc.get("maxCount", 4):
            continue
        callouts.append({"atSec": round(t, 2), "durationSec": cc["durationSec"],
                         "text": text})
        last_t = t

    # hook: explicit text, else first sentence (<= 9 words)
    if args.hook:
        hook_text = args.hook
    else:
        first = []
        for w in words:
            first.append(clean(w["w"]))
            if re.search(r"[.?!,]$", w["w"]) and len(first) >= 4:
                break
            if len(first) >= 9:
                break
        hook_text = " ".join(first).rstrip(".,")
        hook_text = hook_text[:1].upper() + hook_text[1:]
    accent = args.accent
    if not accent:
        toks = hook_text.split()
        numtok = [t for t in toks if NUMBERISH.search(t)]
        accent = (numtok[0] if numtok else max(toks, key=len)) if toks else ""

    props = {
        "videoFile": f"work/{os.path.basename(master)}",
        "videoDurationSec": round(dur, 3),
        "faceFrac": reframe.get("face_frac", [0.5, 0.4]),
        "style": style,
        "pages": pages,
        "zooms": zooms,
        "callouts": callouts,
        "hook": {"text": hook_text, "accentWord": accent},
    }
    props_path = work_path(args.video, ".props.json")
    save_json(props_path, props)

    pub = os.path.join(ROOT, "motion", "public", "work")
    os.makedirs(pub, exist_ok=True)
    dst = os.path.join(pub, os.path.basename(master))
    if os.path.exists(dst):
        os.unlink(dst)
    try:
        os.link(master, dst)
    except OSError:
        shutil.copy2(master, dst)

    print("\n== MOTION / PROPS ==")
    print(f"  captions    {len(pages)} pages ({len(words)} words)")
    print(f"  zooms       {len(zooms)} punch events (3-5s cadence)")
    print(f"  callouts    {[c['text'] for c in callouts]}")
    print(f"  hook        \"{hook_text}\" (accent: {accent})")
    print(f"  props       {os.path.relpath(props_path, ROOT)}")


if __name__ == "__main__":
    main()
