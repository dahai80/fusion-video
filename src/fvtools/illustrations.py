"""Reusable parts for missing or underdrawn actors. No shot or timing lives here."""

import itertools
import math
import re

from fvtools.subjects import subject_for

# Vocabulary for falling back from a short action without artwork.
NAMES = {
    "windmill": r"风车|风力发电机|风机|windmill|wind turbine",
    "gear": r"齿轮|\bgear\b",
    "sail": r"帆船|小船|sailboat|sailing boat",
    "bird": r"海鸥|小鸟|seagull|\bgull\b|\bbird\b",
    "balloon": r"气球|balloon",
    "plane": r"纸飞机|飞机|paper (?:airplane|plane)|airplane",
    "bee": r"蜜蜂|\bbee\b",
    "flower": r"花朵|花瓣|鲜花|花苞|flower|petals?",
    "lamp": r"台灯|desk lamp",
    "moon": r"月球|月亮|moon",
    "planet": r"地球|行星|星球|planet|earth",
    "radar": r"雷达|radar",
    "target": r"目标|靶心|\btarget\b",
    "surface": r"水面|涟漪|water surface|ripples?",
    "belt": r"传送带|conveyor",
    "arm": r"机械臂|robot(?:ic)? arm",
    "parcel": r"包裹|快件|\bparcel\b|\bpackage\b",
    "water": r"水滴|雨滴|water drop|droplet",
    "cloud": r"云层|云朵|\bcloud\b",
}
TERMS = re.compile("|".join(f"(?P<{key}>{pattern})" for key, pattern in NAMES.items()), re.IGNORECASE)


def identity(label):
    match = TERMS.search(label)
    return match.lastgroup if match else subject_for(label)


def oval(x, y, w, h, color, angle=0):
    return ["oval", x, y, w, h, color, angle]


def bar(x, y, w, h, color, angle=0):
    return ["box", x, y, w, h, color, angle]


def poly(color, *vertices):
    return ["polygon", [list(p) for p in vertices], color]


def radial(count, cx, cy, distance, w, h, colors):
    parts = []
    for i in range(count):
        angle = 2 * math.pi * i / count
        x, y = cx + math.sin(angle) * distance, cy - math.cos(angle) * distance
        parts.append(oval(x, y, w, h, colors[i % len(colors)], 360 * i / count))
    return parts


def drawing(kind):
    if kind == "windmill":
        return [
            poly("ice", (33, 94), (45, 36), (55, 36), (67, 94)),
            poly("blue", (56, 44), (67, 94), (57, 94)),
            bar(50, 85, 10, 17, "ink"),
            bar(50, 94, 57, 5, "teal"),
            bar(50, 65, 6, 8, "blue"),
            poly("teal", (50, 39), (44, 9), (51, 0), (56, 23)),
            poly("blue", (50, 39), (80, 33), (90, 40), (66, 45)),
            poly("teal", (50, 39), (56, 69), (49, 79), (44, 55)),
            poly("blue", (50, 39), (20, 45), (10, 38), (34, 33)),
            oval(50, 39, 15, 15, "ink"),
            oval(50, 39, 9, 9, "amber"),
        ]
    if kind == "gear":
        return [
            *[bar(50, 50, 19, 97, "blue", i * 30) for i in range(6)],
            oval(50, 50, 77, 77, "blue"),
            oval(50, 50, 60, 60, "ice"),
            oval(50, 50, 37, 37, "teal"),
            oval(50, 50, 21, 21, "ink"),
            *radial(6, 50, 50, 24, 7, 7, ["blue"]),
        ]
    if kind == "sail":
        return [
            bar(50, 42, 4, 77, "ink"),
            poly("coral", (49, 4), (70, 9), (49, 15)),
            poly("teal", (44, 17), (44, 65), (7, 65)),
            poly("amber", (56, 20), (89, 65), (56, 65)),
            poly("ink", (2, 71), (98, 71), (82, 90), (22, 90)),
            poly("blue", (9, 74), (91, 74), (85, 81), (15, 81)),
            bar(52, 94, 85, 4, "teal"),
        ]
    if kind == "bird":
        return [
            poly("slate", (6, 30), (27, 32), (49, 48), (55, 64), (30, 45)),
            poly("paper", (14, 33), (27, 35), (50, 53), (53, 61), (29, 42)),
            oval(50, 59, 41, 16, "ice"),
            oval(32, 53, 16, 16, "paper"),
            poly("amber", (27, 51), (26, 57), (12, 54)),
            oval(31, 51, 4, 4, "ink"),
            poly("blue", (41, 60), (70, 32), (99, 25), (76, 41), (56, 64)),
        ]
    if kind == "balloon":
        return [
            bar(48, 83, 2, 31, "ink", -8),
            poly("ink", (50, 63), (44, 75), (56, 75)),
            oval(50, 36, 57, 68, "coral"),
            oval(40, 20, 10, 19, "paper", 35),
            oval(34, 33, 5, 6, "ice"),
        ]
    if kind == "plane":
        return [
            poly("ink", (2, 48), (98, 4), (68, 97), (42, 67), (29, 80), (27, 59)),
            poly("blue", (7, 48), (94, 8), (29, 57)),
            poly("ice", (30, 59), (94, 8), (33, 76)),
            poly("teal", (34, 61), (95, 9), (67, 92)),
        ]
    if kind == "bee":
        return [
            oval(39, 32, 21, 37, "ice", -36),
            oval(62, 29, 23, 42, "paper", 34),
            oval(50, 56, 70, 45, "ink"),
            oval(47, 56, 61, 41, "amber"),
            bar(35, 56, 9, 39, "ink"),
            bar(55, 56, 9, 42, "ink"),
            oval(76, 54, 29, 30, "ink"),
            oval(82, 51, 7, 7, "paper"),
        ]
    if kind == "flower":
        return [
            *radial(8, 50, 50, 26, 21, 43, ["coral", "violet"]),
            oval(50, 50, 35, 35, "amber"),
            *radial(5, 50, 50, 9, 5, 5, ["ink"]),
        ]
    if kind == "lamp":
        return [
            bar(38, 88, 65, 11, "ink"),
            bar(38, 83, 51, 5, "blue"),
            bar(34, 62, 9, 48, "teal", 18),
            oval(41, 40, 14, 14, "ink"),
            bar(57, 31, 43, 8, "teal", -28),
            oval(75, 22, 12, 12, "ink"),
            oval(77, 44, 18, 18, "amber"),
            poly("blue", (69, 23), (81, 21), (95, 43), (55, 45)),
        ]
    if kind == "arm":
        return [
            bar(30, 91, 56, 12, "ink"),
            bar(28, 68, 18, 42, "blue", 14),
            oval(34, 45, 24, 24, "slate"),
            oval(34, 45, 12, 12, "ice"),
            bar(55, 37, 50, 14, "amber", -21),
            oval(79, 29, 18, 18, "ink"),
            bar(79, 46, 7, 28, "teal"),
            bar(79, 60, 28, 6, "ink"),
            bar(65, 67, 5, 18, "ink"),
            bar(93, 67, 5, 18, "ink"),
        ]
    if kind == "belt":
        return [
            bar(50, 64, 96, 30, "ink"),
            bar(50, 64, 89, 21, "ice"),
            *[oval(17 + i * 22, 64, 16, 16, "teal") for i in range(4)],
            *[bar(17 + i * 22, 64, 4, 13, "ink", 25) for i in range(4)],
            bar(34, 31, 34, 35, "amber"),
            bar(34, 24, 7, 21, "coral"),
        ]
    if kind == "moon":
        return [
            oval(50, 50, 89, 89, "slate"),
            oval(46, 47, 82, 82, "ice"),
            oval(30, 34, 22, 23, "slate"),
            oval(62, 70, 21, 17, "slate", 35),
            oval(40, 61, 10, 10, "slate"),
            oval(68, 28, 12, 10, "slate"),
        ]
    if kind == "planet":
        return [
            oval(50, 50, 94, 94, "blue"),
            oval(46, 45, 83, 82, "teal"),
            poly("mint", (9, 38), (20, 20), (37, 12), (45, 20), (39, 34), (46, 43), (37, 50), (28, 47), (20, 41)),
            poly("mint", (35, 48), (51, 59), (52, 67), (36, 86), (37, 69), (28, 60)),
            poly("ice", (62, 25), (79, 27), (89, 44), (82, 60), (66, 72), (60, 48), (53, 45)),
            oval(42, 25, 24, 4, "paper", -14),
        ]
    if kind == "radar":
        return [
            oval(50, 50, 98, 98, "ink"),
            oval(50, 50, 91, 91, "teal"),
            oval(50, 50, 85, 85, "ink"),
            oval(50, 50, 59, 59, "teal"),
            oval(50, 50, 56, 56, "ink"),
            bar(50, 50, 2, 88, "teal"),
            bar(50, 50, 88, 2, "teal"),
            poly("teal", (50, 50), (50, 7), (65, 10), (78, 17)),
            bar(50, 29, 3, 44, "mint"),
            oval(50, 50, 9, 9, "paper"),
            oval(30, 65, 7, 7, "amber"),
        ]
    if kind == "target":
        return [
            oval(50, 50, d, d, color)
            for d, color in [(90, "blue"), (72, "paper"), (57, "coral"), (38, "paper"), (22, "coral")]
        ]
    if kind == "surface":
        return [
            oval(50, 53, w, w * 0.37, c)
            for w, c in [(97, "blue"), (87, "ice"), (70, "teal"), (55, "ice"), (39, "blue"), (25, "paper")]
        ]
    return []


def substantial(parts):
    """Measure the visible surfaces after occlusion, using a small ownership raster."""
    if not parts:
        return False
    import cv2
    import numpy as np

    paths, roles = [], []
    for part in parts:
        kind = part[0]
        if kind == "polygon":
            paths.append(np.asarray(part[1], float))
            roles.append(part[2])
            continue
        if kind == "symbol":
            _, _name, x, y, w = part
            h, color, angle = w, "symbol", []
        else:
            _, x, y, w, h, color, *angle = part
        if kind in ("oval", "circle", "ring"):
            t = np.linspace(0, math.tau, 33)
            points = np.column_stack((np.cos(t), np.sin(t)))
        elif kind == "triangle":
            points = np.array([[0, -1], [1, 1], [-1, 1]])
        elif kind == "diamond":
            points = np.array([[0, -1], [1, 0], [0, 1], [-1, 0]])
        else:
            points = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
        a = math.radians(sum(angle))
        c, s = math.cos(a), math.sin(a)
        paths.append((points * [w / 2, h / 2]) @ [[c, s], [-s, c]] + [x, y])
        roles.append(None if kind in ("line", "ring") else color)

    points = np.vstack(paths)
    scale = 92 / max(0.01, float(np.ptp(points, axis=0).max()))
    origin = points.min(axis=0)
    mask = np.zeros((96, 96), np.uint8)
    for i, path in enumerate(paths, 1):
        if roles[i - 1]:
            pts = np.rint((path - origin) * scale + 2).astype(np.int32)
            if cv2.contourArea(pts) > 4:
                cv2.fillPoly(mask, [pts], i)
    counts = np.bincount(mask.ravel(), minlength=len(roles) + 1)[1:]
    if counts.sum() < 0.12 * mask.size:
        return False
    # Tiny central accents on an otherwise single-colored tile, or a few
    # unarticulated rectangles, can pass area checks without a useful form.
    if "symbol" not in roles:
        if counts.max() > 0.91 * counts.sum():
            return False
        if len(parts) <= 4 and all(len(p) == 4 and len(set(p[:, 0])) == len(set(p[:, 1])) == 2 for p in paths):
            return False
    # Thin connected moving parts (such as rotor blades) can be substantial
    # as a whole. Measure the union instead of requiring a large single part.
    if counts.max() < 0.05 * mask.size and counts.sum() < 0.26 * mask.size:
        core = cv2.erode((mask > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
        _, _, stats, _ = cv2.connectedComponentsWithStats(core)
        if len(stats) < 2 or stats[1:, cv2.CC_STAT_AREA].max() < 0.045 * mask.size:
            return False
    # Repeated swatches stepping diagonally across an otherwise empty drawing
    # are a common failure even when the nominal colored area looks adequate.
    if len(roles) >= 5 and len(set(roles)) > 4:
        centers = np.asarray([(p.min(axis=0) + p.max(axis=0)) / 2 for p in paths])
        if np.linalg.matrix_rank(centers - centers.mean(axis=0), tol=1 / scale) < 2:
            return False
    if len(roles) >= 3 and all(
        np.allclose(p.min(axis=0), paths[0].min(axis=0)) and np.allclose(p.max(axis=0), paths[0].max(axis=0))
        for p in paths[1:]
    ):
        return False
    visible = [role for role, count in zip(roles, counts) if count >= max(12, counts.sum() * 0.012)]
    return "symbol" in visible or (len(visible) >= 3 and len(set(visible)) >= 2)


def relief(parts, index):
    """Retain the submitted outline as a colored face with a rim and inset."""
    colors = ("blue", "teal", "violet", "coral", "slate", "amber")
    color = colors[index % len(colors)]
    shape = parts[0] if parts else []
    if shape and shape[0] == "symbol":
        shape = []
    if shape and shape[0] == "polygon":
        points = shape[1]
        x, y = (sum(coords) / len(points) for coords in zip(*points))
        if any(abs((a - x) * (d - y) - (b - y) * (c - x)) > 1 for (a, b), (c, d) in itertools.pairwise(points)):
            return [
                poly(c, *((x + (a - x) * s, y + (b - y) * s + dy) for a, b in points))
                for c, s, dy in [("ink", 1, 3), (shape[2], 0.95, 0), ("ice", 0.58, -1)]
            ]
    if shape and shape[0] != "polygon":
        kind, x, y, w, h, base, *angle = shape
        kind = {"line": "box", "ring": "oval"}.get(kind, kind)
        w, h = max(w, h * 0.24), max(h, w * 0.24)
        if base not in ("ice", "paper", "ink"):
            color = base
        return [
            [kind, x, y + dy * h, w * s, h * s, c, *angle]
            for c, s, dy in [("ink", 1, 0.045), (color, 0.92, 0), ("ice", 0.55, -0.04)]
        ] + [oval(x, y, w * 0.22, h * 0.22, color)]
    return [
        poly("ink", (6, 29), (49, 5), (95, 29), (95, 75), (49, 99), (6, 75)),
        poly("ice", (10, 31), (49, 10), (90, 31), (49, 52)),
        poly(color, (10, 36), (47, 56), (47, 93), (10, 72)),
        poly("slate", (52, 56), (90, 36), (90, 72), (52, 93)),
        poly("paper", (20, 51), (36, 60), (36, 66), (20, 57)),
    ]


def profile(name, moves, index):
    """Prefer silhouettes and colors expressed by the brief over a generic symbol."""
    colors = {
        "红|red": "coral",
        "黄|金|orange|gold|yellow": "amber",
        "蓝|blue": "blue",
        "青|绿|teal|green": "teal",
        "紫|violet|purple": "violet",
    }
    color = next(
        (c for k, c in colors.items() if re.search(k, name, re.IGNORECASE)),
        ("blue", "teal", "violet", "coral")[index % 4],
    )
    if re.search(r"晶|钻|宝石|菱形|风筝|diamond|kite|gem|crystal", name, re.IGNORECASE):
        return [
            poly("ink", (50, 2), (93, 40), (50, 97), (7, 40)),
            poly("ice", (50, 7), (50, 39), (13, 39)),
            poly(color, (50, 7), (87, 39), (50, 39)),
            poly(color, (13, 42), (48, 42), (49, 90)),
            poly("slate", (52, 42), (87, 42), (52, 90)),
            poly("paper", (36, 30), (47, 17), (47, 24), (42, 30)),
        ]
    if re.search(r"星星|星形|五角星|\bstar\b", name, re.IGNORECASE):

        def star(r):
            return [
                (
                    50 + math.sin(i * math.pi / 5) * r * (0.5 if i % 2 else 1),
                    50 - math.cos(i * math.pi / 5) * r * (0.5 if i % 2 else 1),
                )
                for i in range(10)
            ]

        return [poly("ink", *star(48)), poly(color, *star(43)), poly("ice", *star(21)), oval(50, 50, 10, 10, color)]
    if re.search(r"摆锤|钟摆|单摆|pendulum", name, re.IGNORECASE):
        return [
            bar(50, 45, 7, 72, "ink"),
            bar(49, 45, 2, 65, "ice"),
            oval(50, 80, 34, 34, color),
            oval(45, 75, 11, 11, "ice"),
            oval(50, 12, 19, 19, "ink"),
            oval(50, 12, 10, 10, "amber"),
        ]
    if re.search(r"灯|信号|signal|light", name, re.IGNORECASE):
        return [
            bar(50, 50, 76, 97, "slate"),
            bar(50, 50, 66, 87, "ink"),
            oval(50, 50, 56, 56, color),
            oval(41, 39, 14, 8, "paper", -30),
            bar(50, 84, 22, 3, "ice"),
        ]
    if re.search(r"球|圆|球体|orb|circle|ball|sphere", name, re.IGNORECASE):
        return [
            oval(50, 50, 94, 94, "ink"),
            oval(49, 47, 89, 87, color),
            oval(34, 25, 24, 11, "ice", -32),
            oval(22, 39, 7, 7, "paper"),
        ]
    if re.search(r"纸|折|单页|sheet|paper", name, re.IGNORECASE):
        return [
            bar(50, 50, 78, 96, "ink"),
            bar(50, 50, 72, 90, "paper"),
            poly("ice", (14, 5), (86, 5), (86, 95)),
            poly(color, (14, 5), (35, 5), (14, 27)),
        ]
    if any(m.get("effect") == "scatter" for m in moves):
        return [
            *radial(11, 50, 50, 28, 12, 32, [color, "teal", "amber"]),
            oval(50, 50, 28, 28, "ink"),
            oval(50, 50, 19, 19, "amber"),
        ]
    return relief([], index)


def mechanism(name):
    """The hinge, moving layer indices and fixed parts belong to the illustration."""
    if re.search(r"剪刀|scissors|shears", name, re.IGNORECASE):
        return "scissors", [
            poly("slate", (52, 56), (40, 7), (35, 1), (35, 19), (46, 56)),
            bar(54, 66, 7, 27, "ink", -14),
            oval(59, 82, 21, 29, "teal", -14),
            oval(59, 82, 11, 18, "paper", -14),
            poly("blue", (48, 56), (60, 7), (65, 1), (65, 19), (54, 56)),
            bar(46, 66, 7, 27, "ink", 14),
            oval(41, 82, 21, 29, "coral", 14),
            oval(41, 82, 11, 18, "paper", 14),
            oval(50, 52, 13, 13, "ink"),
            oval(50, 52, 7, 7, "amber"),
        ]
    if re.search(r"灯塔|lighthouse|beacon tower", name, re.IGNORECASE):
        return "beacon", [
            bar(30, 94, 50, 6, "teal"),
            poly("slate", (8, 91), (50, 91), (39, 37), (20, 37)),
            poly("paper", (12, 88), (46, 88), (37, 38), (22, 38)),
            poly("coral", (17, 62), (41, 62), (43, 74), (15, 74)),
            poly("coral", (20, 45), (39, 45), (40, 51), (19, 51)),
            bar(29, 82, 8, 16, "ink"),
            bar(29, 26, 22, 23, "ink"),
            poly("coral", (12, 17), (46, 17), (29, 4)),
            bar(29, 37, 34, 6, "slate"),
            poly("amber", (34, 25), (94, 9), (94, 39)),
            oval(30, 25, 13, 13, "amber"),
            oval(30, 25, 7, 7, "paper"),
        ]
    if re.search(r"闸门|道闸|栏杆|barrier|gate arm", name, re.IGNORECASE):
        return "barrier", [
            bar(18, 72, 20, 36, "blue"),
            bar(18, 90, 30, 8, "ink"),
            bar(55, 56, 82, 10, "paper"),
            *[bar(32 + i * 16, 56, 7, 10, "coral", 16) for i in range(4)],
            oval(18, 56, 17, 17, "ink"),
            oval(18, 56, 9, 9, "amber"),
        ]
    if re.search(r"表针|时针|指针|钟表|挂钟|时钟|dial|clock", name, re.IGNORECASE):
        return "dial", [
            oval(50, 50, 96, 96, "ink"),
            oval(50, 50, 88, 88, "ice"),
            *radial(12, 50, 50, 37, 3, 8, ["slate"]),
            bar(50, 34, 4, 34, "teal"),
            bar(60, 55, 24, 5, "blue", 26),
            oval(50, 50, 10, 10, "ink"),
            oval(50, 50, 5, 5, "amber"),
        ]
    if re.search(r"方纸|纸张|方形纸|sheet of paper", name, re.IGNORECASE):
        return "sheet", [
            poly("ink", (3, 3), (97, 3), (97, 97), (3, 97)),
            poly("blue", (6, 6), (94, 6), (94, 94)),
            poly("ice", (6, 6), (6, 94), (94, 94)),
            poly("paper", (9, 14), (9, 90), (86, 90)),
        ]
    if re.search(r"风筝|kite", name, re.IGNORECASE):
        return "kite", [
            poly("ink", (46, 1), (80, 25), (46, 72), (12, 25)),
            poly("teal", (46, 6), (46, 25), (17, 25)),
            poly("amber", (46, 6), (46, 25), (75, 25)),
            poly("blue", (17, 27), (45, 27), (45, 66)),
            poly("ice", (48, 27), (75, 27), (48, 66)),
            poly("ink", (45, 69), (47, 69), (40, 83), (52, 98), (37, 83)),
            poly("coral", (28, 75), (47, 88), (52, 75), (29, 87)),
        ]
    if re.search(r"信号灯|红灯|绿灯|黄灯|signal light", name, re.IGNORECASE):
        return "signal", profile(name, [], 0)
    if re.search(r"摆锤|钟摆|单摆|pendulum", name, re.IGNORECASE):
        return "pendulum", profile(name, [], 0)
    return None, []


def artwork(names, design, repairs, conservative=False, icons=None):
    result = {}
    for i, name in enumerate(names):
        kind = (icons or {}).get(name, identity(name))
        layers = design["art"].get(name, [])
        if substantial(layers) and not conservative:
            symbols = {p[1]: drawing(p[1]) for p in layers if p[0] == "symbol"}
            result[name] = {"layers": layers, "symbols": symbols}
            continue
        replacement = drawing(kind)
        if replacement:
            result[name] = {"layers": replacement, "symbol": kind}
        elif kind != "node":
            result[name] = {"device": kind}
        else:
            symbol, body = mechanism(name)
            if body:
                result[name] = {"layers": body, "symbol": symbol}
            else:
                moves = [beat.get("moves", {}).get(name, {}) for beat in design["beats"]]
                thin = not layers or layers[0][0] in ("line", "ring", "symbol") or conservative
                restored = [] if thin else relief(layers, i)
                # An inset that inherits a nearly collinear outline can
                # itself be just a stroke. Check the repair before using it.
                if not substantial(restored):
                    restored = profile(name, moves, i)
                result[name] = {"layers": restored}
        if layers or kind == "node":
            repairs.append(
                dict(
                    issue="sparse",
                    subject=name,
                    action="restore subject detail" if kind != "node" else "add volume and contrast",
                )
            )
    return result
