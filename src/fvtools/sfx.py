"""Zero-license foley synthesis (P1).

Generates short sound effects with pure ffmpeg lavfi sources (no
downloaded samples, no license risk): whoosh, pop, rise, impact. Cached
as WAV, deterministic given the recipe.
"""
import logging
import subprocess
import tempfile
from pathlib import Path

log = logging.getLogger("fvtools.sfx")

CACHE = Path(tempfile.gettempdir()) / "fvtools-sfx"

# name -> (lavfi source, post-processing audio filters, duration_s)
RECIPES = {
    # filtered pink-noise burst with falling level = air whoosh
    "whoosh": (
        "anoisesrc=d=0.5:c=pink:a=0.7",
        "highpass=f=200,lowpass=f=3000,afade=t=in:d=0.15,afade=t=out:st=0.25:d=0.25",
        0.5,
    ),
    # short sine pop with fast decay = element entrance
    "pop": (
        "sine=frequency=620:duration=0.09",
        "afade=t=out:st=0.01:d=0.08",
        0.09,
    ),
    # rising sweep = build-up before a payoff beat
    "rise": (
        "sine=frequency=180:duration=0.7",
        "vibrato=f=6:d=0.6,asetrate=44100*1.9,aresample=44100,afade=t=in:d=0.3,afade=t=out:st=0.5:d=0.2",
        0.37,
    ),
    # low sine thump = a layer landing
    "impact": (
        "sine=frequency=90:duration=0.35",
        "afade=t=out:st=0.02:d=0.33",
        0.35,
    ),
}


def get(name: str) -> Path:
    if name not in RECIPES:
        raise KeyError(f"unknown sfx '{name}', available: {list(RECIPES)}")
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{name}.wav"
    if out.exists():
        return out
    src, fx, dur = RECIPES[name]
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", src,
           "-af", fx, "-t", str(dur), "-ar", "44100", "-ac", "2", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    log.info("synthesized %s -> %s", name, out)
    return out
