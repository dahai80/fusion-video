"""Deep visual review (P: frame-level join checks + color check).

Complements fvtools.review with the checks an editor does by eye:
- per-cut join inspection: black frames, single-frame flashes, frozen
  frames and duplicated joins around each scene cut;
- background color check: frame corners vs the expected background.

Usage:
    python -m fvtools.deep <video.mp4> [--bg "#e0f2fe"]
"""
import argparse
import json
import logging
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

log = logging.getLogger("fvtools.deep")

FPS = 30  # extraction rate around joins
JOIN_RADIUS = 0.25  # seconds inspected on each side of a cut


def _extract_frames(video, start, end, fps, outdir):
    # Never reuse the tail of an earlier, longer extraction.
    outdir = Path(tempfile.mkdtemp(dir=outdir))
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(max(0, start)), "-t", str(end - start),
         "-i", str(video), "-vf", f"fps={fps}", "-pix_fmt", "rgb24", str(outdir / "f%04d.png")],
        check=True, capture_output=True)
    return sorted(outdir.glob("f*.png"))


def _load(path):
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)


def check_join(video, t, tmp):
    """Inspect one cut: frames JOIN_RADIUS before/after t."""
    frames = _extract_frames(video, t - JOIN_RADIUS, t + JOIN_RADIUS, FPS, tmp)
    if len(frames) < 6:
        return {"t": t, "findings": ["WARN too few frames extracted"]}
    arr = np.stack([_load(f) for f in frames])
    findings = []
    lum = arr.mean(axis=(1, 2, 3))
    # black frames anywhere near the join
    blacks = np.where(lum < 6)[0]
    if len(blacks):
        findings.append(f"FAIL black frames at offsets {np.round(blacks / FPS - JOIN_RADIUS, 3).tolist()}")
    # single-frame luminance spike = flash
    for i in range(1, len(lum) - 1):
        if lum[i] - lum[i - 1] > 60 and lum[i] - lum[i + 1] > 60:
            findings.append(f"FAIL flash frame at offset {round(i / FPS - JOIN_RADIUS, 3)}")
    # frozen frames: identical consecutive frames while motion expected
    d = np.abs(np.diff(arr, axis=0)).mean(axis=(1, 2, 3))
    frozen = np.where(d < 0.01)[0]
    if len(frozen) > FPS * JOIN_RADIUS * 0.8:
        findings.append(f"WARN {len(frozen)} near-identical frame pairs around join")
    return {"t": round(t, 2), "findings": findings}


def check_color(video, expected_bg, tmp):
    """Sample mid-video frame corners vs expected background color."""
    dur = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout.strip()
    t = float(dur) / 2
    frames = _extract_frames(video, t, t + 1, 1, tmp)
    if not frames:
        return {"findings": ["WARN no frame for color check"]}
    a = _load(frames[0])
    h, w, _ = a.shape
    corners = np.concatenate([
        a[:40, :40].reshape(-1, 3), a[:40, -40:].reshape(-1, 3),
        a[-40:, :40].reshape(-1, 3), a[-40:, -40:].reshape(-1, 3)])
    exp = np.array([int(expected_bg[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32)
    mean = corners.mean(axis=0)
    dist = float(np.abs(mean - exp).max())
    findings = []
    if dist > 40:
        findings.append(f"FAIL corner color {mean.round(0).tolist()} far from expected {exp.tolist()}")
    return {"mid_frame_corners": mean.round(0).tolist(), "expected": exp.tolist(),
            "max_channel_diff": round(dist, 1), "findings": findings}


def deep_review(video, expected_bg="#e0f2fe"):
    from fvtools.review import cuts

    cut_ts = cuts(video)
    joins, color = [], None
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for t in cut_ts[:20]:  # cap inspection cost
            joins.append(check_join(video, t, tmp))
        color = check_color(video, expected_bg, tmp)
    findings = [f for j in joins for f in j["findings"]] + color["findings"]
    return {"path": str(video), "joins": joins, "color": color,
            "verdict": "FAIL" if any(f.startswith("FAIL") for f in findings) else "PASS",
            "findings": findings}


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--bg", default="#e0f2fe")
    args = ap.parse_args()
    rep = deep_review(args.video, args.bg)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    sys.exit(0 if rep["verdict"] == "PASS" else 1)


if __name__ == "__main__":
    main()
