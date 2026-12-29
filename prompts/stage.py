# Included in each standalone scene that contains authored movement.
from manim import *


class StageShots:
    palette = dict(
        ink="#0f172a",
        blue="#075fbc",
        teal="#007e83",
        amber="#ffb53d",
        coral="#ed5d4a",
        mint="#53dcb9",
        violet="#6756cc",
        ice="#a9dafa",
        paper="#f9fcff",
        slate="#425d78",
    )

    @staticmethod
    def local_point(x, y):
        return np.array([(x - 50) / 100, (50 - y) / 100, 0.0])

    def make_part(self, layer, symbols):
        kind = layer[0]
        if kind == "symbol":
            _, name, x, y, size = layer
            layers = symbols[name]
            shape = self.actor({"layers": layers} if layers else {"device": name})
            return shape.scale(size / 100 / max(shape.width, shape.height)).move_to(self.local_point(x, y))
        if kind == "polygon":
            color = self.palette[layer[2]]
            return Polygon(
                *(self.local_point(*p) for p in layer[1]), fill_color=color, fill_opacity=1, stroke_width=0
            )
        _, x, y, w, h, role, *angle = layer
        color = self.palette[role]
        w, h = w / 100, h / 100
        if kind in ("oval", "circle", "ring"):
            part = Ellipse(width=w, height=h)
        elif kind in ("triangle", "diamond"):
            vertices = (
                [UP * h / 2, RIGHT * w / 2, DOWN * h / 2, LEFT * w / 2]
                if kind == "diamond"
                else [UP * h / 2, RIGHT * w / 2 + DOWN * h / 2, LEFT * w / 2 + DOWN * h / 2]
            )
            part = Polygon(*vertices)
        else:
            part = self.plate(w, h, color, min(w, h) * (0.48 if kind == "line" else 0.14))
        if kind == "ring":
            part.set_fill(opacity=0).set_stroke(color, 4)
        else:
            part.set_fill(color, 1).set_stroke(width=0)
        return part.rotate(-sum(angle) * DEGREES).move_to(self.local_point(x, y))

    def actor(self, item):
        if "device" in item:
            group = self.device(item["device"])
            return group.scale(1 / max(group.width, group.height)).move_to(ORIGIN)
        return VGroup(*(self.make_part(layer, item.get("symbols", {})) for layer in item["layers"]))

    def pose_parts(self, original, move, t):
        drawing = original.copy()
        if not move:
            return drawing
        for change in move.get("parts", []):
            drawing = self.pose_parts(drawing, change, t)
        local = "part" in move
        active = VGroup(*(drawing[i - 1] for i in move["part"])) if local else drawing
        if "vertices" in move:
            source = active[0].get_vertices()
            target = np.array([self.local_point(*p) for p in move["vertices"]])
            points = (1 - t) * source + t * target
            active[0].set_points_as_corners([*points, points[0]])
        pivot = self.local_point(*move["pivot"]) if "pivot" in move else active.get_center()
        effect = move.get("effect")
        wave = np.sin(t * PI)
        turn = move.get("turn", 0)
        if effect == "spin":
            turn += 360
        angle = turn * t
        if effect == "tilt":
            angle += 17 * np.sin(t * TAU)
        if angle:
            active.rotate(-angle * DEGREES, about_point=pivot)
        if local:
            if "scale" in move:
                active.scale(1 + (move["scale"] - 1) * t, about_point=pivot)
            if "to" in move or "by" in move:
                start = active.get_center()
                end = (
                    self.local_point(*move["to"])
                    if "to" in move
                    else start + self.local_point(*move["by"]) - self.local_point(0, 0)
                )
                via = move.get("via", [])
                points = via if not via or isinstance(via[0], list) else [via]
                path = [start, *(self.local_point(*p) for p in points), end]
                active.move_to(bezier(path)(t))
        if "stretch" in move:
            for axis, factor in enumerate(move["stretch"]):
                active.stretch(1 + (factor - 1) * t, axis, about_point=pivot)
        if "color" in move:
            # A tint on an entire object must leave its internal details
            # distinguishable. A selected surface can change color fully.
            amount = t if local or len(active) == 1 else t * 0.68
            for part in active.family_members_with_points():
                part.set_color(interpolate_color(part.get_color(), ManimColor(self.palette[move["color"]]), amount))
        if effect == "assemble":
            assembly_t = t
            if self._stage_continuing:
                # Later assemblies start from the previous beat's exact
                # end pose. Pull the parts apart briefly, then settle.
                assembly_t = max(1 - t * 4, (t - 0.25) / 0.75)
            n = len(active)
            for i, part in enumerate(active):
                f = smooth(np.clip(1.65 * assembly_t - 0.65 * i / max(1, n - 1), 0, 1))
                if local:
                    part.scale(0.4 + 0.6 * f, about_point=pivot)
                else:
                    outward = part.get_center() - pivot
                    part.scale(0.67 + 0.33 * f)
                    part.shift((outward * 0.25 + rotate_vector(RIGHT, TAU * i / n) * 0.048) * (1 - f))
        elif effect == "scatter":
            for i, part in enumerate(active):
                direction = part.get_center() - pivot
                if np.linalg.norm(direction) < 0.035:
                    direction = rotate_vector(RIGHT, TAU * i / len(active))
                part.shift(normalize(direction) * 0.48 * t + UP * 0.13 * wave)
                part.rotate((1 if i % 2 == 0 else -1) * 0.53 * t)
        elif effect == "scan":
            for i, part in enumerate(active):
                strength = np.exp(-(((i / max(1, len(active) - 1) - t) * 5) ** 2)) * wave
                part.set_stroke(self.palette["amber"], width=5 * strength, family=True)
        elif effect == "wave":
            for i, part in enumerate(active):
                part.shift(UP * 0.07 * wave * np.sin(t * TAU + i * 0.58))
        elif effect in ("pulse", "highlight", "breathe"):
            active.scale(1 + wave * (0.09 if effect == "breathe" else 0.20), about_point=pivot)
            if effect == "highlight":
                active.set_stroke(self.palette["amber"], width=5 * wave)
        elif effect == "blink":
            active.stretch(1 - 0.94 * wave**6, 1, about_point=pivot)
        elif effect == "bounce":
            active.shift(UP * 0.29 * wave)
        if local and "opacity" in move:
            # Fade to an absolute target. A multiplicative fade cannot bring
            # back a hidden layer, and set_opacity alone would fill open rings.
            for part in active.family_members_with_points():
                fill, stroke = part.get_fill_opacity(), part.get_stroke_opacity()
                if not hasattr(part, "_stage_ink"):
                    part._stage_ink = (fill, stroke)
                a, b = part._stage_ink
                part.set_fill(opacity=fill + (a * move["opacity"] - fill) * t, family=False)
                part.set_stroke(opacity=stroke + (b * move["opacity"] - stroke) * t, family=False)
        return drawing

    @staticmethod
    def along(beat, name, alpha):
        points = beat["knots"]
        if beat["cut"]:
            return points[int(alpha >= 0.5)][name]
        index = min(len(points) - 2, int(alpha * (len(points) - 1)))
        t = alpha * (len(points) - 1) - index
        a, b = points[index][name], points[index + 1][name]
        return [x + (y - x) * t for x, y in zip(a, b)]

    def check_stage(self):
        occupied = []
        for name, item in self._stage_groups.items():
            if item not in self.mobjects and not any(item in g.submobjects for g in self.mobjects):
                continue
            box = self.bounds(item)
            if box[0] < -6.55 or box[2] > 6.55 or box[1] < -3.10 or box[3] > 2.15:
                raise ValueError(f"Off-stage actor: {name}")
            if len(item) > 1 and self.intersects(self.bounds(item[0]), self.bounds(item[1]), 0.025):
                raise ValueError(f"Overlapping illustration and label: {name}")
            for key, other in occupied:
                if self.intersects(box, other, 0.045):
                    raise ValueError(f"Overlapping actors: {name} and {key}")
            occupied.append((name, box))

    def actor_label(self, name, width):
        try:
            return self.label(name, 25, width, bold=True, height=0.65, lines=2)
        except ValueError as exc:
            if "Unreadable label" not in str(exc):
                raise
        # Long identifiers may have no word boundary. Keep every character
        # and the font-size floor within the caption allowance of 0.76.
        mid = (len(name) + 1) // 2
        return self.label(name[:mid] + "\n" + name[mid:], 25, width, bold=True, height=0.67)

    def stage(self, program):
        actors = {k: self.actor(item) for k, item in program["drawings"].items()}
        beats = program["beats"]
        # Fit an illustration once over its range of movement. Re-fitting a rotating
        # part independently on each frame makes the entire subject appear to breathe.
        frames = {}
        for name, actor in actors.items():
            boxes = [self.bounds(actor)]
            source = actor
            for index, beat in enumerate(beats):
                self._stage_continuing = index > 0
                move = beat["moves"].get(name)
                if move:
                    for t in np.linspace(0, 1, 9):
                        pose = self.pose_parts(source, move, t)
                        boxes.append(self.bounds(pose))
                    source = pose
            l, b, r, h = zip(*boxes)
            center = np.array([(min(l) + max(r)) / 2, (min(b) + max(h)) / 2, 0])
            frames[name] = center, max(max(r) - min(l), max(h) - min(b), 0.001)
        labels = {k: self.actor_label(k, width) for k, width in program["widths"].items() if width}
        groups = self._stage_groups = {k: VGroup(actor.copy()) for k, actor in actors.items()}
        for name, label in labels.items():
            groups[name].add(label)
        opacity = {k: 1.0 for k in actors}
        for name in actors:
            first = next((b["moves"][name] for b in beats if name in b["moves"]), {})
            if first == {"opacity": 1}:
                opacity[name] = 0.0

        def update(_, alpha):
            for key, group in groups.items():
                change = beat["moves"].get(key, {})
                x, y, d = self.along(beat, key, alpha)
                drawing = self.pose_parts(actors[key], change, alpha)
                center, size = frames[key]
                drawing.shift(-center)
                left, bottom, right, top = self.bounds(drawing)
                drawing.scale(0.975 * d / max(size, -2 * left, -2 * bottom, 2 * right, 2 * top), about_point=ORIGIN)
                drawing.shift([x, y, 0])
                visible = opacity[key]
                if "part" not in change:
                    visible += (change.get("opacity", visible) - visible) * alpha
                if beat["cut"]:
                    visible *= min(1.0, abs(alpha - 0.5) * 4)
                if visible < 1:
                    drawing.fade(1 - visible)
                group[0].become(drawing)
                if len(group) > 1:
                    group[1].move_to([x, y - d / 2 - 0.395, 0]).set_opacity(visible)

        cast = VGroup(*groups.values())
        beat = beats[0]
        self._stage_continuing = False
        update(cast, 0)
        self.add(cast)
        self.wait(0.25)
        rates = {"smooth": smooth, "linear": linear, "in": lambda t: t * t, "out": lambda t: 1 - (1 - t) ** 2}
        for index, beat in enumerate(beats):
            self._stage_continuing = index > 0
            self.play(UpdateFromAlphaFunc(cast, update), rate_func=rates[beat["ease"]], run_time=beat["seconds"])
            for key, change in beat["moves"].items():
                actors[key] = self.pose_parts(actors[key], change, 1)
                if "opacity" in change and "part" not in change:
                    opacity[key] = change["opacity"]
        self.wait(0.72)
        self._stage_groups = {}
