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
import subprocess

import skia

from fvtools.canvas_title import BG_DARK, BG_LIGHT, TEXT_DARK_BG, TEXT_LIGHT_BG, ACCENT
from fvtools.canvas_title import clamp01, ease_out, FPS, encode

log = logging.getLogger("fvtools.canvas_scene")


def _c4(hexs, alpha=1.0):
    return skia.Color4f(*[int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5)], alpha)


def _col(hexs, alpha=1.0):
    return skia.Paint(_c4(hexs, alpha))



def _accent_stroke(width_px):
    paint = skia.Paint(_c4(ACCENT))
    paint.setStrokeWidth(width_px)
    return paint

def render_frames(kind, a, b, dark=False, dur=3.0, width=1920, height=1080):
    bg, fg = (BG_DARK, TEXT_DARK_BG) if dark else (BG_LIGHT, TEXT_LIGHT_BG)
    t_size = int(width * 0.11)
    s_size = int(width * 0.03)
    st = skia.Typeface.MakeDefault()

    n = int(dur * FPS)
    for f in range(n):
        t = f / FPS
        surface = skia.Surface(width, height)
        c = surface.getCanvas()
        c.clear(_c4(bg))

        if kind == "title":
            font = skia.Font(st, t_size)
            m = font.measureText(a)
            x = (width - m) / 2
            for ch in a:
                cw = font.measureText(ch)
                frac = (x - (width - m) / 2) / max(m, 1)
                p = ease_out(clamp01((t - 0.1 - frac * 0.5) / 0.45))
                if p > 0:
                    c.drawString(ch, x, height / 2 + (1 - p) * 40, font, _col(fg, p))
                x += cw
            up = ease_out(clamp01((t - 0.8) / 0.6))
            if up > 0:
                c.drawLine((width - m) / 2, height / 2 + 30,
                           (width - m) / 2 + m * up, height / 2 + 30,
                           _accent_stroke(6))
            sp = clamp01((t - 1.3) / 0.5)
            if sp > 0 and b:
                sf = skia.Font(st, s_size)
                sm = sf.measureText(b)
                c.drawString(b, (width - sm) / 2, height / 2 + 90, sf, _col(fg, sp * 0.8))

        elif kind == "lower_third":
            # accent bar slides in from left (0-0.5s), text follows (0.3-0.8s),
            # holds, bar retracts (dur-0.6 to dur)
            pin = ease_out(clamp01(t / 0.5))
            pout = clamp01((t - (dur - 0.6)) / 0.6)
            bar_w = width * 0.62 * pin * (1 - ease_out(pout) if pout > 0 else 1)
            bar_h = s_size * 4.2
            bx, by = width * 0.08, height * 0.78
            c.drawRect(skia.Rect.MakeXYWH(bx, by, bar_w, bar_h), _col(ACCENT, 0.92))
            tp = ease_out(clamp01((t - 0.3) / 0.5)) * (1 - clamp01((t - (dur - 0.55)) / 0.5))
            if tp > 0:
                f1 = skia.Font(st, int(s_size * 1.2))
                c.drawString(a, bx + 30, by + bar_h * 0.45, f1, _col("#ffffff", tp))
                if b:
                    f2 = skia.Font(st, s_size)
                    c.drawString(b, bx + 30, by + bar_h * 0.85, f2, _col("#ffffff", tp * 0.85))

        elif kind == "stat_card":
            # number counts up center-left, label fades in beside it
            num_f = skia.Font(st, int(width * 0.16))
            target = int(a) if str(a).isdigit() else 0
            val = round(target * ease_out(clamp01(t / 1.2)))
            nf = skia.Font(st, int(width * 0.16))
            num = str(val)
            nw = nf.measureText(num)
            c.drawString(num, (width - nw) / 2 - width * 0.06, height / 2 + width * 0.05, nf, _col(ACCENT))
            lp = clamp01((t - 1.0) / 0.5)
            if lp > 0 and b:
                lf = skia.Font(st, int(width * 0.045))
                lw = lf.measureText(b)
                c.drawString(b, (width - lw) / 2 + width * 0.06, height / 2 + width * 0.05, lf, _col(fg, lp))

        elif kind == "quote_card":
            # text fades+rises center, thin accent rules grow above and below
            p = ease_out(clamp01((t - 0.2) / 0.7))
            qf = skia.Font(st, int(width * 0.055))
            qw = qf.measureText(a)
            qy = height / 2
            if p > 0:
                c.drawString(a, (width - qw) / 2, qy + (1 - p) * 30, qf, _col(fg, p))
            rp = ease_out(clamp01((t - 0.5) / 0.6))
            if rp > 0:
                rw = width * 0.12 * rp
                paint = _col(ACCENT)
                paint.setStrokeWidth(3)
                c.drawLine((width - rw) / 2, qy - width * 0.05, (width + rw) / 2, qy - width * 0.05, paint)
                c.drawLine((width - rw) / 2, qy + width * 0.05, (width + rw) / 2, qy + width * 0.05, paint)
        else:
            raise ValueError(f"unknown scene kind '{kind}'")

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
