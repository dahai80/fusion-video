# All values use one zero and one maximum. The movement never changes a fact.
from manim import *


class MotionShots:
    @staticmethod
    def reading(value, unit):
        return f"{value}{'' if not unit or unit in ('%', '％') else ' '}{unit}"

    def clocks(self, labels, values, unit):
        # The simulated time base is shared by every hand. Zero stops immediately,
        # ties stop together, and no numeric samples are invented during a sweep.
        n, maximum = len(values), max(values)
        pitch = 12.34 / n
        radius = min(1.62, 0.418 * pitch)
        span = TAU * 5 / 6
        faces, pointers, results = [], [], []
        for i, (label, value) in enumerate(zip(labels, values)):
            x = (i - (n - 1) / 2) * pitch
            center = np.array([x, 0.08, 0])
            ring = VGroup(
                self.plate(0.23, 0.21, self.ink).shift(UP * 1.03),
                self.plate(0.39, 0.13, self.ink, 0.04).shift(UP * 1.16),
                Dot(radius=1.0, color=self.ink),
                Dot(radius=0.94, color="#C0D9F2" if self._rail_objects else self.paper),
                Arc(radius=0.77, start_angle=PI / 2, angle=-span, color=self.paper if self._rail_objects else self.soft, stroke_width=8),
            )
            for j in range(31):
                ray = rotate_vector(UP, -span * j / 30)
                ring.add(
                    Line(
                        ray * (0.81 if j % 5 else 0.76),
                        ray * 0.90,
                        color=self.muted,
                        stroke_width=1.6 if j % 5 else 3.5,
                    )
                )
            ring.scale(radius, about_point=ORIGIN).shift(center)
            self.reserve(f"stopwatch {i}", ring)
            faces.append(ring)
            hand = VGroup(
                Line(
                    center - UP * radius * 0.13,
                    center + UP * radius * 0.68,
                    color=self.accent,
                    stroke_width=5.6,
                ),
                Dot(center, radius=radius * 0.082, color=self.ink),
                Dot(center, radius=radius * 0.031, color=self.paper),
            )
            path = Arc(
                radius=radius * 0.71,
                start_angle=PI / 2,
                angle=-span,
                arc_center=center,
                stroke_width=11,
                color=self.accent,
            )
            progress = path.copy().pointwise_become_partial(path, 0, 0)
            pointers.append((hand, hand.copy(), center, progress, path))
            name = self.label(label, 31, pitch - 0.18, bold=True, height=0.62, lines=2).move_to([x, -2.65, 0])
            number = self.label(self.reading(value, unit), 41, pitch - 0.24, self.accent, True, height=0.55)
            number.move_to([x, -1.94, 0])
            self.add(self.reserve(f"label {i}", name))
            results.append(self.reserve(f"time {i}", number).set_opacity(0))
        hands = VGroup(*(m for h, _, _, p, _ in pointers for m in (h, p)), *results)
        self.add(*faces, hands)

        def tick(group, alpha):
            for i, (hand, initial, center, progress, path) in enumerate(pointers):
                stop = values[i] / maximum
                t = min(alpha, stop)
                hand.become(initial).rotate(-span * t, about_point=center)
                progress.pointwise_become_partial(path, 0, t)
                results[i].set_opacity(float(alpha >= stop))

        self.wait(0.28)
        self.play(UpdateFromAlphaFunc(hands, tick), run_time=3.30, rate_func=linear)
        self.wait(1.48)

    def difference(self, labels, values, unit=""):
        from decimal import Decimal

        # Physically take the shared prefix out and put it back. The colored
        # remainders never rescale, and differences of rates are percentage points.
        n, low, high = len(labels), min(values), max(values)
        pitch, x0, width = min(1.53, 4.08 / n), -3.02, 6.33
        common = width * low / high
        prefixes, tails, totals, deltas = VGroup(), VGroup(), VGroup(), VGroup()
        zh = any("\u3400" <= c <= "\u9fff" for c in self.title.text + "".join(labels))
        diff_unit = ("个百分点" if zh else "pp") if unit in ("%", "％") else unit
        for i, (label, value) in enumerate(zip(labels, values)):
            y = -0.78 + ((n - 1) / 2 - i) * pitch
            name = self.label(label, 32, 2.94, bold=True, height=pitch - 0.22, lines=2)
            self.add(self.reserve(f"row {i}", name.move_to([-6.23, y, 0], aligned_edge=LEFT)))
            rail = self.plate(width, 0.52, "#CAE2F3", 0).move_to([x0, y, 0], aligned_edge=LEFT)
            self.add(self.reserve(f"scale {i}", rail))
            prefixes.add(self.plate(common, 0.52, self.ink, 0).move_to(rail, aligned_edge=LEFT))
            gap = Decimal(str(value)) - Decimal(str(low))
            if gap:
                tails.add(
                    self.plate(width * float(gap) / high, 0.52, self.accent, 0).move_to(
                        [x0 + common, y, 0], aligned_edge=LEFT
                    )
                )
            for group, text, color in (
                (totals, self.reading(value, unit), self.ink),
                (deltas, self.reading(f"{gap:+f}" if gap else "0", diff_unit), self.accent),
            ):
                group.add(
                    self.label(text, 39, 2.49, color, True, height=0.59).move_to(
                        [6.26, y, 0], aligned_edge=RIGHT
                    )
                )
            self.reserve(f"readout {i}", VGroup(totals[-1], deltas[-1]))
        marker = Line([x0 + common, 1.08, 0], [x0 + common, -2.77, 0], color="#117C76", stroke_width=4)
        baseline = self.reading(low, unit)
        caption = self.label(
            ("共同部分  " if zh else "Shared amount  ") + baseline, 34, 9.30, "#117C76", True, height=0.55
        ).move_to([0, 1.66, 0])
        self.add(prefixes, tails, totals)
        self.play(Create(marker), FadeIn(caption), run_time=0.70)
        self.play(prefixes.animate.set_color("#117C76"), run_time=0.41)
        self.wait(0.35)
        self.play(FadeOut(prefixes, scale=0.84), FadeOut(marker), FadeOut(totals), run_time=0.50)
        self.play(tails.animate.shift(LEFT * common), FadeIn(deltas), run_time=0.84)
        self.wait(1.26)
        self.play(tails.animate.shift(RIGHT * common), FadeOut(deltas), FadeOut(caption), run_time=0.57)
        self.play(FadeIn(prefixes), FadeIn(totals), run_time=0.41)
        self.wait(1.26)

    def gauge(self, labels, values, unit=""):
        # Read one instrument repeatedly. Record readings in source order and
        # leave the prior observations visible, including a repeated value.
        center = np.array([-3.62, -0.47, 0])
        start, span, maximum = 5 * PI / 4, 3 * PI / 2, max(values)
        scale = Arc(
            radius=1.55, start_angle=start, angle=-span, arc_center=center, color=self.soft, stroke_width=19
        )
        sweep = scale.copy().set_color("#117C76").pointwise_become_partial(scale, 0, 0)
        display = center + DOWN * 1.51
        case = VGroup(
            Dot(center, radius=2.40, color=self.ink),
            Dot(center, radius=2.08, color=self.paper),
            self.plate(1.88, 0.66, self.ink, 0.10).move_to(display),
            scale,
        )
        for j in range(41):
            v = rotate_vector(RIGHT, start - span * j / 40)
            case.add(
                Line(
                    center + v * (1.62 if j % 5 == 0 else 1.79),
                    center + v * 1.96,
                    color=self.muted,
                    stroke_width=4 if j % 5 == 0 else 2,
                )
            )
        self.add(self.reserve("dial", case))
        hand = Polygon(
            LEFT * 0.28 + DOWN * 0.105,
            RIGHT * 1.56,
            LEFT * 0.28 + UP * 0.105,
            fill_color=self.accent,
            fill_opacity=1,
            stroke_width=0,
        )
        hand.rotate(start, about_point=ORIGIN).shift(center)
        self.add(
            sweep,
            hand,
            Dot(center, radius=0.205, color=self.ink),
            Dot(center, radius=0.089, color=self.paper),
        )
        pitch = min(1.36, 4.82 / len(labels))
        previous, reading = 0, None
        for i, (label, value) in enumerate(zip(labels, values)):
            y = -0.45 + (len(labels) - 1 - 2 * i) * pitch / 2
            name = self.label(label, 32, 3.65, bold=True, height=pitch - 0.15, lines=2)
            number = self.label(self.reading(value, unit), 38, 2.69, self.accent, True, height=0.53)
            self.add(self.reserve(f"name {i}", name.move_to([-0.48, y, 0], aligned_edge=LEFT)))
            self.reserve(f"record {i}", number.move_to([6.18, y, 0], aligned_edge=RIGHT))
            if reading is not None:
                self.remove(reading)

            def progress(arc, alpha):
                fraction = (previous + alpha * (value - previous)) / maximum
                arc.pointwise_become_partial(scale, 0, fraction)

            self.play(
                Rotate(hand, -span * (value - previous) / maximum, about_point=center),
                UpdateFromAlphaFunc(sweep, progress),
                run_time=0.45 + 0.45 * abs(value - previous) / maximum,
            )
            reading = (
                number.copy()
                .set_color(self.paper)
                .scale_to_fit_height(min(0.42, number.height))
                .move_to(display)
            )
            if reading.width > 1.70:
                reading.scale_to_fit_width(1.70)
            self.add(reading)
            self.play(FadeIn(number, shift=RIGHT * 0.18), run_time=0.39)
            previous = value
        self.wait(1.14)

    def divide(self, labels, values, unit):
        # Partition a single 100% strip before moving the exact pieces apart.
        n = len(labels)
        pitch = min(1.26, 4.07 / n)
        width, left, top = 6.96, -3.13, 1.46
        colors = [self.accent, self.ink, "#117C76", "#C97723", "#6A62B4"]
        bar = self.plate(width, 0.57, self.soft, 0).move_to([left, top, 0], aligned_edge=LEFT)
        self.add(self.reserve("whole", bar))
        total = self.label("100" + unit, 38, 2.17, bold=True, height=0.55)
        self.add(self.reserve("total", total.move_to([6.27, top, 0], aligned_edge=RIGHT)))
        pieces, used = [], 0
        for i, value in enumerate(values):
            if value:
                part = self.plate(width * value / 100, 0.57, colors[i], 0)
                part.move_to([left + width * used / 100, top, 0], aligned_edge=LEFT)
                pieces.append((i, part))
            used += value
        self.play(LaggedStart(*[GrowFromEdge(p, LEFT) for _, p in pieces], lag_ratio=0.48), run_time=1.05)
        self.wait(0.34)
        self.add(*(part.copy().set_opacity(0.31) for _, part in pieces))
        rows = []
        targets = []
        for i, (label, value) in enumerate(zip(labels, values)):
            y = -0.94 + ((n - 1) / 2 - i) * pitch
            name = self.label(label, 30, 2.84, bold=True, height=pitch - 0.12, lines=2)
            number = self.label(f"{value}{unit}", 37, 2.18, colors[i], True, height=0.55)
            self.reserve(f"category {i}", name.move_to([-6.23, y, 0], aligned_edge=LEFT))
            self.reserve(f"part {i}", number.move_to([6.27, y, 0], aligned_edge=RIGHT))
            rows.append(FadeIn(VGroup(name, number)))
            targets.append([left, y, 0])
        # Move the lowest row first so no part crosses an already placed part.
        for i, part in reversed(pieces):
            self.play(part.animate.move_to(targets[i], aligned_edge=LEFT), run_time=0.49)
        self.play(LaggedStart(*rows, lag_ratio=0.18), run_time=0.76)
        self.wait(1.43)
