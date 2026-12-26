#!/usr/bin/env python3
"""Step F — audio finishing: denoise, compress, normalise voice to the target
LUFS (2-pass linear loudnorm + residual gain under a true-peak limiter),
optionally mix a music bed ducked under the voice via sidechain compression.
Writes work/<name>.master.mp4 (video copied, audio replaced).

Music: style.audio.music.file, or --music <file>, or the first audio file in
assets/music/. Pass --music none to disable.

Usage: mix_audio.py <video> [--music path|none]
"""
import argparse
import glob
import json
import os
import re

from common import ROOT, load_style, measure_loudness, run, work_path


def measure_loudnorm(path, pre_filter, tgt, tp, lra):
    p = run(["ffmpeg", "-nostdin", "-hide_banner", "-y", "-i", path,
             "-af", f"{pre_filter},loudnorm=I={tgt}:TP={tp}:LRA={lra}:print_format=json",
             "-f", "null", "-"], quiet=True)
    m = re.search(r"\{[^{}]+\}\s*$", p.stderr.strip())
    if not m:
        raise SystemExit("could not parse loudnorm measurement")
    return json.loads(m.group(0))


def pick_music(style, arg):
    if arg == "none":
        return None
    if arg:
        return arg
    cfg = style["audio"]["music"].get("file", "")
    if cfg:
        return cfg if os.path.isabs(cfg) else os.path.join(ROOT, cfg)
    cands = sorted(
        p for ext in ("mp3", "m4a", "wav", "aac", "flac")
        for p in glob.glob(os.path.join(ROOT, "assets", "music", f"*.{ext}")))
    return cands[0] if cands else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--music", default=None)
    args = ap.parse_args()

    style = load_style()
    acfg = style["audio"]
    cut = work_path(args.video, ".cut.mov")
    if not os.path.exists(cut):
        raise SystemExit(f"missing {cut} — run apply first")

    tgt = acfg.get("targetLufs", -14)
    tp = acfg.get("truePeakDb", -1.5)
    lra = acfg.get("lra", 11)
    # Upmix to stereo FIRST: the final render is stereo, and dual-mono reads
    # ~+3 LU vs mono, so the target must be hit in the delivery layout.
    # Then gentle compression tames speech peaks so linear loudnorm can reach target.
    comp = "acompressor=threshold=-18dB:ratio=3:attack=10:release=180:makeup=4dB"
    pre = ("aformat=channel_layouts=stereo,"
           + acfg.get("denoise", "afftdn=nr=12") + "," + comp)

    print("  measuring loudness (pass 1/2)...")
    m = measure_loudnorm(cut, pre, tgt, tp, lra)
    ln = (f"loudnorm=I={tgt}:TP={tp}:LRA={lra}:linear=true"
          f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
          f":offset={m['target_offset']}")

    voice_wav = work_path(args.video, ".voice.wav")
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-i", cut, "-vn", "-af", f"{pre},{ln}", "-ar", "48000", "-ac", "2",
         "-c:a", "pcm_s16le", voice_wav], quiet=True)

    got = measure_loudness(voice_wav)["integrated_lufs"] or tgt
    residual = tgt - got
    limit_lin = round(10 ** (tp / 20), 4)  # true-peak ceiling as linear value
    voice_fix = (f"volume={residual:.2f}dB,alimiter=limit={limit_lin}:level=false"
                 if abs(residual) > 0.3 else "anull")

    music = pick_music(style, args.music)
    dst = work_path(args.video, ".master.mp4")
    if music and os.path.exists(music):
        mc = acfg["music"]
        atk, rel = mc.get("duckAttackMs", 60), mc.get("duckReleaseMs", 350)
        ratio = min(20, 1 + abs(mc.get("duckDb", -10)))
        fc = (
            f"[1:a]{voice_fix},asplit=2[vmix][vkey];"
            f"[2:a]aformat=channel_layouts=stereo,volume={mc.get('volumeDb', -24)}dB,"
            f"aresample=48000[m0];"
            f"[m0][vkey]sidechaincompress=threshold=0.015:ratio={ratio}"
            f":attack={atk}:release={rel}:makeup=1[duck];"
            f"[vmix][duck]amix=inputs=2:duration=first:normalize=0,"
            f"alimiter=limit={limit_lin}:level=false[aout]"
        )
        run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-i", cut, "-i", voice_wav, "-stream_loop", "-1", "-i", music,
             "-filter_complex", fc, "-map", "0:v", "-map", "[aout]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
             "-movflags", "+faststart", dst])
        music_note = os.path.relpath(music, ROOT)
    else:
        run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-i", cut, "-i", voice_wav,
             "-filter_complex", f"[1:a]{voice_fix}[aout]",
             "-map", "0:v", "-map", "[aout]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
             "-movflags", "+faststart", dst])
        music_note = "none"

    final = measure_loudness(dst)
    print("\n== AUDIO MASTER ==")
    print(f"  chain       {pre}")
    print(f"  voice       loudnorm to {tgt} LUFS (input {m['input_i']}, "
          f"residual gain {residual:+.1f} dB)")
    print(f"  music       {music_note}")
    print(f"  final mix   {final['integrated_lufs']} LUFS, peak {final['true_peak_db']} dBFS")
    print(f"  -> {os.path.relpath(dst, ROOT)}")


if __name__ == "__main__":
    main()
