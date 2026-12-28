"""Skia-based motion title renderer (P3).

Renders brand-quality intro/outro cards (kinetic type,
underline sweep, settle to still) with skia + piped ffmpeg encode. This
is the Manim-independent drawing path -- what Manim cannot express well
(type masks, per-letter kerning control, brand stingers) is drawn here.

Usage:
    python -m fvtools.canvas_title "FUSION" "Local-first AI on Apple Silicon" -o title.mp4
    python -m fvtools.canvas_title "Next episode: fusion-mlx" -o outro.mp4 --dark
"""
import argparse
import logging
import subprocess

from functools import lru_cache

import skia

log = logging.getLogger("fvtools.canvas_title")

BG_LIGHT = "#e0f2fe"
BG_DARK = "#0f172a"
TEXT_LIGHT_BG = "#0f172a"
TEXT_DARK_BG = "#f8fafc"
ACCENT = "#075fbc"
ACCENT_DARK = "#59AAFF"
FPS = 30


def ease_out(t):
    return 1 - (1 - t) ** 3


def clamp01(x):
    return max(0.0, min(1.0, x))


def color(hex_value, alpha=1.0):
    return skia.Color4f(*[int(hex_value[i:i+2], 16) / 255 for i in (1, 3, 5)], alpha)


def paint(hex_value, alpha=1.0):
    brush = skia.Paint(color(hex_value, alpha))
    brush.setAntiAlias(True)
    return brush


@lru_cache(maxsize=128)
def typeface(text, bold=False):
    style = skia.FontStyle.Bold() if bold else skia.FontStyle.Normal()
    mgr = skia.FontMgr.RefDefault()
    for family in ("Helvetica Neue", "Inter", "Arial", "DejaVu Sans", "PingFang SC",
                   "Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei"):
        face = mgr.matchFamilyStyle(family, style)
        if face and all(skia.Font(face, 32).textToGlyphs(text)):
            return face
    if text:
        fallback = mgr.matchFamilyStyleCharacter("", style, [], ord(max(text)))
        if fallback and all(skia.Font(fallback, 32).textToGlyphs(text)):
            return fallback
    raise ValueError("No installed font covers the text. For Chinese install Noto Sans CJK SC.")


def fit_font(text, size, max_width, bold=False):
    font = skia.Font(typeface(text, bold), size)
    font.setSubpixel(True)
    width = font.measureText(text)
    if width > max_width:
        font.setSize(size * max_width / width * 0.99)
    return font


def draw_centered(canvas, value, font, x, y, ink, opacity=1):
    box = skia.Rect()
    font.measureText(value, bounds=box)
    canvas.drawString(value, x-box.centerX(), y-box.centerY(), font, paint(ink, opacity))


def render_frames(title, subtitle, dark=False, dur=3.0, width=1920, height=1080):
    bg, fg, accent = (BG_DARK, TEXT_DARK_BG, ACCENT_DARK) if dark else (BG_LIGHT, TEXT_LIGHT_BG, ACCENT)
    font = fit_font(title, min(width*0.113, height*0.205), width*0.86, True)
    sub = fit_font(subtitle, min(width*0.035, height*0.064), width*0.86)
    n = max(1, round(dur*FPS))
    tw = font.measureText(title)
    y = height*(0.42 if subtitle.strip() else 0.50)
    for f in range(n):
        p = clamp01((f+1)/max(1, min(1.45*FPS, n*0.74)))
        surface = skia.Surface(width, height)
        c = surface.getCanvas()
        c.clear(color(bg))
        rise = ease_out(clamp01(p/0.64))
        # Move the whole run together to preserve kerning and compound glyphs.
        draw_centered(c, title, font, width/2, y+(1-rise)*height*0.085, fg, 0.32+0.68*rise)
        if subtitle.strip():
            length = min(tw, width*0.13)*ease_out(clamp01((p-0.2)/0.58))
            c.drawRect(skia.Rect.MakeXYWH((width-length)/2, height*0.565, length, height*0.007), paint(accent))
            draw_centered(c, subtitle, sub, width/2, height*0.683, fg, clamp01((p-0.56)/0.44)*0.86)
        yield surface.makeImageSnapshot().encodeToData().bytes()


def encode(frames, out_path, width=1920, height=1080):
    """Pipe PNG frames into ffmpeg (no temp image files)."""
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "image2pipe", "-c:v", "png", "-r", str(FPS),
           "-i", "-",
           "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(out_path)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        with p.stdin:
            for i, data in enumerate(frames):
                log.debug("frame %d (%d bytes)", i, len(data))
                p.stdin.write(data)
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
