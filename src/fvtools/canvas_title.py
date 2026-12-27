"""Skia-based motion title renderer (P3).

Renders brand-quality intro/outro cards (kinetic letter assembly,
underline sweep, settle to still) with skia + piped ffmpeg encode. This
is the Manim-independent drawing path -- what Manim cannot express well
(type masks, per-letter kerning control, brand stingers) is drawn here.

Usage:
    python -m fvtools.canvas_title "FUSION" "Local-first AI on Apple Silicon" -o title.mp4
    python -m fvtools.canvas_title "Next episode: fusion-mlx" -o outro.mp4 --dark
"""
import argparse
import json
import logging
import subprocess

import numpy as np
import skia

log = logging.getLogger("fvtools.canvas_title")

BG_LIGHT = "#e0f2fe"
BG_DARK = "#0f172a"
TEXT_LIGHT_BG = "#0f172a"
TEXT_DARK_BG = "#f8fafc"
ACCENT = "#7c3aed"

FPS = 30


def ease_out(t):
    return 1 - (1 - t) ** 3


def clamp01(x):
    return max(0.0, min(1.0, x))


def render_frames(title, subtitle, dark=False, dur=3.0, width=1920, height=1080):
    """Yield (t, skia surface) frames; letter assembly + underline + settle."""
    bg = skia.Color4f(*[int(BG_DARK[i:i + 2], 16) / 255 for i in (1, 3, 5)], 1) if dark else \
        skia.Color4f(*[int(BG_LIGHT[i:i + 2], 16) / 255 for i in (1, 3, 5)], 1)
    fg = TEXT_DARK_BG if dark else TEXT_LIGHT_BG

    n = int(dur * FPS)
    title_size = int(width * 0.11)
    sub_size = int(width * 0.028)
    title_font = skia.Font(skia.Typeface.MakeDefault(), title_size)
    sub_font = skia.Font(skia.Typeface.MakeDefault(), sub_size)

    # measure
    m = title_font.measureText(title)
    x0 = (width - m) / 2
    y0 = height / 2
    sub_m = sub_font.measureText(subtitle)
    sx0 = (width - sub_m) / 2

    for f in range(n):
        t = f / FPS
        surface = skia.Surface(width, height)
        c = surface.getCanvas()
        c.clear(bg)

        # phase 1: letters rise+fade in, staggered (0 - 1.2s)
        # phase 2: accent underline sweeps under title (0.8 - 1.4s)
        # phase 3: subtitle fades (1.3 - 1.8s), then still until end
        x = x0
        for ch in title:
            cw = title_font.measureText(ch)
            # per-letter progress with stagger by position
            frac = (x - x0) / max(m, 1)
            p = ease_out(clamp01((t - 0.1 - frac * 0.5) / 0.45))
            if p > 0:
                paint = skia.Paint(skia.Color4f(*[int(fg[i:i + 2], 16) / 255 for i in (1, 3, 5)], p))
                c.drawString(ch, x, y0 + (1 - p) * 40, title_font, paint)
            x += cw

        up = ease_out(clamp01((t - 0.8) / 0.6))
        if up > 0:
            ap = skia.Paint(skia.Color4f(*[int(ACCENT[i:i + 2], 16) / 255 for i in (1, 3, 5)], 1))
            ap.setStrokeWidth(6)
            c.drawLine(x0, y0 + 30, x0 + m * up, y0 + 30, ap)

        sp = clamp01((t - 1.3) / 0.5)
        if sp > 0:
            spaint = skia.Paint(skia.Color4f(*[int(fg[i:i + 2], 16) / 255 for i in (1, 3, 5)], sp * 0.8))
            c.drawString(subtitle, sx0, y0 + 90, sub_font, spaint)

        yield surface.makeImageSnapshot().encodeToData().bytes()


def encode(frames, out_path, width=1920, height=1080):
    """Pipe PNG frames into ffmpeg (no temp image files)."""
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "image2pipe", "-c:v", "png", "-r", str(FPS),
           "-i", "-",
           "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", str(out_path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, data in enumerate(frames):
        log.debug("frame %d (%d bytes)", i, len(data))
        p.stdin.write(data)
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg encode failed for {out_path}")
    log.info("encoded %s", out_path)


def render(title, subtitle, out_path, dark=False, dur=3.0, width=1920, height=1080):
    frames = render_frames(title, subtitle, dark=dark, dur=dur, width=width, height=height)
    encode(frames, out_path, width=width, height=height)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("title")
    ap.add_argument("subtitle", nargs="?", default="")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--dur", type=float, default=3.0)
    args = ap.parse_args()
    render(args.title, args.subtitle or " ", args.out, dark=args.dark, dur=args.dur)


if __name__ == "__main__":
    main()
