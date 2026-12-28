# Injected into standalone Manim scenes for structured storyboard shots.
from manim import *


class DirectedShots:
    def plate(self, w, h, fill, radius=0.08, stroke=None, weight=2.8):
        return RoundedRectangle(
            width=w,
            height=h,
            corner_radius=min(w / 2, h / 2, radius),
            fill_color=fill,
            fill_opacity=1,
            stroke_color=stroke or fill,
            stroke_width=weight if stroke else 0,
        )

    def photo(self):
        sky = self.plate(1.72, 1.26, self.accent, 0.10)
        sun = Dot([0.45, 0.28, 0], radius=0.145, color=self.bg)
        ridge = Polygon(
            [-0.72, -0.45, 0],
            [-0.25, 0.24, 0],
            [0.11, -0.20, 0],
            [0.38, 0.02, 0],
            [0.72, -0.45, 0],
            fill_color=self.bg,
            fill_opacity=1,
            stroke_width=0,
        )
        return VGroup(sky, sun, ridge)

    def desktop(self):
        base = self.plate(1.92, 1.15, self.soft, 0.06)
        window = self.plate(1.42, 0.85, self.paper).shift(RIGHT * 0.06)
        folder = VGroup(
            self.plate(0.45, 0.29, self.accent, 0.04),
            self.plate(0.20, 0.10, self.accent, 0.03).shift(LEFT * 0.125 + UP * 0.14),
        )
        folder.shift(LEFT * 0.26)
        rows = VGroup(*[self.plate(w, 0.045, self.muted).shift(RIGHT * (w / 2)) for w in (0.48, 0.37, 0.44)]).arrange(
            DOWN, buff=0.08, aligned_edge=LEFT
        )
        return VGroup(base, window, folder, rows.shift(RIGHT * 0.35))

    def device(self, kind):
        ink, accent, face, soft = self.ink, self.accent, self.paper, self.soft
        if kind == "photo":
            return self.photo()
        if kind in ("screen", "phone", "code"):
            if kind == "phone":
                device = VGroup(
                    self.plate(1.32, 2.38, ink, 0.21),
                    self.plate(1.19, 2.24, face, 0.16),
                    self.plate(0.36, 0.085, ink).shift(UP * 0.97),
                    self.plate(0.40, 0.045, ink).shift(DOWN * 0.97),
                )
                inner = self.desktop().scale(0.59)
            else:
                device = VGroup(
                    self.plate(0.26, 0.58, ink).shift(DOWN * 0.96),
                    self.plate(1.1, 0.09, ink).shift(DOWN * 1.21),
                    self.plate(2.78, 1.77, ink, 0.14),
                    self.plate(2.60, 1.59, face, 0.07),
                )
                if kind == "code":
                    inner = VGroup(
                        *[
                            self.plate(w, 0.09, accent if i in (1, 3) else ink)
                            for i, w in enumerate([0.74, 1.72, 1.26, 1.53, 0.52])
                        ]
                    )
                    inner.arrange(DOWN, aligned_edge=LEFT, buff=0.15)
                    inner[1:4].shift(RIGHT * 0.24)
                else:
                    inner = self.desktop().scale(1.18)
            return VGroup(device, inner)
        if kind == "flash":
            board = self.plate(3.08, 1.37, ["#146469", "#104853"], 0.09, ink, 2)
            pins = VGroup(
                *[
                    self.plate(0.20, 0.071, "#E7BF7B", 0.008).move_to([1.47, y, 0])
                    for y in np.linspace(-0.53, 0.53, 12)
                ]
            )
            hole = Dot(LEFT * 1.39, radius=0.11, color=self.bg, stroke_color="#D2B980", stroke_width=3)
            packages = VGroup()
            for x in (-0.85, -0.03, 0.79):
                case = self.plate(0.73, 1.06, "#152233", 0.045, "#5A7089", 1.7)
                cells = VGroup(*[self.plate(0.13, 0.13, "#6F91AC", 0.015) for _ in range(12)]).arrange_in_grid(
                    4, 3, buff=0.05
                )
                packages.add(VGroup(case, cells).shift(RIGHT * x))
            return VGroup(board, pins, hole, packages)
        if kind == "tool":
            cog = VGroup(
                *[
                    self.plate(0.35, 0.59, ink, 0.06).shift(UP * 0.96).rotate(i * PI / 4, about_point=ORIGIN)
                    for i in range(8)
                ]
            )
            cog.add(
                Dot(radius=1.02, color=ink),
                Dot(radius=0.76, color=face),
                Dot(radius=0.56, color=accent),
                Dot(radius=0.31, color=self.bg),
            )
            return cog
        if kind == "agent":
            badge = self.plate(2.67, 2.18, face, 0.32, ink, 4)
            inset = self.plate(2.42, 1.93, ink, 0.23)
            nodes = self.device("network").scale(0.64)
            for circle in nodes:
                if isinstance(circle, Dot):
                    circle.set_fill("#84C3FF" if circle.width < 0.3 else self.ink)
                else:
                    circle.set_stroke("#87A7C4", width=2.5)
            return VGroup(badge, inset, nodes)
        if kind == "disk":
            shell = self.plate(2.11, 2.48, face, 0.2, ink, 4)
            platter = VGroup(
                Circle(radius=0.86, fill_color=soft, fill_opacity=1, stroke_width=0),
                *[Circle(radius=r, color=face, stroke_width=1.8) for r in (0.42, 0.55, 0.69)],
                Dot(radius=0.23, color=ink),
                Dot(radius=0.105, color=face),
            ).shift(UP * 0.20)
            arm = Line([0.62, -0.86, 0], [0.30, -0.13, 0], color=ink, stroke_width=13)
            return VGroup(
                shell,
                platter,
                arm,
                Dot(arm.get_start(), radius=0.15, color=ink),
                Dot(arm.get_end(), radius=0.104, color=accent),
                self.plate(0.65, 0.085, accent).shift(LEFT * 0.47 + DOWN * 0.92),
            )
        if kind == "gateway":
            shell = self.plate(2.40, 1.48, face, 0.22, ink, 4)
            links = VGroup(
                *[
                    Arrow([-0.82 * d, y, 0], [0.82 * d, y, 0], buff=0, color=color, stroke_width=7, tip_length=0.25)
                    for d, y, color in ((1, 0.26, accent), (-1, -0.26, ink))
                ]
            )
            return VGroup(shell, links)
        if kind == "server":
            rows = VGroup()
            for i in range(3):
                row = VGroup(
                    self.plate(2.52, 0.60, face, 0.10, ink, 4),
                    self.plate(1.05, 0.075, ink).shift(LEFT * 0.45),
                    Dot(RIGHT * 0.93, radius=0.083, color=accent),
                )
                rows.add(row)
            return rows.arrange(DOWN, buff=0.13)
        if kind == "cloud":
            return VGroup(
                *[
                    Dot([x, y, 0], radius=r, color=ink)
                    for x, y, r in ((-0.78, -0.15, 0.57), (-0.1, 0.28, 0.78), (0.75, -0.09, 0.63))
                ],
                self.plate(1.55, 0.94, ink, 0).shift(DOWN * 0.25),
                self.plate(1.12, 0.082, face).shift(DOWN * 0.15),
            )
        if kind == "chip":
            pins = VGroup(
                *[self.plate(0.085, 0.30, self.muted).move_to([x, 1.0, 0]) for x in np.linspace(-0.66, 0.66, 6)]
            )
            sides = VGroup(*[pins.copy().rotate(i * PI / 2, about_point=ORIGIN) for i in range(4)])
            return VGroup(
                sides,
                self.plate(1.92, 1.92, ink, 0.18),
                self.plate(1.46, 1.46, face, 0.10),
                self.plate(1.04, 1.04, accent, 0.07),
                Dot(UL * 0.35, radius=0.07, color=face),
            )
        if kind == "database":
            stack = VGroup()
            for y in (-0.60, 0, 0.60):
                base = Ellipse(
                    width=2.30, height=0.68, color=ink, stroke_width=3, fill_color=soft, fill_opacity=1
                ).shift(UP * (y - 0.22))
                top = base.copy().set_fill(face).shift(UP * 0.48)
                wall = Rectangle(width=2.30, height=0.48, stroke_width=0, fill_color=soft, fill_opacity=1).shift(
                    UP * (y + 0.02)
                )
                edges = VGroup(
                    *[Line([x, y - 0.22, 0], [x, y + 0.26, 0], color=ink, stroke_width=3) for x in (-1.15, 1.15)]
                )
                light = Dot([0.64, y - 0.24, 0], radius=0.065, color=accent)
                stack.add(VGroup(base, wall, edges, top, light))
            return stack
        if kind == "review":
            sheet = self.device("document")
            p = np.array([0.66, -0.60, 0])
            seal = Dot(p, radius=0.65, color=accent, stroke_width=4, stroke_color=face)
            tick = VMobject(color=face, stroke_width=8)
            tick.set_points_as_corners([p + LEFT * 0.34, p + LEFT * 0.11 + DOWN * 0.22, p + RIGHT * 0.35 + UP * 0.25])
            return VGroup(sheet, seal, tick)
        if kind == "payment":
            card = self.plate(2.60, 1.67, ink, 0.19)
            band = self.plate(2.60, 0.30, accent, 0).shift(UP * 0.29)
            chip = self.plate(0.49, 0.35, "#F4C27B", 0.08).shift(LEFT * 0.86 + DOWN * 0.36)
            marks = VGroup(*[self.plate(0.24, 0.08, face) for _ in range(4)])
            marks.arrange(RIGHT, buff=0.12).shift(RIGHT * 0.32 + DOWN * 0.50)
            return VGroup(card, band, chip, marks)
        if kind == "deploy":
            base = self.device("cloud")
            arrow = Polygon(
                [-0.43, 0.28, 0],
                [0, 0.74, 0],
                [0.43, 0.28, 0],
                [0.15, 0.28, 0],
                [0.15, -0.15, 0],
                [-0.15, -0.15, 0],
                [-0.15, 0.28, 0],
                stroke_width=0,
                fill_color=face,
                fill_opacity=1,
            )
            base[-1].shift(DOWN * 0.26)
            return VGroup(base, arrow)
        if kind == "document":
            paper = self.plate(1.86, 2.36, face, 0.13, ink, 3.5)
            lines = VGroup(
                *[
                    self.plate(w, 0.095, accent if i == 0 else self.muted)
                    for i, w in enumerate((0.95, 1.32, 1.1, 1.25, 0.75))
                ]
            )
            lines.arrange(DOWN, aligned_edge=LEFT, buff=0.19).shift(UP * 0.14)
            stamp = self.plate(0.41, 0.22, accent).move_to([0.46, -0.83, 0])
            return VGroup(paper, lines, stamp)
        if kind in ("network", "training", "inference", "attention"):
            net = VGroup()
            nodes = [
                [np.array([x, y, 0]) for y in np.linspace(-h, h, n)]
                for x, h, n in ((-1.03, 0.74, 3), (0, 1.04, 4), (1.03, 0.49, 2))
            ]
            for column, following in zip(nodes, nodes[1:]):
                for a in column:
                    for b in following:
                        net.add(Line(a, b, color=self.muted, stroke_width=2.2))
            for i, column in enumerate(nodes):
                for pt in column:
                    net.add(Dot(pt, radius=0.16, color=ink), Dot(pt, radius=0.114, color=accent if i == 1 else face))
            return net
        if kind in ("water", "rain"):

            def drop():
                path = VMobject(fill_color=accent, fill_opacity=1, stroke_width=0)
                path.start_new_path(UP * 1.12)
                path.add_cubic_bezier_curve_to([-0.25, 0.54, 0], [-0.90, 0.04, 0], LEFT * 0.78 + DOWN * 0.36)
                path.add_cubic_bezier_curve_to([-0.55, -1.35, 0], [0.55, -1.35, 0], RIGHT * 0.78 + DOWN * 0.36)
                path.add_cubic_bezier_curve_to([0.90, 0.04, 0], [0.25, 0.54, 0], UP * 1.12)
                shine = Arc(radius=0.57, start_angle=PI, angle=1.09, color=face, stroke_width=6).shift(DOWN * 0.23)
                return VGroup(path, shine)

            if kind == "water":
                return drop()
            drops = VGroup(
                *[drop().scale(0.24).shift(RIGHT * i * 0.58 + DOWN * (1.22 - abs(i) * 0.11)) for i in (-1, 0, 1)]
            )
            return VGroup(self.device("cloud").scale(0.82), drops)
        # Neutral, dimensional modules for abstract stations. Do not invent a physical device.
        module = VGroup()
        for x, y, z in ((0, 0.70, 0), (-0.82, -0.31, 1), (0.82, -0.31, 2)):
            top = np.array([x, y + 0.45, 0])
            left = np.array([x - 0.74, y + 0.08, 0])
            right = np.array([x + 0.74, y + 0.08, 0])
            front = np.array([x, y - 0.29, 0])
            down = DOWN * 0.73
            for pts, color in (
                ((left, front, front + down, left + down), self.muted),
                ((front, right, right + down, front + down), ink),
                ((left, top, right, front), accent if z == 0 else face),
            ):
                module.add(Polygon(*pts, stroke_width=2.3, color=self.bg, fill_color=color, fill_opacity=1))
        return module

    def packet(self, payload):
        if payload == "image":
            return self.photo()
        if payload == "screen":
            return self.desktop()
        if payload == "touch":
            pointer = Polygon(
                [-0.42, 0.56, 0],
                [0.45, 0.08, 0],
                [0.12, -0.02, 0],
                [0.34, -0.41, 0],
                [0.11, -0.54, 0],
                [-0.12, -0.15, 0],
                [-0.35, -0.40, 0],
                fill_color=self.accent,
                fill_opacity=1,
                stroke_width=3,
                stroke_color=self.bg,
            )
            return VGroup(pointer)
        return VGroup(*[self.plate(0.26, 0.26, self.accent, 0.055) for _ in range(9)]).arrange_in_grid(
            3, 3, buff=0.055
        )

    def route(self, labels, kinds, payload="data", reverse=False):
        n = len(labels)
        span = 4.25 if n == 2 else 4.93
        forward = LEFT if reverse else RIGHT
        xs = np.linspace(-span, span, n) * forward[0]
        y = -0.02
        cap = {2: 3.24, 3: 2.67, 4: 2.03}[n]
        stations = []
        for x, label, kind in zip(xs, labels, kinds):
            item = self.device(kind)
            item.scale(cap / max(item.width, item.height)).move_to([x, y, 0])
            name = self.label(label, 32, 12.1 / n, bold=True, height=0.86, lines=2).move_to([x, -2.30, 0])
            stations.append(VGroup(item, name))
        if self.promo and n == 2 and payload in ("screen", "touch"):
            # Use a consistent landscape display for both halves of a remote-control demonstration.
            for i, kind in enumerate(kinds):
                if kind == "phone":
                    frame = VGroup(
                        self.plate(3.57, 1.96, ["#A6B6C8", "#334151"], 0.29),
                        self.plate(3.48, 1.88, "#070D15", 0.26),
                        self.plate(0.092, 0.42, "#415362").shift(LEFT * 1.57),
                    )
                    stations[i][0] = VGroup(frame, self.desktop().scale(1.36)).move_to([xs[i], y, 0])
        for i, (item, name) in enumerate(stations):
            self.reserve(f"station {i + 1}", item, pad=0.13)
            self.reserve(f"label {i + 1}", name)
        # A receiver must not already show the content that has yet to arrive.
        if payload == "screen" and kinds[-1] in ("screen", "phone"):
            stations[-1][0][1].set_opacity(0)
        self.add(stations[0])
        tracks = VGroup()
        for left, right in zip(stations, stations[1:]):
            a = left[0].get_edge_center(forward) + forward * 0.18
            b = right[0].get_edge_center(-forward) - forward * 0.18
            tracks.add(Line(a, b, stroke_color=self.soft, stroke_width=5))
        self.add(tracks)
        if reverse:
            self.add(*stations[1:])
            self.wait(0.16)
        else:
            self.play(
                LaggedStart(*[FadeIn(s, shift=-forward * 0.30) for s in stations[1:]], lag_ratio=0.23),
                run_time=0.64 if self.promo else 0.88,
            )
        packet = self.packet(payload)
        for i, track in enumerate(tracks):
            source, dest = stations[i][0], stations[i + 1][0]
            route = Arrow(
                track.get_start(),
                track.get_end(),
                buff=0,
                color=self.accent,
                stroke_width=6,
                tip_length=min(0.27, track.width * 0.20),
                max_stroke_width_to_length_ratio=8,
            )
            start, end = track.get_start(), track.get_end()
            if kinds[i] == "disk":
                self.play(
                    Rotate(source[2:5], -0.38, about_point=source[2].get_start()),
                    run_time=0.48,
                    rate_func=there_and_back,
                )
            if i:
                self.play(stations[i][1].animate.set_color(self.ink), run_time=0.18)
            # Respect the narrowest gap on this leg, including four-stop routes.
            packet.scale_to_fit_width(min(0.78 if payload == "touch" else 1.30, 0.60 * track.width))
            packet.move_to(start)
            if payload == "touch" and kinds[i] == "phone":
                tap = Circle(radius=0.15, color=self.accent, stroke_width=5).move_to(source[1][2])
                self.play(
                    FadeOut(tap, scale=3), source[1][2].animate(rate_func=there_and_back).scale(0.78), run_time=0.34
                )
            self.play(FadeIn(packet, shift=forward * 0.36, scale=0.46), run_time=0.38)
            # One continuous movement: the object leads and the traversed path remains.
            travel = ArcBetweenPoints(start, end, angle=-0.88 * forward[0])
            self.play(
                GrowArrow(route),
                MoveAlongPath(packet, travel),
                run_time=(1.06 if self.promo else 1.55) + 0.11 * track.width,
                rate_func=smooth,
            )
            incoming = packet.copy().move_to(dest).scale(0.62)
            if payload == "screen" and kinds[i + 1] in ("screen", "phone"):
                incoming = self.desktop().scale_to_fit_width(dest[1].width).move_to(dest[1])
                self.play(Transform(packet, incoming), run_time=0.46)
                dest[1].become(incoming)
                self.remove(packet)
            elif payload == "touch" and kinds[i + 1] in ("screen", "phone"):
                target = dest[1][2]
                pointer = packet.copy().scale_to_fit_width(0.38).move_to(target.get_center() + DR * 0.15)
                self.play(Transform(packet, pointer), run_time=0.42)
                ripple = Circle(radius=0.12, color=self.accent, stroke_width=4).move_to(target)
                self.play(
                    FadeOut(ripple, scale=3.3),
                    target.animate(rate_func=there_and_back).scale(0.81),
                    dest[1][3].animate.set_color(self.accent),
                    FadeOut(packet),
                    run_time=0.49,
                )
            elif payload == "image" and kinds[i + 1] == "chip":
                stored = self.photo().scale_to_fit_width(dest[2].width * 0.80).move_to(dest[2])
                self.play(Transform(packet, stored), FadeOut(dest[3:]), run_time=0.50)
                self.add(packet.copy())
                self.remove(packet)
                packet = self.photo()
            elif payload == "image" and kinds[i + 1] == "screen":
                incoming.scale_to_fit_width(dest[1].width * 0.71).move_to(dest[1])
                self.play(Transform(packet, incoming), FadeOut(dest[1]), run_time=0.48)
                self.add(packet.copy())
                self.remove(packet)
                packet = self.packet(payload).scale_to_fit_width(incoming.width)
            else:
                self.play(
                    FadeOut(packet, shift=forward * 0.44, scale=0.42),
                    dest.animate(rate_func=there_and_back).scale(1.07),
                    run_time=0.53,
                )
            self.play(stations[i + 1][1].animate.set_color(self.accent), run_time=0.25)
        self.wait(1.05 if self.promo else 1.30)

    def zero_readings(self, labels, unit):
        # With no positive observations, show the shared value once. Never draw a minimum-height bar.
        center = np.array([0, 0.07, 0])
        dial = VGroup(Dot(center, radius=1.91, color=self.soft), Dot(center, radius=1.67, color=self.accent))
        suffix = unit if unit in ("%", "％") else (" " + unit if unit else "")
        value = self.label(f"0{suffix}", 91, 2.80, self.paper, True, height=1.28).move_to(center)
        self.reserve("shared zero", dial)
        self.add(dial[0])
        pitch = 12.32 / len(labels)
        readings = []
        for i, label in enumerate(labels):
            name = self.label(label, 30, pitch - 0.15, bold=True, height=0.80, lines=2)
            name.move_to([(i - (len(labels) - 1) / 2) * pitch, -2.49, 0])
            self.reserve(f"zero category {i + 1}", name)
            readings.append(FadeIn(name, shift=UP * 0.12))
        self.play(LaggedStart(*readings, lag_ratio=0.60), FadeIn(dial[1]), run_time=0.52 + 0.37 * len(labels))
        self.play(FadeIn(value, shift=UP * 0.18), run_time=0.52)
        self.wait(1.50)

    def compare(self, labels, values, unit=""):
        # A shared zero and one linear scale, including for zero-valued observations.
        if not any(values):
            return self.zero_readings(labels, unit)
        if len(labels) >= 3:
            return self.columns(labels, values, unit)
        maximum = max(values)
        n = len(labels)
        pitch = min(1.90, 4.45 / n)
        top = -0.36 + (n - 1) * pitch / 2
        left = -3.19
        rows = []
        for i, (label, value) in enumerate(zip(labels, values)):
            y = top - i * pitch
            color = self.accent if i == n - 1 else self.ink
            name = self.label(label, 32, 2.69, bold=True, height=pitch - 0.21, lines=3)
            name.move_to([-6.22, y, 0], aligned_edge=LEFT)
            number = self.label(f"{value}", 54 if n < 4 else 43, 1.90, color, bold=True)
            result = VGroup(number)
            if unit:
                result.add(self.label(unit, 25, 1.16, color))
                result.arrange(RIGHT, buff=0.11, aligned_edge=DOWN)
            if result.width > 2.37:
                result.scale_to_fit_width(2.37)
            result.move_to([6.22, y, 0], aligned_edge=RIGHT)
            bar_height = 0.66 if n < 4 else 0.48
            rail = self.plate(6.78, bar_height, self.soft, 0).move_to([left, y, 0], aligned_edge=LEFT)
            self.reserve(f"category {i + 1}", name)
            self.reserve(f"bar {i + 1}", rail)
            self.reserve(f"value {i + 1}", result)
            self.add(name, rail)
            anims = [FadeIn(result, shift=RIGHT * 0.12)]
            if value:
                bar = self.plate(value / maximum * 6.78, bar_height, color, 0).move_to(rail, aligned_edge=LEFT)
                anims.append(GrowFromEdge(bar, LEFT))
            rows.append(AnimationGroup(*anims, lag_ratio=0))
        self.play(LaggedStart(*rows, lag_ratio=0.82), run_time=0.55 + 1.02 * n)
        # For two points the gap itself can carry the signed change, without a second scale.
        if n == 2 and values[0] != values[1]:
            from decimal import Decimal

            delta = Decimal(str(values[1])) - Decimal(str(values[0]))
            text = f"{delta:+f}".replace("-", "−")
            if unit:
                # A subtraction of two percentages is a change in percentage points.
                if unit in ("%", "％"):
                    text += " 个百分点" if any(ord(c) > 0x2E80 for c in "".join(labels)) else " pp"
                else:
                    text += f" {unit}"
            gap = abs(values[1] - values[0]) / maximum * 6.78
            x = left + sum(values) / maximum * 3.39
            if gap >= 1.22:
                bracket = Line([x - gap / 2, -0.55, 0], [x + gap / 2, -0.55, 0], stroke_width=2.5, color=self.accent)
                ticks = VGroup(
                    *[
                        Line(p + UP * 0.08, p + DOWN * 0.08, stroke_width=2.5, color=self.accent)
                        for p in (bracket.get_start(), bracket.get_end())
                    ]
                )
                label = self.label(text, 25, min(2.5, gap + 0.7), self.accent, bold=True)
                label.next_to(bracket, UP, buff=0.12)
                self.reserve("change", VGroup(bracket, ticks, label))
                self.play(Create(bracket), FadeIn(ticks), FadeIn(label, shift=UP * 0.09), run_time=0.54)
        self.wait(1.35 if self.promo else 1.85)

    def columns(self, labels, values, unit):
        n = len(labels)
        pitch, bottom = 12.0 / n, -1.72
        width = pitch * 0.55
        maximum = max(values)
        baseline = self.plate(11.98, 0.06, self.muted, 0).move_to([0, bottom - 0.03, 0])
        self.add(baseline)
        groups = []
        for i, (label, value) in enumerate(zip(labels, values)):
            x = (i - (n - 1) / 2) * pitch
            name = self.label(label, 31, pitch - 0.20, bold=True, height=0.87, lines=2)
            name.move_to([x, -2.39, 0])
            self.reserve(f"column label {i + 1}", name)
            color = self.accent if i == n - 1 else self.ink
            height = value / maximum * 2.75
            suffix = unit if unit in ("%", "％") else (" " + unit if unit else "")
            number = self.label(f"{value}{suffix}", 40, pitch - 0.16, color, True, height=0.57)
            number.move_to([x, bottom + height + 0.51, 0])
            self.reserve(f"measurement {i + 1}", number)
            self.add(name)
            anims = [FadeIn(number, shift=UP * 0.08)]
            if height:
                bar = self.plate(width, height, color, 0).move_to([x, bottom, 0], aligned_edge=DOWN)
                self.reserve(f"column {i + 1}", bar)
                anims.append(GrowFromEdge(bar, DOWN))
            groups.append(AnimationGroup(*anims))
        self.play(LaggedStart(*groups, lag_ratio=0.64), run_time=0.61 + 0.83 * n)
        self.wait(1.40 if self.promo else 1.80)

    def squares(self, legs):
        self.show_leg_squares(*legs)

    def layers(self, labels):
        n = len(labels)
        pitch = min(1.38, 3.35 / (n - 1))
        layers = []
        for i, name in enumerate(labels):
            y = (n - 1 - 2 * i) * pitch / 2 - 0.36
            p = np.array([-3.16, y, 0])
            vertices = [p + v for v in (LEFT * 2.76, UP * 0.80, RIGHT * 2.76, DOWN * 0.80)]
            a, b, c, d = vertices
            depth = DOWN * 0.20
            face = self.accent if i == 0 else self.paper
            edge = self.accent if i == 0 else self.muted
            top = Polygon(a, b, c, d, fill_color=face, fill_opacity=1, color=edge, stroke_width=2.3)
            side = Polygon(
                a,
                d,
                c,
                c + depth,
                d + depth,
                a + depth,
                fill_color=self.soft,
                fill_opacity=1,
                color=edge,
                stroke_width=2.3,
            )
            leader = Line(c + RIGHT * 0.16, [1.00, y, 0], stroke_width=2.4, color=self.muted)
            dot = Dot(leader.get_end(), color=edge, radius=0.057)
            label = self.label(
                name, 37, 4.78, self.accent if i == 0 else self.ink, True, height=pitch - 0.24, lines=2
            )
            label.move_to([1.28, y, 0], aligned_edge=LEFT)
            self.reserve(f"layer {i + 1}", label)
            # The surface pattern follows the projection so the stack reads even without color.
            mesh = VGroup()
            for j in range(1, 7):
                t = j / 7
                for start, end in ((a + t * (b - a), d + t * (c - d)), (a + t * (d - a), b + t * (c - b))):
                    mesh.add(
                        Line(
                            start,
                            end,
                            stroke_width=1.3,
                            stroke_opacity=0.27,
                            color=self.paper if i == 0 else self.muted,
                        )
                    )
            layers.append((VGroup(side, top, mesh), VGroup(leader, dot), label))
        base, leader, label = layers[-1]
        self.add(base, leader, label)
        self.wait(0.30)
        for slab, line, text in reversed(layers[:-1]):
            self.play(FadeIn(slab, shift=DOWN * 0.82), run_time=0.58)
            self.play(Create(line), FadeIn(text, shift=RIGHT * 0.23), run_time=0.55)
            self.wait(0.35)
        self.wait(1.35)

    def landscape(self, variant=0):
        # Hand-built prints, all in the same aspect ratio, from morning to dusk.
        palettes = [
            ("#6FA6C3", "#FFC791", "#75829F", "#354E70", "#233557", "#82B7C5"),
            ("#528BD7", "#FFD0A4", "#827EA0", "#375D8C", "#193755", "#62B4D2"),
            ("#91C3C7", "#FCF2CE", "#6FA4A5", "#477982", "#164854", "#86C7C8"),
        ]
        blue, gold, distant, middle, near, water = palettes[variant % 3]

        def fill(vertices, color):
            return Polygon(*[[x, y, 0] for x, y in vertices], stroke_width=0, fill_opacity=1, fill_color=color)

        sky = Rectangle(
            width=4.8, height=2.8, fill_color=[blue, gold, gold], stroke_width=0, fill_opacity=1
        ).set_sheen_direction(DOWN)
        sun = Dot([1.08 - 0.19 * variant, 0.63, 0], radius=0.32, color="#FFF3CF")
        horizon = -0.47
        peaks = [
            (-2.40, -0.04),
            (-2.04, 0.34),
            (-1.78, 0.21),
            (-1.23, 0.82),
            (-1.08, 0.68),
            (-0.91, 0.77),
            (-0.38, 0.14),
            (-0.13, 0.31),
            (0.40, -0.14),
            (0.86, 0.13),
            (1.23, -0.04),
            (1.83, 0.44),
            (2.4, 0.11),
        ]
        far = fill(peaks + [(2.4, horizon), (-2.4, horizon)], distant)
        snow = fill(
            [
                (-1.68, 0.32),
                (-1.23, 0.82),
                (-1.08, 0.68),
                (-0.91, 0.77),
                (-0.57, 0.36),
                (-0.95, 0.54),
                (-1.09, 0.42),
                (-1.25, 0.60),
            ],
            "#E7E8F0",
        )
        lake = fill([(-2.4, horizon), (2.4, horizon), (2.4, -1.4), (-2.4, -1.4)], water)
        ridge = fill(
            [(-2.4, 0.24), (-1.92, 0.08), (-1.39, -0.04), (-1, -0.26), (-0.61, -0.30), (-0.17, -0.55), (-2.4, -0.55)],
            middle,
        )
        shore = fill([(2.4, 0.36), (2.02, 0.06), (1.77, -0.17), (1.37, -0.28), (0.63, -0.63), (2.4, -0.70)], near)
        land = fill(
            [
                (-2.4, -0.15),
                (-1.86, -0.40),
                (-1.62, -0.50),
                (-1.16, -0.61),
                (-0.88, -0.79),
                (0.18, -1.05),
                (-1.02, -1.09),
                (-2.4, -1.33),
            ],
            near,
        )
        reflection = VGroup(
            *[
                self.plate(w, 0.025, "#FFE0B6").move_to(
                    [1.02 - 0.19 * variant + 0.10 * np.sin(i * 4), -0.73 - i * 0.077, 0]
                )
                for i, w in enumerate((0.65, 0.42, 0.53, 0.37, 0.48, 0.24, 0.17))
            ]
        )
        conifers = VGroup()
        for i in range(13):
            x = -2.31 + i * 0.095
            h = (0.24 + 0.38 * (1 - i / 14)) * (0.9 + 0.3 * np.cos(i * 3))
            y = -0.4 - (x + 2.3) * 0.38
            conifers.add(fill([(x - 0.082, y), (x, y + h), (x + 0.082, y)], near))
        return VGroup(sky, sun, far, snow, lake, ridge, reflection, shore, land, conifers)

    def device_close_up(self, phone, title, caption, code=False, gallery=False):
        # A local vector demonstration: one thumbnail opens into the same image.
        x, y = 2.96, 0.15 if phone else 0.34
        center = np.array([x, y, 0])
        r = 0.53 if phone else 0.22
        height = 3.71 if phone else 4.08
        edge = ["#8190A2", "#D6E4F1", "#323D4A", "#90A4B9"]
        bezel = self.plate(6.92, height, edge, r)
        glass = self.plate(6.82, height - 0.10, "#05090E", r - 0.04)
        surface = self.plate(6.56, height - 0.35, ["#253B55", "#0C1826"], r - 0.12)
        frame = VGroup(bezel, glass, surface)
        if phone:
            frame.add(
                self.plate(0.17, 0.68, "#030508").shift(LEFT * 3.08),
                Dot(LEFT * 3.08 + UP * 0.17, radius=0.046, color="#21364D"),
                self.plate(1.45, 0.04, "#D7E2EF").shift(DOWN * 1.51),
            )
        else:
            foot = Polygon(
                [-0.50, -1.96, 0],
                [0.50, -1.96, 0],
                [0.72, -2.74, 0],
                [-0.72, -2.74, 0],
                stroke_width=0,
                fill_opacity=1,
                fill_color=["#3C4959", "#8898A8", "#536272"],
            )
            frame = VGroup(foot, self.plate(2.06, 0.11, edge).shift(DOWN * 2.74), frame)
        frame.shift(center)
        self.reserve("device", frame)
        # A single working surface, with a consistent target for the tap and the expansion.
        pane = self.plate(5.40, 2.72, "#111D2A", 0.14, "#55677A", 1.5)
        toolbar = Line([-2.68, 0.90, 0], [2.68, 0.90, 0], color="#354557", stroke_width=1.6)
        controls = VGroup(*[Dot(radius=0.052, color=c) for c in ("#8A9DB0", "#60768B", "#506478")])
        controls.arrange(RIGHT, buff=0.07).move_to([-2.27, 1.13, 0])
        sidebar = Line([-1.20, 0.9, 0], [-1.20, -1.34, 0], color="#354557", stroke_width=1.6)
        rows = VGroup()
        for i in range(5):
            item = VGroup(
                self.plate(0.16, 0.13, "#84C3FF" if i == 1 else "#63788F", 0.025),
                self.plate(0.57 + 0.12 * (i % 2), 0.065, "#C5D3DF" if i == 1 else "#63788F"),
            )
            item.arrange(RIGHT, buff=0.14).move_to([-2.44, 0.51 - 0.36 * i, 0], aligned_edge=LEFT)
            rows.add(item)
        active = self.plate(1.30, 0.31, "#264562").move_to([-1.95, 0.15, 0])
        window = VGroup(pane, toolbar, controls, sidebar, active, rows).shift(center)
        if code:
            self.add(frame, window)
            samples = ("def run(task):", "    job = prepare(task)", "    return execute(job)", "", "run(task)")
            lines = VGroup()
            for i, source in enumerate(samples):
                if not source:
                    continue
                text = self.label(source.strip(), 15, 3.28, color="#75C7FF" if i in (0, 4) else "#E1EDFF")
                text.move_to(
                    center + np.array([-0.96 + (0.29 if source.startswith(" ") else 0), 0.57 - i * 0.39, 0]),
                    aligned_edge=LEFT,
                )
                lines.add(text)
            self.play(FadeIn(title, shift=UP * 0.18), run_time=0.48)
            self.play(
                LaggedStart(*[AddTextLetterByLetter(row, time_per_char=0.035) for row in lines], lag_ratio=0.86),
                run_time=1.85,
            )
            self.play(FadeIn(caption, shift=UP * 0.12), run_time=0.35)
            self.wait(1.1)
            return
        tiles = VGroup()
        for i in range(6):
            if gallery:
                tile = self.landscape(i).scale_to_fit_width(1.02)
            else:
                tile = self.device("document").scale_to_fit_height(0.74)
            if i != 1:
                tile.set_opacity(0.58)
            tile.move_to(center + np.array([-0.46 + 1.21 * (i % 3), 0.27 - 1.01 * (i // 3), 0]))
            tiles.add(tile)
        selected = tiles[1]
        self.add(frame, window, tiles)
        self.play(FadeIn(title, shift=UP * 0.18), run_time=0.43)
        mark = SurroundingRectangle(selected, buff=0.07, corner_radius=0.08, color="#70CAFF", stroke_width=3.5)
        pointer = self.packet("touch").scale_to_fit_width(0.38)
        pointer[0].set_fill("#FFFFFF").set_stroke("#15202A", width=2)
        pointer.move_to(center + np.array([2.13, -0.88, 0]))
        if not phone:
            self.play(FadeIn(pointer), run_time=0.22)
            self.play(pointer.animate.move_to(selected.get_center() + DR * 0.20), run_time=0.58)
        ring = Circle(radius=0.18, color="#A8E0FF", stroke_width=6).move_to(selected)
        self.play(
            FadeIn(mark),
            FadeOut(ring, scale=3.1),
            selected.animate(rate_func=there_and_back).scale(0.90),
            run_time=0.38,
        )
        others = VGroup(*[t for t in tiles if t is not selected])
        enlarged = selected.copy().scale_to_fit_height(2.96 if phone else 3.45).move_to(center)
        self.play(
            FadeOut(others),
            FadeOut(window),
            FadeOut(mark),
            *([] if phone else [FadeOut(pointer)]),
            Transform(selected, enlarged),
            FadeIn(caption, shift=UP * 0.16),
            run_time=0.74,
        )
        self.wait(1.40)

    def die_close_up(self, title, caption, payload):
        center = np.array([3.14, 0.0, 0])
        # Copper traces terminate at the die, so the travelling highlights have a destination.
        chip = self.plate(4.05, 4.05, ["#6C7C91", "#111A28", "#516173"], 0.25, self.muted, 1.7)
        rim = self.plate(3.87, 3.87, "#101C2C", 0.18)
        die = self.plate(2.76, 2.76, ["#177BDD", "#004DAB", "#193758"], 0.14, "#81CAFA", 2.1)
        tracks, pulses = VGroup(), VGroup()
        for side in range(4):
            for j in range(-5, 6):
                y = j * 0.30
                path = VMobject(color="#607894", stroke_width=2).set_points_as_corners(
                    [[2.96, y * 1.37, 0], [2.70, y * 1.37, 0], [2.39, y, 0], [2.00, y, 0]]
                )
                path.rotate(side * PI / 2, about_point=ORIGIN)
                tracks.add(path, Dot(path.get_start(), radius=0.035, color="#7189A1"))
                if j in (-4, -1, 2, 4):
                    pulses.add(path.copy().set_stroke("#79DAFF", 5.2))
        die_grid = VGroup(
            *[self.plate(0.55, 0.54, "#81CAFA", 0.045).set_opacity(0.20) for _ in range(16)]
        ).arrange_in_grid(rows=4, cols=4, buff=0.072)
        hardware = VGroup(tracks, chip, rim, die, die_grid).shift(center)
        self.add(self.reserve("processor", hardware))
        pulses.shift(center)
        self.play(FadeIn(title, shift=UP * 0.20), run_time=0.42)
        self.play(LaggedStart(*[ShowPassingFlash(t, time_width=0.56) for t in pulses], lag_ratio=0.05), run_time=1.16)
        if payload == "image":
            image = self.photo().scale_to_fit_width(2.18).move_to(center)
            self.play(FadeOut(die_grid), FadeIn(image, scale=0.42), FadeIn(caption, shift=UP * 0.16), run_time=0.66)
        else:
            self.play(
                LaggedStart(*[square.animate.set_opacity(0.94) for square in die_grid], lag_ratio=0.12),
                FadeIn(caption, shift=UP * 0.16),
                run_time=1.0,
            )
        self.wait(1.20)

    def model_close_up(self, title, caption, kind):
        # Every square represents a pair or a weight. Added rows and columns have the same pitch.
        is_grid = kind == "attention"
        n = 8 if is_grid else 6
        cell = 0.49 if is_grid else 0.55
        square = VGroup()
        for row in range(n):
            for col in range(n):
                intensity = (0.92 if row == col else 0.28) if is_grid else (0.23 + ((3 * row + 5 * col) % 7) / 11)
                color = interpolate_color(ManimColor(self.soft), ManimColor(self.accent), intensity)
                square.add(self.plate(cell, cell, color, 0.07))
        square.arrange_in_grid(rows=n, cols=n, buff=0.064).move_to([3.00, -0.04, 0])
        self.reserve("matrix", square)
        self.add(title)
        if is_grid:
            initial = VGroup(*[v for i, v in enumerate(square) if i // n < n // 2 and i % n < n // 2])
            self.add(initial)
            for k in range(n // 2, n):
                row = VGroup(*[square[k * n + j] for j in range(k + 1)])
                col = VGroup(*[square[j * n + k] for j in range(k)])
                self.play(FadeIn(row, shift=DOWN * 0.16), FadeIn(col, shift=RIGHT * 0.16), run_time=0.45)
        else:
            self.add(square)
            values = VGroup(
                *[self.plate(0.25, cell * 0.84, self.ink).next_to(square[i * n], LEFT, buff=0.43) for i in range(n)]
            )
            result = VGroup(
                *[
                    self.plate(0.25, cell * 0.84, self.accent).next_to(square[(i + 1) * n - 1], RIGHT, buff=0.43)
                    for i in range(n)
                ]
            )
            self.reserve("input", values)
            self.reserve("result", result)
            self.play(FadeIn(values, shift=RIGHT * 0.20), run_time=0.35)
            cursor = SurroundingRectangle(square[0:n], color=self.ink, buff=0.034, stroke_width=3)
            self.add(cursor)
            for row in range(n):
                self.play(
                    cursor.animate.move_to(square[row * n : (row + 1) * n]),
                    FadeIn(result[row], shift=RIGHT * 0.24),
                    run_time=0.24,
                )
            self.play(FadeOut(cursor), run_time=0.16)
            if kind == "training":
                updates = [
                    square[i].animate.set_fill(self.ink if i % 2 else self.accent) for i in range(n * n - 1, 0, -3)
                ]
                self.play(LaggedStart(*updates, lag_ratio=0.12), run_time=0.85)
        self.play(FadeIn(caption, shift=UP * 0.14), run_time=0.4)
        self.wait(1.25)

    def focus(self, title, icon, detail, payload="data"):
        title = self.label(title, 63, 5.15, bold=True, height=2.3, lines=3)
        caption = self.label(detail, 32, 5.27, color=self.muted, height=1.72, lines=3)
        copy = VGroup(title, caption).arrange(DOWN, aligned_edge=LEFT, buff=0.36)
        copy.move_to([-6.16, 0, 0], aligned_edge=LEFT)
        self.reserve("headline", title)
        self.reserve("detail", caption)
        if icon in ("screen", "phone", "code"):
            return self.device_close_up(
                icon == "phone", title, caption, code=icon == "code", gallery=payload == "image"
            )
        if icon in ("training", "inference", "attention"):
            return self.model_close_up(title, caption, icon)
        if icon == "chip":
            return self.die_close_up(title, caption, payload)
        product = self.device(icon)
        product.scale(5.45 / max(product.width, product.height)).move_to([3.32, 0.05, 0])
        self.add(self.reserve("product", product, pad=0.23))
        self.play(FadeIn(title, shift=UP * 0.22), product.animate.scale(1.035), run_time=0.67)
        if icon == "flash":
            cells = [cell for package in product[3] for cell in package[1]]
            self.play(
                LaggedStart(*[cell.animate.set_fill("#A0FBF3") for cell in cells], lag_ratio=0.10),
                FadeIn(caption),
                run_time=1.75,
            )
        elif icon == "tool":
            self.play(Rotate(product, PI / 2), FadeIn(caption), run_time=1.2)
        elif icon == "disk":
            self.play(
                Rotate(product[2:5], -0.47, about_point=product[2].get_start(), rate_func=there_and_back),
                FadeIn(caption),
                run_time=1.36,
            )
        else:
            self.play(
                Indicate(product, color=self.accent, scale_factor=1.08),
                FadeIn(caption, shift=UP * 0.14),
                run_time=1.35,
            )
        self.wait(1.08 if self.promo else 1.5)
