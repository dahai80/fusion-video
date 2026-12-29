"""Deterministic delivery QA for rendered videos (P0).

Checks a delivered mp4 the way cinetic's review tools do, but without an
LLM: stream properties, decode errors, dead air (frozen frames), cut
positions and loudness (LUFS / true peak). Exit code 1 on FAIL so CI can
gate renders.

Usage:
    python -m fvtools.review <video.mp4> [--min-lufs -17] [--max-lufs -14]
"""
import argparse
import json
import logging
import re
import subprocess
import sys

log = logging.getLogger("fvtools.review")

DEFAULT_MIN_LUFS = -17.0
DEFAULT_MAX_LUFS = -14.0
MAX_TRUE_PEAK = -1.0
FREEZE_NOISE = -55  # dB, lower = stricter freeze detection
FREEZE_DURATION = 3.0  # seconds of near-stillness that counts as dead air


def _run(cmd):
    log.debug("run: %s", " ".join(cmd))
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = _run(["ffprobe", "-v", "quiet", "-print_format", "json",
              "-show_format", "-show_streams", str(path)])
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}")
    return json.loads(r.stdout)


def decode_errors(path):
    """Return list of decoder error lines (empty list = clean decode)."""
    r = _run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"])
    return [ln for ln in r.stderr.splitlines() if ln.strip()]


def cuts(path, threshold=0.04):
    """Scene-cut timestamps via ffmpeg scene detection."""
    r = _run(["ffmpeg", "-i", str(path), "-vf",
              f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    ts = []
    for m in re.finditer(r"pts_time:([0-9.]+)", r.stderr):
        ts.append(round(float(m.group(1)), 2))
    return ts


def dead_air(path, min_lufs_check=False):
    """Frozen (near-still) segments longer than FREEZE_DURATION seconds."""
    r = _run(["ffmpeg", "-i", str(path), "-vf",
              f"freezedetect=n={FREEZE_NOISE}dB:d={FREEZE_DURATION}",
              "-f", "null", "-"])
    spans, start = [], None
    for ln in r.stderr.splitlines():
        if "freeze_start" in ln:
            m = re.search(r"freeze_start:\s*([0-9.]+)", ln)
            start = float(m.group(1)) if m else None
        elif "freeze_duration" in ln and start is not None:
            m = re.search(r"freeze_duration:\s*([0-9.]+)", ln)
            if m:
                spans.append((round(start, 2), round(start + float(m.group(1)), 2)))
            start = None
    if start is not None:
        end = float(probe(path)["format"]["duration"])
        spans.append((round(start, 2), round(end, 2)))
    return spans


def loudness(path):
    """Integrated LUFS + true peak via loudnorm measurement pass."""
    r = _run(["ffmpeg", "-i", str(path), "-af",
              "loudnorm=print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return None
    d = json.loads(m.group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"])}


def inspect_motion(path, generated=False):
    import cv2
    import numpy as np

    # Measure decoded frames, not just cut points. Keep intentional reading holds.
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    previous = reference = None
    cumulative_change = False
    frames = changes = blank = longest = end = 0
    filled = wrong_bg = sampled = 0
    kernel = np.ones((4, 4), np.uint8)
    try:
        if not cap.isOpened() or not fps > 0:
            raise ValueError(f"Could not measure frames for {path}")
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            sample = cv2.resize(frame, (192, 108), interpolation=cv2.INTER_AREA)
            frames += 1
            if generated and (frames-1) % max(1, round(fps/6)) == 0:
                # Ignore the heading and subtitle lane. Remove narrow strokes before measuring
                # subject coverage, so moving a single line cannot pass as a full illustration.
                diff = cv2.absdiff(sample, (254, 242, 224, 0)).max(axis=2)
                body = (diff[24:94, 8:184] > 28).astype(np.uint8)
                solid = cv2.morphologyEx(body, cv2.MORPH_OPEN, kernel)
                filled += int(solid.mean() >= 0.012)
                wrong_bg += int(np.median(diff[[2, 2, -2, -2], [2, -2, 2, -2]]) > 12)
                sampled += 1
            if previous is not None:
                delta = cv2.absdiff(sample, previous)
                changes += int(np.count_nonzero(delta > 14) > delta.size * 0.001)
            if reference is None:
                reference = sample
            elif not changes and not cumulative_change:
                # At 60 fps a slow tint or fade may never cross the noise
                # threshold in one frame. Also check progress since frame 1.
                delta = cv2.absdiff(sample, reference)
                cumulative_change = np.count_nonzero(delta > 14) > delta.size * 0.001
            previous = sample
            blank = blank + 1 if max(cv2.meanStdDev(sample)[1].flat) < 2.5 else 0
            if blank > longest:
                longest, end = blank, frames
    finally:
        cap.release()
    findings = []
    if not frames:
        findings.append("FAIL no decoded video frames")
    if longest / fps >= 0.35:
        findings.append(f"FAIL empty frame run from {(end - longest) / fps:.2f}s to {end / fps:.2f}s")
    if (generated or frames / fps >= 2) and not changes and not cumulative_change:
        findings.append("FAIL static scene: no visible state change")
    report = {"frames": frames, "fps": round(fps, 3), "changed_pairs": changes,
              "longest_empty_s": round(longest/fps, 3), "findings": findings}
    if sampled:
        report.update(subject_frames=filled, sampled_frames=sampled, off_palette_frames=wrong_bg)
        if filled / sampled < 0.2:
            findings.append("FAIL sparse drawing: add a filled, detailed subject instead of bare strokes")
        if wrong_bg / sampled > 0.1:
            findings.append("FAIL expected sky-blue background #e0f2fe")
    return report


def review(path, min_lufs=DEFAULT_MIN_LUFS, max_lufs=DEFAULT_MAX_LUFS):
    info = probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    errs = decode_errors(path)
    frozen = dead_air(path)
    cut_ts = cuts(path)
    loud = loudness(path) if a else None

    motion = inspect_motion(path)
    findings = motion["findings"].copy()
    if v.get("height", 0) < 1080:
        findings.append(f"WARN resolution {v.get('width')}x{v.get('height')} below 1080p")
    if errs:
        findings.append(f"FAIL {len(errs)} decode errors, first: {errs[0]}")
    if frozen:
        findings.append(f"WARN dead air spans: {frozen}")
    if loud:
        if not (min_lufs <= loud["lufs"] <= max_lufs):
            findings.append(f"FAIL loudness {loud['lufs']} LUFS outside [{min_lufs}, {max_lufs}]")
        if loud["true_peak"] > MAX_TRUE_PEAK:
            findings.append(f"FAIL true peak {loud['true_peak']} dBTP above {MAX_TRUE_PEAK}")
    elif a:
        findings.append("WARN could not measure loudness")

    report = {
        "path": str(path),
        "duration": float(info["format"].get("duration", 0)),
        "video": {"codec": v.get("codec_name"), "size": f"{v.get('width')}x{v.get('height')}"},
        "has_audio": a is not None,
        "motion": motion,
        "decode_errors": errs,
        "dead_air": frozen,
        "cuts": cut_ts,
        "loudness": loud,
        "findings": findings,
        "verdict": "PASS" if not any(f.startswith("FAIL") for f in findings) else "FAIL",
    }
    return report


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--min-lufs", type=float, default=DEFAULT_MIN_LUFS)
    ap.add_argument("--max-lufs", type=float, default=DEFAULT_MAX_LUFS)
    args = ap.parse_args()
    rep = review(args.video, args.min_lufs, args.max_lufs)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    sys.exit(0 if rep["verdict"] == "PASS" else 1)


if __name__ == "__main__":
    main()
