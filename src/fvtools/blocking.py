"""Plan continuous, caption-aware motion in the renderer's stage coordinates."""

from itertools import combinations, pairwise, product
from math import dist

LEFT, RIGHT, FLOOR, CEILING = -6.48, 6.48, -3.04, 2.08
GAP, LABEL = 0.10, 0.76


def clamp(value, low, high):
    return max(low, min(value, high))


def caption_width(name):
    units = sum(2 if ord(c) > 255 else 1 for c in name)
    return clamp(0.22 * units + 0.14, 1.45, 3.98)


def clear(a, b):
    return (
        a[0] >= b[2] + GAP - 1e-6
        or b[0] >= a[2] + GAP - 1e-6
        or a[1] >= b[3] + GAP - 1e-6
        or b[1] >= a[3] + GAP - 1e-6
    )


class Stage:
    def __init__(self, names, hidden=()):
        self.widths = {k: 0 if k in hidden else caption_width(k) for k in names}
        self.center = -0.06 if any(self.widths.values()) else (FLOOR + CEILING) / 2

    def footer(self, key):
        return LABEL if self.widths[key] else 0.0

    def home(self, names):
        n = len(names)
        rows = n > 4 or (n == 4 and max(self.widths.values()) > 3)
        diameter = 1.48 if rows else (3.86, 3.20, 2.74, 2.22)[n - 1]
        cols = (n + 1) // 2 if rows else n
        result = {}
        for i, key in enumerate(names):
            count = cols if i < cols else n - cols
            step = min(12.72 / count, 5.90)
            y = (1.24 if i < cols else -1.32) if rows else self.center
            result[key] = [(i % cols - (count - 1) / 2) * step, y, diameter]
        return result

    def point(self, x, y):
        return [(x - 50) * 0.112, (50 - y) * 0.044 + self.center]

    def box(self, name, pose):
        x, y, d = pose
        half = max(self.widths[name], d) / 2
        return x - half, y - d / 2 - self.footer(name), x + half, y + d / 2

    def fit(self, name, x, y, d):
        d = clamp(d, 1.18, 4.06)
        half = max(self.widths[name], d) / 2
        return [clamp(x, LEFT + half, RIGHT - half), clamp(y, FLOOR + d / 2 + self.footer(name), CEILING - d / 2), d]

    def place(self, poses, fixed):
        """Try the nearest edge of each obstacle before resorting to a full reflow."""
        result, occupied = {}, []
        for key in sorted(poses, key=lambda name: (name not in fixed, -poses[name][2])):
            x, y, d = poses[key]
            choices = []
            for size in (d, min(d, 2.1), min(d, 1.46)):
                half = max(self.widths[key], size) / 2
                xs, ys = [x], [y]
                for l, b, r, t in occupied:
                    xs.extend([l - half - GAP, r + half + GAP])
                    ys.extend([b - size / 2 - GAP, t + size / 2 + self.footer(key) + GAP])
                for cx, cy in product(xs, ys):
                    candidate = self.fit(key, cx, cy, size)
                    if all(clear(self.box(key, candidate), rect) for rect in occupied):
                        choices.append(candidate)
                if choices and choices[0] == poses[key]:
                    break
            if not choices:
                return self.home(list(poses))
            result[key] = min(choices, key=lambda p: dist(p, poses[key]))
            occupied.append(self.box(key, result[key]))
        return {key: result[key] for key in poses}

    def safe_segment(self, start, end):
        """Prove separation over the entire segment, including between output frames.

        Each edge is linear or bounded by the chord connecting its endpoints
        (max of the drawing and its caption). Solve all four overlap inequalities
        for the interval of times when both axes could intersect.
        """
        boxes = [{k: self.box(k, pose) for k, pose in states.items()} for states in (start, end)]
        for a, b in combinations(start, 2):
            lo, hi = 0.0, 1.0
            for x, y in ((a, b), (b, a)):
                for axis in (0, 1):
                    p, q = (rects[x][axis] - rects[y][axis + 2] - GAP + 1e-6 for rects in boxes)
                    if min(p, q) >= 0:
                        hi = -1
                    elif p >= 0:
                        lo = max(lo, p / (p - q))
                    elif q >= 0:
                        hi = min(hi, p / (p - q))
            if lo < hi:
                return False
        return True

    def safe_path(self, knots):
        return all(self.safe_segment(a, b) for a, b in pairwise(knots))

    def detour(self, start, end):
        """Route crossing pairs through two lanes, or take turns around parked actors."""
        names = list(start)
        if len(names) == 2:

            def lane(poses, order):
                return {k: self.fit(k, poses[k][0], y, min(poses[k][2], 1.46)) for k, y in zip(order, (1.24, -1.32))}

            for order in (names, names[::-1]):
                path = [start, lane(start, order), lane(end, order), end]
                if self.safe_path(path):
                    return path
        for order in (names, names[::-1]):
            path = [start]
            for name in order:
                if start[name] != end[name]:
                    path.append({**path[-1], name: end[name]})
            if len(path) > 1 and self.safe_path(path):
                return path
        return None

    def curve(self, start, end, controls, steps=20):
        if not controls:
            return [start, end]
        result = [start]
        for i in range(1, steps):
            t = i / steps
            poses = {}
            for key, (x, y, d) in start.items():
                a, b, size = end[key]
                pts = [(x, y), *controls.get(key, ()), (a, b)]
                while len(pts) > 1:
                    pts = [((1 - t) * p + t * u, (1 - t) * q + t * v) for (p, q), (u, v) in pairwise(pts)]
                poses[key] = self.fit(key, *pts[0], d + (size - d) * t)
            result.append(poses)
        return [*result, end]

    def plan(self, start, sizes, beats, repairs, conservative=False):
        """Return exactly the piecewise linear paths the standalone scene will follow."""
        names = list(self.widths)
        centers = self.home(names)
        result = []

        def settle(wanted, fixed, index):
            bounded = {k: self.fit(k, *pose) for k, pose in wanted.items()}
            if bounded != wanted:
                repairs.append(dict(beat=index, issue="bounds", action="fit to stage"))
            solution = self.place(bounded, fixed)
            if solution != bounded:
                repairs.append(dict(beat=index, issue="overlap", action="separate objects and labels"))
            return solution

        initial = {}
        for k, (x, y, d) in centers.items():
            if k in start:
                x, y = self.point(*start[k])
            initial[k] = [x, y, d * sizes.get(k, 1)]

        previous = centers if conservative else settle(initial, (), 0)
        for index, beat in enumerate(beats, 1):
            wanted, controls = {}, {}
            for k, (x, y, d) in previous.items():
                move = beat["moves"].get(k, {})
                if "part" not in move:
                    if "to" in move:
                        x, y = self.point(*move["to"])
                    elif "by" in move:
                        x += move["by"][0] * 0.112
                        y -= move["by"][1] * 0.044
                    if "via" in move:
                        via = move["via"]
                        controls[k] = [self.point(*p) for p in (via if isinstance(via[0], list) else [via])]
                    if "scale" in move:
                        d *= move["scale"]
                wanted[k] = [x, y, d]
            fixed = {k for k in names if wanted[k] == previous[k]}
            end = settle(wanted, fixed, index)
            knots = self.curve(previous, end, {} if conservative else controls)
            cut = False
            if not self.safe_path(knots):
                knots = self.detour(previous, end)
                if knots is None:
                    # No collision-free route was found. Never interpolate across this cut.
                    knots, cut = [previous, end], True
                repairs.append(
                    dict(beat=index, issue="crossing", action="cut between poses" if cut else "reroute paths")
                )
            result.append(dict(**beat, knots=knots, cut=cut))
            previous = end
        return result
