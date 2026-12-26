#!/usr/bin/env python3
"""Step C — reframe to 9:16 with the face centred; conform to 1080x1920 SDR 30fps.

Face detection: OpenCV Haar cascade on frames sampled at 2 fps (extracted via
ffmpeg so iPhone rotation metadata is applied). Talking-head framing is treated
as static: the median face position drives one stable crop. If no face is found
the crop falls back to centre.

Usage: reframe.py <video>
Writes work/<name>.v916.mov (h264 crf14 + pcm) and work/<name>.reframe.json
"""
import glob
import os
import shutil
import statistics
import sys
import tempfile

from common import ROOT, load_json, load_style, probe_summary, run, save_json, work_path

HDR_CHAIN = ("zscale=transfer=linear:npl=100,format=gbrpf32le,"
             "zscale=primaries=bt709,tonemap=tonemap=hable:desat=0,"
             "zscale=transfer=bt709:matrix=bt709:range=tv")


def detect_faces(src, detect_w=960):
    import cv2
    tmp = tempfile.mkdtemp(prefix="faces_")
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-i", src, "-vf", f"fps=2,scale={detect_w}:-2",
         os.path.join(tmp, "f_%05d.png")])
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    centers, n_frames = [], 0
    for fp in sorted(glob.glob(os.path.join(tmp, "f_*.png"))):
        img = cv2.imread(fp)
        if img is None:
            continue
        n_frames += 1
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5,
                                         minSize=(detect_w // 24, detect_w // 24))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])  # biggest face
            centers.append((x + w / 2, y + h / 2, w, img.shape[1], img.shape[0]))
    shutil.rmtree(tmp, ignore_errors=True)
    return centers, n_frames


def main():
    src = sys.argv[1]
    style = load_style()
    ow = style["output"]["width"]; oh = style["output"]["height"]; ofps = style["output"]["fps"]
    probe_file = work_path(src, ".probe.json")
    info = load_json(probe_file) if os.path.exists(probe_file) else probe_summary(src)
    W, H = info["width"], info["height"]

    centers, n_frames = detect_faces(src)
    found_frac = len(centers) / max(1, n_frames)
    if centers:
        sw = centers[0][3]  # detect-space width
        scale = W / sw
        med_cx = statistics.median(c[0] for c in centers) * scale
        med_cy = statistics.median(c[1] for c in centers) * scale
        med_fw = statistics.median(c[2] for c in centers) * scale
    else:
        med_cx, med_cy, med_fw = W / 2, H * 0.42, 0

    # crop window with target aspect
    ar = ow / oh
    crop_w = min(W, round(H * ar))
    crop_h = min(H, round(crop_w / ar))
    crop_w, crop_h = crop_w - crop_w % 2, crop_h - crop_h % 2
    crop_x = round(min(max(med_cx - crop_w / 2, 0), W - crop_w))
    crop_y = round(min(max(med_cy - 0.42 * crop_h, 0), H - crop_h))

    face_fx = (med_cx - crop_x) / crop_w if centers else 0.5
    face_fy = (med_cy - crop_y) / crop_h if centers else 0.40

    vf = [f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}"]
    if info.get("is_hdr"):
        vf.append(HDR_CHAIN)
    vf += [f"scale={ow}:{oh}:flags=lanczos", "format=yuv420p", f"fps={ofps}", "setsar=1"]

    dst = work_path(src, ".v916.mov")
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-i", src, "-vf", ",".join(vf),
         "-c:v", "libx264", "-preset", "fast", "-crf", "14",
         "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1",
         "-movflags", "+faststart", dst])

    meta = {
        "source": src, "crop": [crop_w, crop_h, crop_x, crop_y],
        "face_found_frac": round(found_frac, 2),
        "face_frac": [round(face_fx, 4), round(face_fy, 4)],
        "face_width_px": round(med_fw),
        "is_hdr_source": bool(info.get("is_hdr")),
        "output": dst,
    }
    save_json(work_path(src, ".reframe.json"), meta)

    print("\n== REFRAME ==")
    if centers:
        print(f"  face found in {len(centers)}/{n_frames} sampled frames "
              f"-> crop {crop_w}x{crop_h}+{crop_x}+{crop_y}, face at "
              f"({face_fx:.2f}, {face_fy:.2f}) of frame")
    else:
        print(f"  NO face detected in {n_frames} frames -> centre crop used")
    if info.get("is_hdr"):
        print("  HDR source tonemapped to SDR bt709 (hable)")
    print(f"  conformed to {ow}x{oh} @ {ofps}fps -> {os.path.relpath(dst, ROOT)}")


if __name__ == "__main__":
    main()
