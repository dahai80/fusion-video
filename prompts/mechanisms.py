from manim import *


class MotionShots:
    def peel(self, labels):
        # Start closed. Separate the skins in order, hinge each toward the
        # viewer, then leave an exploded side view with the original ordering.
        count = len(labels)
        step = min(1.60, 3.42 / (count - 1))
        x, y = -3.19, -0.48
        self.reserve("assembly", Rectangle(width=6.38, height=5.04).move_to([x, y, 0]))
        colors = (self.accent, "#117C76", "#405B79", self.ink)
        units, rows = [], []
        for i, name in enumerate(labels):
            c = colors[i]
            side = self.plate(5.45, 0.34, c, 0.08, self.ink, 1.6)
            face = Polygon(
                [-2.71, 0.14, 0],
                [-1.83, 0.73, 0],
                [3.57, 0.73, 0],
                [2.71, 0.14, 0],
                stroke_width=1.8,
                stroke_color=c,
                fill_color=self.paper,
                fill_opacity=1,
            )
            traces = VGroup()
            for j in range(6):
                a = np.array([-2.24 + j * 0.82, 0.25, 0])
                traces.add(
                    Polygon(
                        a,
                        a + RIGHT * 0.50,
                        a + RIGHT * 1.07 + UP * 0.38,
                        a + RIGHT * 0.57 + UP * 0.38,
                        fill_color=self.soft if (j + i) % 3 else c,
                        fill_opacity=1,
                        stroke_width=0,
                    )
                )
            edge = VGroup(
                *[Dot([-2.40 + 0.24 * j, 0, 0], radius=0.042, color=self.paper) for j in range(i + 1)]
            )
            plate = VGroup(side, face, traces, edge).scale(0.93)
            plate.move_to([x, y + ((count - 1) / 2 - i) * 0.34, 0]).set_z_index(count - i)
            units.append(plate)
            level = y + ((count - 1) / 2 - i) * step
            title = self.label(name, 36, 4.92, bold=True, height=step - 0.22, lines=2)
            title.move_to([1.27, level, 0], aligned_edge=LEFT)
            key = self.plate(0.38, 0.38, c).move_to([0.75, level, 0])
            rows.append(self.reserve(f"layer {i}", VGroup(key, title)))
        self.add(*units)
        self.wait(0.30)
        self.play(*[obj.animate.set_y(rows[i][0].get_y()) for i, obj in enumerate(units)], run_time=0.97)
        for i, (obj, row) in enumerate(zip(units, rows)):
            hinge = obj[0].get_top()
            self.play(
                Rotate(obj[1:3], angle=0.73, axis=RIGHT, about_point=hinge, rate_func=there_and_back),
                FadeIn(row, shift=RIGHT * 0.23),
                run_time=0.67,
            )
        self.wait(1.22)

    def stage_product(self, detail):
        self.add(self.reserve("headline", self.title))
        caption = self.label(detail, 34, 12.30, self.muted, height=0.81, lines=2)
        self.add(self.reserve("action", caption.move_to([0, -2.59, 0])))
        self.reserve("product", Rectangle(width=12.44, height=4.06).move_to([0, -0.04, 0]))

    def contact(self, title, icon, detail, payload):
        # Match cut through the selected thumbnail. Independently drawn planes
        # continue the shot inside the picture, without deforming the photograph.
        self.stage_product(detail)
        phone = icon == "phone"
        center = DOWN * 0.03
        body = VGroup(
            self.plate(7.60, 3.81, ["#889CB4", "#D3EBFD", "#6D859A"], 0.42 if phone else 0.17),
            self.plate(7.46, 3.68, self.ink, 0.37 if phone else 0.11),
            self.plate(7.09, 3.38, "#21354D", 0.22 if phone else 0.05),
        ).move_to(center)
        if phone:
            body.add(
                self.plate(0.13, 0.68, "#070F1A").move_to(center + LEFT * 3.41),
                self.plate(1.52, 0.045, self.paper).move_to(center + DOWN * 1.55),
            )
        else:
            body.add(Dot(center + UP * 1.76, radius=0.041, color=self.soft))
        prints = VGroup()
        for i in range(3):
            photo = self.landscape(i).scale_to_fit_width(1.92)
            mat = self.plate(2.06, 1.44, self.paper, 0.025)
            prints.add(VGroup(mat, photo.shift(UP * 0.073)).move_to(center + RIGHT * 2.22 * (i - 1)))
        self.add(body, prints)
        pointer = self.packet("touch").scale_to_fit_width(0.53).move_to(center + DR * 1.26)
        self.play(FadeIn(pointer, shift=UL * 0.29), run_time=0.38)
        self.play(pointer.animate.move_to(center + DR * 0.19), run_time=0.45)
        ripple = Circle(radius=0.145, color=self.paper, stroke_width=5).move_to(center)
        self.play(
            FadeOut(ripple, scale=4.44),
            FadeOut(pointer),
            prints[1].animate(rate_func=there_and_back).scale(0.88),
            run_time=0.40,
        )
        hero = prints[1][1].copy().set_z_index(4)
        self.remove(prints)
        self.add(prints[0], prints[2], hero)
        self.play(
            FadeOut(prints[0], shift=LEFT * 1.4),
            FadeOut(prints[2], shift=RIGHT * 1.4),
            hero.animate.scale_to_fit_width(5.61).move_to(center),
            run_time=0.56,
        )
        self.play(FadeOut(body, scale=1.22), hero.animate.scale_to_fit_width(6.80), run_time=0.39)
        # Keep the mountains still behind the moving foreground and reflection.
        birds = VGroup()
        for x, y, size in ((-2.84, 0.80, 0.71), (-2.31, 1.04, 1.0), (-2.86, 1.22, 0.57)):
            wing = VMobject(stroke_width=2.8, color=self.ink)
            wing.start_new_path(LEFT * 0.25 + UP * 0.07)
            wing.add_quadratic_bezier_curve_to(LEFT * 0.06 + UP * 0.10, ORIGIN)
            wing.add_quadratic_bezier_curve_to(RIGHT * 0.06 + UP * 0.10, RIGHT * 0.25 + UP * 0.07)
            birds.add(wing.scale(size).move_to([x, y, 0]))
        birds.set_z_index(6)
        self.play(FadeIn(birds), run_time=0.23)
        self.play(
            birds.animate.shift(RIGHT * 2.13 + UP * 0.18),
            hero[1].animate.shift(UP * 0.21),
            hero[6].animate(rate_func=there_and_back).shift(RIGHT * 0.13),
            run_time=1.28,
        )
        self.wait(0.81)

    def memory(self, title, icon, detail, payload="data"):
        import re

        self.stage_product(detail)
        device = self.device(icon)
        device.scale(min(5.37 / device.width, 3.69 / device.height)).move_to([-3.46, 0, 0])
        self.add(device)
        writing = re.search(r"写入|存入|保存|写进|\b(?:writ\w*|sav\w*|stores?|stored|storing)\b", detail, re.I)
        reading = re.search(r"读取|读出|取出|命中|\b(?:read\w*|retriev\w*|hit)\b", detail, re.I)
        operations = sorted((match.start(), match is reading) for match in (reading, writing) if match)
        source = device[3][1] if icon == "flash" else device[3]
        lens = SurroundingRectangle(source, buff=0.09, color="#117C76", corner_radius=0.06, stroke_width=4)
        self.play(Create(lens), run_time=0.45)
        board = self.plate(5.89, 3.67, ["#25384F", "#071A2A"], 0.18, self.ink, 3)
        cells = VGroup()
        for j in range(48):
            cell = self.plate(0.56, 0.45, "#415974", 0.06)
            cells.add(cell)
        cells.arrange_in_grid(6, 8, buff=0.11)
        panel = VGroup(board, cells).move_to([2.94, 0.02, 0])
        row = cells[16:24]
        colors = ["#72E5C8", "#97C9FF", "#97C9FF", "#72E5C8"] * 2
        if operations and operations[0][1]:
            for cell, color in zip(row, colors):
                cell.set_fill(color)
        self.play(TransformFromCopy(source, panel), run_time=0.86)
        scan = SurroundingRectangle(
            cells[:8], buff=0.045, color=self.paper, stroke_width=2.6, corner_radius=0.055
        )
        self.play(FadeIn(scan), run_time=0.19)
        for i in (1, 2):
            self.play(scan.animate.move_to(cells[8 * i : 8 * i + 8]), run_time=0.32)
        if operations:
            for _, outward in operations:
                tokens = VGroup(*[self.plate(0.26, 0.26, colors[j], 0.045, self.ink, 1.3) for j in range(8)])
                tokens.arrange_in_grid(2, 4, buff=0.045).move_to(source)
                moves = []
                for cell, token, color in zip(row, tokens, colors):
                    if outward:
                        moves.append(TransformFromCopy(cell, token))
                    else:
                        moves.append(TransformFromCopy(token, cell.copy().set_fill(color)))
                if not outward:
                    self.add(tokens)
                self.play(LaggedStart(*moves, lag_ratio=0.085), run_time=1.25)
                if not outward:
                    for cell, color in zip(row, colors):
                        cell.set_fill(color)
                    self.remove(*[move.mobject for move in moves])
                self.play(FadeOut(tokens), run_time=0.31)
        else:
            self.play(scan.animate.move_to(cells[-8:]), run_time=0.94)
        self.wait(1.08)

    def pave(self, legs):
        from math import isqrt

        a, b = map(int, legs)
        c = isqrt(a * a + b * b)
        size = min(4.04 / c, 5.34 / (a + b))
        grids = []
        numbers = []
        for i, (length, x, color) in enumerate(
            (
                (a, -6.06 + a * size / 2, self.accent),
                (b, -0.23 - b * size / 2, "#117C76"),
                (c, 3.68, self.soft),
            )
        ):
            squares = (
                VGroup(
                    *[
                        Square(
                            side_length=size,
                            stroke_width=1.35,
                            stroke_color=self.bg,
                            fill_color=color,
                            fill_opacity=1,
                        )
                        for _ in range(length * length)
                    ]
                )
                .arrange_in_grid(length, length, buff=0)
                .move_to([x, 0, 0])
            )
            text = self.label(f"{length}²", 38, max(1.31, length * size), self.ink, True, height=0.62)
            text.move_to([x, -2.58, 0])
            grids.append(self.reserve(f"area {i}", squares))
            numbers.append(self.reserve(f"side {i}", text))
        left, middle, target = grids
        outlines = VGroup(left.copy(), middle.copy()).set_fill(self.soft, opacity=0.56)
        self.add(outlines, *grids, *numbers)
        self.wait(0.41)
        index = 0
        for group in (middle, left):
            # Transfer existing cells. No copies, rounding or hidden remainder.
            moves = []
            for cell in reversed(group):
                moves.append(cell.animate.move_to(target[-1 - index]))
                index += 1
            self.play(LaggedStart(*moves, lag_ratio=0.83 / max(1, len(group) ** 0.5)), run_time=1.57)
        signs = []
        for glyph, first, second in zip(("+", "="), numbers, numbers[1:]):
            sign = self.label(glyph, 42, 0.62, self.ink, True, height=0.56)
            signs.append(FadeIn(sign.move_to((first.get_center() + second.get_center()) / 2)))
        self.play(*signs, run_time=0.40)
        self.wait(1.13)

    def propagate(self, title, icon, detail, payload="data"):
        # Two passes have different meanings. A forward pass produces an output.
        # Only training sends a correction back and changes the stored weights.
        self.stage_product(detail)
        nodes, links = [], []
        for i, n in enumerate((3, 4, 3, 2)):
            layer = VGroup()
            for y in np.linspace(0.49 * (n - 1), -0.49 * (n - 1), n):
                node = VGroup(
                    Dot(radius=0.391, color=self.ink),
                    Dot(radius=0.327, color=self.paper),
                    Dot(radius=0.189, color=self.accent if not i else self.soft),
                )
                layer.add(node.move_to([-5.04 + 3.36 * i, y, 0]).set_z_index(3))
            nodes.append(layer)
            if i:
                fibers = VGroup()
                for j, a in enumerate(nodes[-2]):
                    for k, b in enumerate(layer):
                        fibers.add(
                            Line(
                                a.get_center(),
                                b.get_center(),
                                stroke_width=2.2 + ((j + 2 * k) % 3) * 1.8,
                                stroke_color="#8CABCA",
                            )
                        )
                links.append(fibers)
        self.add(*links, *nodes)

        def wave(i, backward):
            signals, animations = [], []
            for line in links[i]:
                start, end = line.get_start(), line.get_end()
                dot = Dot(
                    end if backward else start, radius=0.096, color="#117C76" if backward else self.accent
                ).set_z_index(2)
                signals.append(dot)
                animations.append(dot.animate.move_to(start if backward else end))
            self.play(*animations, run_time=0.60 if not backward else 0.46)
            self.remove(*signals)
            if backward:
                updates = [
                    line.animate.set_stroke("#117C76", width=6.4 if j % 2 else 2.8)
                    for j, line in enumerate(links[i])
                    if (i + j) % 3 == 0
                ]
            else:
                updates = [node[-1].animate.set_fill(self.accent) for node in nodes[i + 1]]
            self.play(*updates, run_time=0.24)

        for i in range(len(links)):
            wave(i, False)
        if icon == "training":
            self.wait(0.26)
            for i in reversed(range(len(links))):
                wave(i, True)
        else:
            self.play(*[node[1].animate.set_fill("#8AE7CD") for node in nodes[-1]], run_time=0.49)
        self.wait(1.08)

    def attend(self, title, icon, detail, payload="data"):
        # Conceptual attention. Highlight each query in turn. Different weights
        # contribute to one result, without fabricating numerical measurements.
        self.stage_product(detail)
        colors = [self.ink, "#117C76", self.accent, "#526493", "#B96E1F"]
        sources, results = [], []
        for i, color in enumerate(colors):
            x = (i - 2) * 2.35
            tile = self.plate(1.65, 0.88, self.paper, 0.13, color, 3.2)
            marks = VGroup(
                *[self.plate(0.13, 0.26 + 0.13 * ((i + j * 2) % 3), color, 0.035) for j in range(5)]
            ).arrange(RIGHT, buff=0.10)
            sources.append(VGroup(tile, marks).move_to([x, 1.26, 0]))
            results.append(self.plate(1.70, 0.70, self.soft, 0.12).move_to([x, -1.43, 0]))
        self.add(*sources, *results)
        for i, target in enumerate(results):
            frame = SurroundingRectangle(
                sources[i], color=self.ink, buff=0.115, corner_radius=0.16, stroke_width=3
            )
            weights = [1 + (j * 3 + 2 * i) % 4 + 3 * (j == i) for j in range(len(sources))]
            pieces = (
                VGroup(*[self.plate(1.49 * w / sum(weights), 0.52, c, 0.03) for w, c in zip(weights, colors)])
                .arrange(RIGHT, buff=0.018)
                .move_to(target)
            )
            self.add(frame)
            tokens = [
                part.copy().move_to(obj.get_bottom() + DOWN * 0.47) for obj, part in zip(sources, pieces)
            ]
            self.play(*[t.animate.move_to(part) for t, part in zip(tokens, pieces)], run_time=0.72)
            self.wait(0.16)
            self.remove(frame)
        self.wait(1.12)

    def anchor(self, title, icon, detail, payload="data"):
        # An object at rest: pan and close the foreground window, retaining
        # the same file at the same location on its original device.
        self.stage_product(detail)
        phone = icon == "phone"
        frame = VGroup(
            self.plate(7.26, 3.89, [self.muted, "#9DB1C6", self.ink], 0.43 if phone else 0.15),
            self.plate(7.13, 3.75, self.ink, 0.38 if phone else 0.12),
            self.plate(6.69, 3.31, ["#86BBDA", "#2E6C9D"], 0.24 if phone else 0.04),
        )
        if phone:
            frame.add(self.plate(1.4, 0.05, self.paper).shift(DOWN * 1.52))
        else:
            frame.add(Dot(UP * 1.76, radius=0.043, color=self.soft))
        item = self.landscape(1) if payload == "image" else self.device("document")
        item.scale(1.44 / max(item.width, item.height)).move_to(LEFT * 2.04 + UP * 0.17)
        window = VGroup(
            self.plate(3.42, 2.44, self.paper, 0.12),
            self.plate(3.42, 0.35, self.muted, 0.09).shift(UP * 1.04),
        )
        window.add(
            *[
                Dot([-1.46 + i * 0.21, 1.04, 0], radius=0.056, color=color)
                for i, color in enumerate(("#F58A6C", "#F5CB70", "#7ED7C0"))
            ]
        )
        contents = item.copy().scale(0.88).move_to(DOWN * 0.18)
        window.add(contents)
        window.shift(RIGHT * 1.26)
        self.add(frame, item)
        self.play(TransformFromCopy(item, window), run_time=0.78)
        pointer = self.packet("touch").scale_to_fit_width(0.39).move_to(window[1].get_center() + DR * 0.12)
        self.play(FadeIn(pointer, shift=UL * 0.18), run_time=0.30)
        self.play(VGroup(window, pointer).animate.shift(LEFT * 0.62 + DOWN * 0.28), run_time=0.67)
        self.play(pointer.animate.move_to(window[2].get_center() + DR * 0.13), run_time=0.48)
        self.play(FadeOut(pointer), FadeOut(window, scale=0.73), run_time=0.44)
        frame = SurroundingRectangle(item, buff=0.15, color=self.paper, stroke_width=4, corner_radius=0.11)
        self.play(Create(frame), run_time=0.51)
        self.wait(1.22)
