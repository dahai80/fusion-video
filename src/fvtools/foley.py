"""Foley placement and mixing (P1).

Detects cuts in the final video, places synthesized foley on the cut
points, ducks under narration and mixes the result over the existing
audio track. Distinct from cinetic: foley is synthesized (zero license
risk) and placement is deterministic from scene detection.

Usage (standalone):
    python -m fvtools.foley <video_in> <audio_bed> <video_out>

From dub_video.py: place_foley(video, out) writes an foley-only track
ready to amix.
"""
import logging
import subprocess
import tempfile
from pathlib import Path

from fvtools.review import cuts
from fvtools.sfx import get

log = logging.getLogger("fvtools.foley")

# sfx chosen per cut index parity to avoid a machine-gun feel
CYCLE = ["whoosh", "impact", "whoosh", "pop"]
SFX_GAIN_DB = -9.0  # keep foley clearly under narration


def build_foley_track(video: Path, out_wav: Path, total_dur: float, section_starts=None):
    """Synthesize a full-length foley track.

    Hits are placed at detected scene cuts plus each supplied section
    start (deterministic, from the known merge list).
    """
    ts = list(cuts(video))
    for s in section_starts or []:
        if not any(abs(s - t) < 0.5 for t in ts):
            ts.append(round(float(s), 2))
    ts.sort()
    if not ts:
        log.warning("no cuts detected, foley track will be silent")
    inputs, labels = [], []
    for i, t in enumerate(ts):
        sfx = get(CYCLE[i % len(CYCLE)])
        inputs += ["-i", str(sfx)]
        delay_ms = int(t * 1000)
        labels.append(f"[{i}:a]volume={_db2lin(SFX_GAIN_DB):.3f},adelay={delay_ms}|{delay_ms}[d{i}]")
    n = len(ts)
    if n == 0:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        f"anullsrc=r=44100:cl=stereo", "-t", str(total_dur), str(out_wav)], check=True)
        return 0
    amix_in = "".join(f"[d{i}]" for i in range(n))
    graph = ";".join(labels) + f";{amix_in}amix=inputs={n}:normalize=0,apad=whole_dur={total_dur}[out]"
    tmp = Path(tempfile.mkstemp(suffix=".mkv")[1])
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph,
           "-map", "[out]", "-t", str(total_dur), "-ar", "44100", "-ac", "2", str(tmp)]
    subprocess.run(cmd, check=True, capture_output=True)
    # rewrap to wav (amix output through mkv container keeps pcm)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), str(out_wav)], check=True)
    tmp.unlink()
    log.info("foley track: %d hits over %.1fs -> %s", n, total_dur, out_wav)
    return n


def _db2lin(db: float) -> float:
    return 10 ** (db / 20.0)


def place_foley(video: Path, video_out: Path, section_starts=None):
    """Mix foley into an existing video (keeps its audio, adds foley bed)."""
    from fvtools.review import probe

    info = probe(video)
    dur = float(info["format"]["duration"])
    wav = video.with_suffix(".foley.wav")
    build_foley_track(video, wav, dur, section_starts=section_starts)
    info = probe(video)
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    if has_audio:
        fc = "[0:a][1:a]amix=inputs=2:normalize=0[a]"
    else:
        log.info("input has no audio track, using foley as sole audio")
        fc = "[1:a]anull[a]"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(wav),
           "-filter_complex", fc,
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
           str(video_out)]
    subprocess.run(cmd, check=True, capture_output=True)
    wav.unlink()
    log.info("foley mixed -> %s", video_out)


def main():
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("video_in")
    ap.add_argument("video_out")
    args = ap.parse_args()
    place_foley(Path(args.video_in), Path(args.video_out))


if __name__ == "__main__":
    main()
