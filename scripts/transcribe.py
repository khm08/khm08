#!/usr/bin/env python3
"""Step B — transcribe with word-level timestamps (faster-whisper, local).

Usage: transcribe.py <video> [--model small.en]
Writes work/<name>.words.json, .srt, .txt
"""
import argparse
import os
import sys

# Xet-backed downloads need extra hosts on restricted networks; plain HTTP CDN is fine.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

from common import ROOT, load_style, run, save_json, work_path


def to_srt(segments):
    def ts(t):
        h, rem = divmod(t, 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    lines = []
    for i, seg in enumerate(segments, 1):
        lines += [str(i), f"{ts(seg['start'])} --> {ts(seg['end'])}", seg["text"].strip(), ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--model", default=None)
    args = ap.parse_args()

    style = load_style()
    tcfg = style.get("transcription", {})
    model_name = args.model or tcfg.get("model", "small.en")

    wav = work_path(args.video, ".16k.wav")
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-i", args.video, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])

    # decode with stdlib (not PyAV: version clashes with faster-whisper)
    import wave
    import numpy as np
    with wave.open(wav, "rb") as wf:
        pcm = wf.readframes(wf.getnframes())
    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0

    from faster_whisper import WhisperModel  # import late: slow
    print(f"  loading model {model_name} ...")
    model = WhisperModel(model_name, device="cpu", compute_type="int8",
                         download_root=os.path.join(ROOT, ".models"))
    seg_iter, info = model.transcribe(
        audio,
        language=tcfg.get("language", "en").split(".")[0] if "." not in model_name else None,
        word_timestamps=True,
        beam_size=5,
        temperature=0.0,
        condition_on_previous_text=False,
        initial_prompt=tcfg.get("initialPrompt") or None,
    )

    words, segments = [], []
    for seg in seg_iter:
        segments.append({"start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text})
        for w in seg.words or []:
            words.append({"w": w.word.strip(), "start": round(w.start, 3),
                          "end": round(w.end, 3), "p": round(w.probability, 3)})

    out = {
        "model": model_name,
        "language": info.language,
        "duration": round(info.duration, 3),
        "text": " ".join(w["w"] for w in words),
        "words": words,
        "segments": segments,
    }
    save_json(work_path(args.video, ".words.json"), out)
    with open(work_path(args.video, ".srt"), "w") as f:
        f.write(to_srt(segments))
    with open(work_path(args.video, ".txt"), "w") as f:
        f.write(out["text"] + "\n")

    print("\n== TRANSCRIPT ==")
    print(f"  {len(words)} words, {len(segments)} segments, language {info.language}")
    print("  " + out["text"][:300] + ("..." if len(out["text"]) > 300 else ""))


if __name__ == "__main__":
    main()
