"""Skia canvas scene renderer (P4 increment).

Renders Manim-independent segments that cut into the section pipeline:
title stingers, lower thirds, stat cards, quote cards. Same PNG-pipe
ffmpeg path as canvas_title; deterministic, time-based animation.

Usage:
    python -m fvtools.canvas_scene title "FUSION" "Local-first AI" -o a.mp4
    python -m fvtools.canvas_scene lower_third "fusion-mlx" "Local inference engine" -o b.mp4 --dark
    python -m fvtools.canvas_scene stat_card "9" "apps in the stack" -o c.mp4
    python -m fvtools.canvas_scene quote_card "Runs fully offline" -o d.mp4
"""
import argparse
import logging
import re
from decimal import Decimal

import skia

from fvtools import canvas_title
from fvtools.canvas_title import (ACCENT, ACCENT_DARK, BG_DARK, BG_LIGHT, FPS, TEXT_DARK_BG,
                                  TEXT_LIGHT_BG, clamp01, color, draw_centered, ease_out,
                                  encode, fit_font, paint)

log = logging.getLogger("fvtools.canvas_scene")


def stat_text(value, p):
    match = re.fullmatch(r"([+−-]?)(\d+)(\.\d+)?(\s*[A-Za-z%％×/μ\u4e00-\u9fff]*)", value)
    if not match or p >= 1:
        return value
    sign, integer, fraction, unit = match.groups()
    fraction = fraction or ""
    places = len(fraction[1:])
    current = Decimal(integer+fraction) * Decimal(str(max(0, p)))
    return f"{sign}{current:.{places}f}{unit}"


def render_frames(kind, a, b, dark=False, dur=3.0, width=1920, height=1080):
    if kind == "title":
        yield from canvas_title.render_frames(a, b, dark, dur, width, height)
        return
    bg, fg, accent = (BG_DARK, TEXT_DARK_BG, ACCENT_DARK) if dark else (BG_LIGHT, TEXT_LIGHT_BG, ACCENT)
    scale = min(width, height*16/9)
    if kind == "stat_card":
        main = fit_font(a, scale*0.153, width*0.86, True)
        sub = fit_font(b, scale*0.040, width*0.87)
    elif kind == "lower_third":
        main = fit_font(a, scale*0.036, width*0.80, True)
        sub = fit_font(b, scale*0.026, width*0.80)
    elif kind == "quote_card":
        main = fit_font(a, scale*0.070, width*0.86, True)
        sub = fit_font(b, scale*0.030, width*0.85)
    else:
        raise ValueError(f"unknown scene kind '{kind}'")

    n = max(1, round(dur*FPS))
    for f in range(n):
        p = clamp01((f+1)/max(1, min(1.48*FPS, n*0.68)))
        surface = skia.Surface(width, height)
        c = surface.getCanvas()
        c.clear(color(bg))
        if kind == "lower_third":
            enter = ease_out(clamp01(p/0.67))
            leave = ease_out(clamp01((f+1-n*0.81)/max(1, n*0.19)))
            alpha = enter*(1-leave)
            x = width*(0.068-0.05*(1-alpha))
            bar = skia.Rect.MakeXYWH(x, height*0.666, scale*0.005, height*0.18)
            c.drawRect(bar, paint(accent, alpha))
            x += scale*0.024
            c.drawString(a, x, height*(0.735 if b else 0.785), main, paint(fg, alpha))
            if b:
                c.drawString(b, x, height*0.821, sub, paint(fg, alpha*0.80))
        else:
            rise = ease_out(clamp01(p/0.82))
            stat = kind == "stat_card"
            value = stat_text(a, rise) if stat else a
            y = height*((0.424 if b else 0.5)+0.064*(1-rise))
            draw_centered(c, value, main, width/2, y, accent if stat else fg, 0.5+0.5*rise)
            if b:
                draw_centered(c, b, sub, width/2, height*(0.692 if stat else 0.605),
                              fg, ease_out(clamp01((p-0.40)/0.6)))
        yield surface.makeImageSnapshot().encodeToData().bytes()


def render(kind, a, b, out_path, dark=False, dur=3.0, width=1920, height=1080):
    frames = render_frames(kind, a, b, dark=dark, dur=dur, width=width, height=height)
    encode(frames, out_path, width=width, height=height)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["title", "lower_third", "stat_card", "quote_card"])
    ap.add_argument("a")
    ap.add_argument("b", nargs="?", default="")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--dur", type=float, default=3.0)
    args = ap.parse_args()
    render(args.kind, args.a, args.b, args.out, dark=args.dark, dur=args.dur)


if __name__ == "__main__":
    main()
