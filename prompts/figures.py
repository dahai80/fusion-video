# The file is included only in standalone shots that need these layouts.
from manim import *


class FigureShots:
    def trend(self, labels, values, unit=""):
        # Each label is an ordered category. A single baseline and scale preserve the measured change.
        n = len(labels)
        xs = np.linspace(-5.02, 5.02, n)
        baseline = -1.72
        maximum = max(values)
        if not maximum:
            return self.zero_readings(labels, unit)
        points = [np.array([x, baseline + value / maximum * 2.52, 0]) for x, value in zip(xs, values)]
        slot = min(2.84, xs[1] - xs[0] - 0.18)
        floor = self.plate(xs[-1] - xs[0], 0.15, self.muted, 0).move_to([0, baseline - 0.075, 0])
        zero = self.label("0", 24, 0.45, self.muted).next_to(floor, LEFT, buff=0.30)
        self.reserve("plot", Rectangle(width=10.48, height=2.96).move_to([0, -0.46, 0]))
        self.reserve("origin", zero)
        self.add(floor, zero)
        markers, numbers = [], []
        for i, (p, label, value) in enumerate(zip(points, labels, values)):
            name = self.label(label, 29, slot, self.muted, True, height=0.78, lines=2)
            name.move_to([p[0], -2.42, 0])
            self.reserve(f"period {i + 1}", name)
            self.add(name)
            color = self.accent if i == n - 1 else self.ink
            suffix = unit if unit in ("%", "％") else (" " + unit if unit else "")
            number = self.label(f"{value}{suffix}", 39, slot, color, True, height=0.60)
            number.move_to([p[0], 1.57, 0])
            self.reserve(f"measurement {i + 1}", number)
            numbers.append(number)
            point = Dot(p, radius=0.137, color=color, stroke_width=4, stroke_color=self.paper).set_z_index(2)
            guide = DashedLine(p + UP * 0.13, [p[0], 1.14, 0], dash_length=0.055, color=self.muted, stroke_width=1.6)
            markers.append(VGroup(guide, point))
        self.play(FadeIn(markers[0]), FadeIn(numbers[0]), run_time=0.46)
        for i in range(1, n):
            a, b = points[i - 1], points[i]
            segment = Line(a, b, color=self.accent, stroke_width=7).set_z_index(1)
            parts = [Create(segment)]
            if max(a[1], b[1]) > baseline:
                face = Polygon(
                    [a[0], baseline, 0],
                    a,
                    b,
                    [b[0], baseline, 0],
                    fill_color="#8EC5F4",
                    fill_opacity=1,
                    stroke_width=0,
                )
                parts.append(GrowFromEdge(face, LEFT))
            self.play(*parts, run_time=0.53)
            self.play(FadeIn(markers[i]), FadeIn(numbers[i], shift=UP * 0.08), run_time=0.34)
        self.wait(1.25 if self.promo else 1.70)

    def share(self, labels, values, unit):
        center = np.array([-3.48, -0.40, 0])
        outer, inner = 2.36, 1.36
        ring = Annulus(inner_radius=inner, outer_radius=outer, color=self.soft, stroke_width=0).move_to(center)
        self.reserve("share chart", ring)
        self.add(ring)
        colors = [self.accent, self.ink, "#0D8A88", "#C97723", "#6A62B4"]
        pitch = min(1.45, 4.82 / len(labels))
        angle = PI / 2
        for i, (label, value) in enumerate(zip(labels, values)):
            y = -0.4 + (len(labels) - 1 - 2 * i) * pitch / 2
            key = self.plate(0.40, 0.40, colors[i], 0.08).move_to([-0.14, y, 0])
            name = self.label(label, 32, 3.36, bold=True, height=pitch - 0.26, lines=2)
            name.move_to([0.37, y, 0], aligned_edge=LEFT)
            percent = self.label(f"{value}{unit}", 40, 2.13, self.ink, True, height=0.64)
            percent.move_to([6.18, y, 0], aligned_edge=RIGHT)
            self.reserve(f"category {i + 1}", VGroup(key, name))
            self.reserve(f"share {i + 1}", percent)
            row = VGroup(key, name, percent)
            animations = [FadeIn(row, shift=LEFT * 0.14)]
            if value:
                sweep = -TAU * value / 100
                sector = AnnularSector(
                    inner_radius=inner,
                    outer_radius=outer,
                    angle=sweep,
                    start_angle=angle,
                    arc_center=center,
                    stroke_width=0,
                    fill_color=colors[i],
                    fill_opacity=1,
                )
                animations.append(FadeIn(sector))
                angle += sweep
            self.play(*animations, run_time=0.60)
            self.wait(0.20)
        total = self.label(f"100{unit}", 57, 2.26, self.ink, True, height=0.91).move_to(center)
        self.play(FadeIn(total, shift=UP * 0.13), run_time=0.42)
        self.wait(1.30 if self.promo else 1.80)

    def cycle(self, labels, kinds):
        # Keep completed stages in view as the signal returns to the first stage.
        n = len(labels)
        positions = [(-2.50, 1.06), (2.50, 1.06)] + ([(2.50, -1.83), (-2.50, -1.83)] if n == 4 else [(0.0, -1.46)])
        stages = []
        for i, ((x, y), label, kind) in enumerate(zip(positions, labels, kinds)):
            subject = self.device(kind)
            subject.scale(1.72 / max(subject.width, subject.height)).move_to([x, y, 0])
            if x == 0:
                name = self.label(label, 29, 5.8, bold=True, height=0.38)
                name.move_to([0, -2.89, 0])
            else:
                side = np.sign(x) * RIGHT
                name = self.label(label, 32, 2.70, bold=True, height=1.35, lines=3)
                name.move_to([np.sign(x) * 3.66, y, 0], aligned_edge=-side)
            self.reserve(f"stage {i + 1}", subject, pad=0.08)
            self.reserve(f"stage name {i + 1}", name)
            stages.append(VGroup(subject, name))
        self.add(*stages)
        paths = []
        for i, stage in enumerate(stages):
            source, target = stage[0], stages[(i + 1) % n][0]
            a, b = source.get_center(), target.get_center()
            direction = normalize(b - a)

            # Trim diagonal and axial paths to the true icon bounds, including space for the tip.
            def clearance(icon):
                half = np.array([icon.width, icon.height]) / 2
                return min(half / np.maximum(np.abs(direction[:2]), 1e-8)) + 0.25

            left = a + direction * clearance(source)
            right = b - direction * clearance(target)
            bow = 0.35 * np.array([-direction[1], direction[0], 0])
            path = CubicBezier(left, left + (right - left) * 0.31 + bow, right - (right - left) * 0.31 + bow, right)
            path.set_stroke(self.accent, width=7)
            self.add(path.copy().set_stroke(self.soft, width=7))
            paths.append(path)
        stages[0][1].set_color(self.accent)
        self.wait(0.33)
        for i, path in enumerate(paths):
            next_stage = stages[(i + 1) % n]
            marker = Dot(path.get_start(), radius=0.124, color=self.accent, stroke_color=self.paper, stroke_width=3)
            self.play(Create(path), MoveAlongPath(marker, path), run_time=0.67)
            self.remove(marker)
            end = path.get_end()
            tangent = normalize(end - path.point_from_proportion(0.94))
            normal = np.array([-tangent[1], tangent[0], 0])
            self.add(
                Polygon(
                    end + tangent * 0.06,
                    end - tangent * 0.20 + normal * 0.14,
                    end - tangent * 0.20 - normal * 0.14,
                    fill_color=self.accent,
                    fill_opacity=1,
                    stroke_width=0,
                )
            )
            self.play(
                stages[i][1].animate.set_color(self.ink),
                next_stage[1].animate.set_color(self.accent),
                run_time=0.24,
            )
            self.wait(0.17)
        self.wait(1.00)
