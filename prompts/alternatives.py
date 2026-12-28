# Additional reading geometries. Injected only when requested by a structured shot.
from decimal import Decimal

from manim import *


class VisualOptions:
    def tiles(self, labels, values, unit=""):
        # Every tile has the same area. A fractional tile is clipped, never rounded to a whole unit.
        count, size, gap = 12, 0.45, 0.065
        pitch = min(1.91, 4.75 / len(values))
        suffix = unit if unit in ("%", "％") else (" " + unit if unit else "")
        rows = []
        for i, (label, value) in enumerate(zip(labels, values)):
            y = -0.39 + (len(labels) - 1 - 2 * i) * pitch / 2
            name = self.label(label, 31, 3.46, bold=True, height=pitch - 0.16, lines=2)
            name.move_to([-6.26, y, 0], aligned_edge=LEFT)
            color = self.accent if i + 1 == len(labels) else self.ink
            number = self.label(f"{value}{suffix}", 39, 2.16, color, True, height=min(0.75, pitch - 0.10))
            number.move_to([6.25, y, 0], aligned_edge=RIGHT)
            self.reserve(f"name {i + 1}", name)
            self.reserve(f"reading {i + 1}", number)
            grid, filled = VGroup(), []
            for j in range(count):
                cell = self.plate(size, size, self.soft, 0.018).move_to([-2.27 + j * (size + gap), y, 0])
                grid.add(cell)
                fraction = min(1, max(0, value / max(values) * count - j))
                if fraction:
                    block = self.plate(size * fraction, size, color, 0.018).move_to(cell, aligned_edge=LEFT)
                    filled.append(GrowFromEdge(block, LEFT))
            self.add(name, self.reserve(f"scale {i + 1}", grid))
            reveal = [LaggedStart(*filled, lag_ratio=0.27)] if filled else []
            rows.append(AnimationGroup(*reveal, FadeIn(number, shift=UP * 0.07), lag_ratio=0.5))
        self.play(LaggedStart(*rows, lag_ratio=0.85), run_time=0.8 + 0.91 * len(values))
        self.wait(1.65)

    def mosaic(self, labels, values, unit):
        self.parts(labels, values, unit, mosaic=True)

    def ribbon(self, labels, values, unit):
        self.parts(labels, values, unit, mosaic=False)

    def parts(self, labels, values, unit, mosaic):
        # Repeatedly cut a slice of the remaining rectangle. Only the length of its long axis changes.
        colors = [self.accent, self.ink, "#0D8A88", "#B25E1B", "#6A62B4"]
        x, y, w, h = (-6.23, 1.77, 5.28, 4.36) if mosaic else (-6.23, 1.76, 12.46, 1.97)
        canvas = self.plate(w, h, self.soft, 0).move_to([x, y, 0], aligned_edge=UL)
        self.add(self.reserve("whole", canvas))
        pitch = min(1.46, 4.82 / len(values)) if mosaic else 12.46 / len(values)
        for i, (label, value) in enumerate(zip(labels, values)):
            key = self.plate(0.37, 0.37, colors[i], 0.06)
            if mosaic:
                row = -0.41 + (len(labels) - 1 - 2 * i) * pitch / 2
                key.move_to([-0.30, row, 0])
                name = self.label(label, 31, 3.55, bold=True, height=pitch - 0.24, lines=2)
                name.move_to([0.16, row, 0], aligned_edge=LEFT)
                number = self.label(f"{value}{unit}", 39, 2.18, bold=True, height=0.68)
                number.move_to([6.2, row, 0], aligned_edge=RIGHT)
            else:
                col = (2 * i + 1 - len(values)) * pitch / 2
                key.move_to([col, -0.78, 0])
                name = self.label(label, 32, pitch - 0.19, bold=True, height=0.71, lines=2).move_to([col, -1.54, 0])
                number = self.label(f"{value}{unit}", 44, pitch - 0.19, bold=True, height=0.7).move_to(
                    [col, -2.53, 0]
                )
            for tag, element in (("color", key), ("part", name), ("share", number)):
                self.reserve(f"{tag} {i + 1}", element)
            show = [FadeIn(VGroup(key, name, number), shift=UP * 0.08)]
            if value:
                ratio = value / sum(values[i:])
                horizontal = w >= h or not mosaic
                dx, dy = (w * ratio, h) if horizontal else (w, h * ratio)
                slab = self.plate(dx, dy, colors[i], 0).move_to([x, y, 0], aligned_edge=UL)
                if horizontal:
                    x, w = x + dx, w - dx
                else:
                    y, h = y - dy, h - dy
                show.append(GrowFromEdge(slab, LEFT if horizontal else UP))
            self.play(*show, run_time=0.59)
            self.wait(0.16)
        self.wait(1.68)

    def strata(self, labels):
        self.build_layers(labels, nested=False)

    def cutaway(self, labels):
        self.build_layers(labels, nested=True)

    def build_layers(self, labels, nested):
        n = len(labels)
        pitch = min(1.61, 4.71 / n)
        hues = ["#0B345E", "#095DAF", "#188779", "#563F95", "#944912", "#25324F"]
        layers = []
        for i, label in enumerate(labels):
            y = -0.42 + (n - 1 - 2 * i) * pitch / 2
            width = 12.16 - (i * 1.05 if nested else 0)
            h = pitch * (n - i) - 0.08 if nested else pitch - 0.14
            left = -width / 2
            fill = hues[i] if nested else [hues[i], self.ink]
            surface = self.plate(width, h, fill, 0.115).move_to([0, y + pitch / 2 - 0.04, 0], aligned_edge=UP)
            idx = self.label(f"{i + 1:02d}", 25, 0.71, self.paper, True, height=pitch - 0.4)
            idx.move_to([left + 0.58, y, 0])
            name = self.label(label, 35, width - 2.39, self.paper, True, height=pitch - 0.31, lines=2)
            name.move_to([left + 1.29, y, 0], aligned_edge=LEFT)
            self.reserve(f"layer {i + 1}", name)
            self.reserve(f"index {i + 1}", idx)
            layer = VGroup(surface, idx, name)
            if not nested:
                # Expose the material along the right-hand edge of each stratum.
                teeth = VGroup(*[self.plate(0.16, pitch * 0.42, "#C3E5FB", 0.035) for _ in range(i + 2)]).arrange(
                    RIGHT, buff=0.09
                )
                teeth.scale_to_fit_width(0.77).stretch_to_fit_height(pitch * 0.43)
                teeth.move_to([5.45, y, 0])
                layer.add(teeth)
            layers.append(FadeIn(layer, shift=(UP if nested else RIGHT) * 0.16))
        self.play(LaggedStart(*layers, lag_ratio=0.76), run_time=0.64 + n * 0.67)
        self.wait(1.64)

    @staticmethod
    def square_areas(legs):
        a, b = [Decimal(str(n)) ** 2 for n in legs]
        return [format(n, "f").rstrip("0").rstrip(".") if n % 1 else str(int(n)) for n in (a, b, a + b)]

    def balance(self, legs):
        a, b = legs
        c = np.hypot(a, b)
        captions = self.square_areas(legs)
        for i, (length, text) in enumerate(zip((a, b, c), captions)):
            x = (i - 1) * 4.5
            side = length / c * 3.25
            color = [self.ink, "#127879", self.accent][i]
            square = Square(side_length=side, fill_opacity=1, fill_color=color, stroke_width=0)
            if length == int(length) and 1 < length <= 14:
                for k in range(1, int(length)):
                    d = side * (k / length - 0.5)
                    for angle in (0, PI / 2):
                        grid = Line([d, -side / 2, 0], [d, side / 2, 0], stroke_width=1.6, color=self.paper)
                        square.add(grid.rotate(angle, about_point=ORIGIN))
            square.move_to([x, -1.64, 0], aligned_edge=DOWN)
            name = self.label(text, 46, 3.40, color, True, height=0.72).move_to([x, -2.39, 0])
            self.reserve(f"area {i + 1}", square)
            self.reserve(f"area value {i + 1}", name)
            show = [GrowFromEdge(square, DOWN)]
            if i:
                sign = self.label("+" if i == 1 else "=", 54, 0.68, bold=True).move_to([x - 2.25, -0.36, 0])
                show.append(FadeIn(self.reserve(f"sign {i}", sign)))
            self.play(*show, run_time=0.69)
            self.play(FadeIn(name, shift=UP * 0.09), run_time=0.34)
        self.wait(1.60)

    def dissection(self, legs):
        # The four triangles are congruent on both boards. Only their positions differ.
        a, b = np.array(legs) * 3.84 / sum(legs)
        s = a + b
        v1, v2, total = self.square_areas(legs)
        left, right = np.array([-5.10, -1.83, 0]), np.array([1.26, -1.83, 0])
        corners = [(a, 0), (s, a), (b, s), (0, b)]
        moves = [UP * a, ORIGIN, LEFT * b, RIGHT * a + DOWN * b]

        def region(points, ink):
            return Polygon(
                *[left + np.array([x, y, 0]) for x, y in points],
                stroke_width=2,
                stroke_color=self.bg,
                fill_color=ink,
                fill_opacity=1,
            )

        tiles = VGroup()
        for i, p in enumerate([(0, 0), (s, 0), (s, s), (0, s)]):
            tiles.add(region([p, corners[i], corners[i - 1]], self.muted if i % 2 else self.ink))
        diamond = region(corners, self.accent)
        pair = VGroup(
            region([(0, 0), (a, 0), (a, a), (0, a)], self.accent), region([(a, a), (s, a), (s, s), (a, s)], "#127879")
        ).shift(right - left)
        target = VGroup(*[t.copy().shift(right - left + delta) for t, delta in zip(tiles, moves)])
        self.reserve("hypotenuse", tiles)
        self.reserve("sum", target)
        c2 = self.label(total, 43, 5.1, self.accent, True, height=0.71).move_to([-3.18, -2.45, 0])
        ab = self.label(f"{v1} + {v2}", 43, 5.1, self.ink, True, height=0.71).move_to([3.18, -2.45, 0])
        sign = self.label("=", 60, 1, bold=True).move_to([0, 0.09, 0])
        self.add(tiles)
        self.play(FadeIn(diamond), FadeIn(self.reserve("total", c2)), run_time=0.68)
        self.play(
            LaggedStart(*[TransformFromCopy(t, u) for t, u in zip(tiles, target)], lag_ratio=0.34), run_time=1.75
        )
        self.play(FadeIn(pair), FadeIn(self.reserve("parts", ab)), run_time=0.73)
        self.play(FadeIn(self.reserve("equal", sign)), run_time=0.38)
        self.wait(1.59)

    def inspect(self, title, icon, detail, payload="data"):
        # Start at the actual object. Enlarge its working surface without losing the source.
        self.add(self.reserve("title", self.title))
        product = self.device(icon)
        image = payload == "image" or icon == "photo"
        if image:
            detail_view = self.landscape(1)
            if icon in ("phone", "screen", "code"):
                product[1].become(detail_view.copy().scale_to_fit_width(product[1].width))
                source = product[1]
            elif icon == "photo":
                source = product = detail_view.copy()
            else:
                source = product
        elif icon == "code":
            panel = self.plate(6.4, 3.76, self.ink, 0.13)
            lights = VGroup(*[Dot(radius=0.067, color=c) for c in ("#7DC4FF", "#86EBD3", "#9BADC2")])
            lights.arrange(RIGHT, buff=0.12).move_to([-2.55, 1.52, 0])
            detail_view = VGroup(panel, lights)
            source = detail_view.copy().scale_to_fit_width(2.40)
            product = VGroup(product[0], source)
        elif icon in ("phone", "screen"):
            source = product[1]
            detail_view = source.copy()
        elif icon == "flash":
            source = product[3][1]
            detail_view = source.copy()
        elif icon in ("document", "gateway"):
            source = product[3:] if icon == "document" else product[2]
            backing = self.plate(
                source.width + 0.26, source.height + 0.29, self.paper if icon == "document" else self.ink, 0.08
            ).move_to(source)
            detail_view = VGroup(backing, source.copy())
        elif icon in ("chip", "training", "inference", "attention", "network", "agent"):
            source = product
            detail_view = VGroup(
                *[
                    self.plate(
                        0.47,
                        0.47,
                        interpolate_color(
                            ManimColor(self.soft),
                            ManimColor(self.accent),
                            0.96 if i % 9 == 0 else ((i * 3 + i // 8 * 5) % 7) / 11,
                        ),
                        0.05,
                    )
                    for i in range(48)
                ]
            ).arrange_in_grid(6, 8, buff=0.052)
        else:
            region = {
                "server": -1,
                "database": -1,
                "disk": 1,
                "warehouse": 2,
                "truck": 3,
                "shop": 4,
                "recipient": 2,
                "rain": 1,
            }.get(icon)
            source = product[region] if region is not None else product
            detail_view = source.copy()
        cap = 2.73 if source is product else 3.80
        product.scale(min(4.40 / product.width, cap / product.height)).move_to([-3.94, 0, 0])
        detail_view.scale(min(6.41 / detail_view.width, 3.80 / detail_view.height)).move_to([2.89, 0, 0])
        caption = self.label(detail, 35, 12.1, self.muted, True, height=0.90, lines=2).move_to([0, -2.56, 0])
        self.reserve("object", product, pad=0.15)
        self.reserve("enlargement", detail_view, pad=0.08)
        self.add(product)
        lens = SurroundingRectangle(source, corner_radius=0.09, buff=0.11, color=self.accent, stroke_width=3)
        self.play(Create(lens), run_time=0.53)
        self.play(TransformFromCopy(source, detail_view), run_time=1.12)
        self.play(FadeIn(self.reserve("caption", caption), shift=UP * 0.11), run_time=0.50)
        if icon == "code" and not image:
            rows = []
            for i, text in enumerate(("def run(task):", "job = prepare(task)", "return execute(job)", "run(task)")):
                line = self.label(text, 27, 4.85, "#8DD9FF" if i in (0, 3) else self.paper, height=0.40)
                pos = detail_view.get_center() + np.array([-2.72 + (0.38 if i in (1, 2) else 0), 0.85 - i * 0.64, 0])
                rows.append(FadeIn(line.move_to(pos, aligned_edge=LEFT), shift=RIGHT * 0.10))
            self.play(LaggedStart(*rows, lag_ratio=0.72), run_time=1.26)
        elif icon == "inference" and not image:
            # Read weights without changing them. The output accumulates outside the matrix.
            cursor = SurroundingRectangle(detail_view[:8], buff=0.038, stroke_width=3, color=self.ink)
            self.add(cursor)
            for i in range(6):
                row = detail_view[8 * i : 8 * i + 8]
                result = self.plate(0.31, 0.44, self.accent, 0.06).next_to(row, RIGHT, buff=0.35)
                self.reserve(f"result {i + 1}", result)
                self.play(cursor.animate.move_to(row), FadeIn(result, shift=RIGHT * 0.1), run_time=0.24)
            self.play(FadeOut(cursor), run_time=0.19)
        elif icon == "training" and not image:
            updates = [detail_view[i].animate.set_fill("#117C76" if i % 2 else self.ink) for i in range(47, 0, -5)]
            self.play(LaggedStart(*updates, lag_ratio=0.20), run_time=1.17)
        elif icon in ("chip", "attention", "network", "agent") and not image:
            self.play(
                LaggedStart(*[cell.animate.set_fill("#107B79") for cell in detail_view[16:24]], lag_ratio=0.22),
                run_time=0.86,
            )
        elif icon == "flash" and not image:
            self.play(
                LaggedStart(*[cell.animate.set_fill("#6FF4D1") for cell in detail_view[1]], lag_ratio=0.14),
                run_time=0.86,
            )
        self.wait(1.38)
