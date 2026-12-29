# The injected source keeps each generated scene independently re-renderable.
base_class = r'''
class TeachingScene(Scene):
    promo = False

    def setup_layout(self, title_text, lecture_lines, show_title=True, rail=False, summary=()):
        self.bg, self.ink, self.muted = "#e0f2fe", "#0f172a", "#334155"
        self.accent, self.soft, self.paper = "#075fbc", "#b5d4ea", "#f9fcff"
        self._slots = []
        self._illustrated = False
        self.camera.background_color = self.bg
        import manimpango
        fonts = set(manimpango.list_fonts())
        def installed(names):
            return next((name for name in names if name in fonts), "")
        self.sans = installed(("Helvetica Neue", "Inter", "Noto Sans", "DejaVu Sans", "Arial"))
        self.cjk = installed(("PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC",
                              "Microsoft YaHei", "Hiragino Sans GB", "WenQuanYi Zen Hei", "SimHei"))
        self.title = self.label(title_text, 52, 12.4, bold=True, height=1.22, lines=2)
        self.title.move_to([-6.22, 2.85, 0], aligned_edge=LEFT)
        self._rail_objects = []
        if rail:
            # Expand the camera, not the animation coordinates: paths and reserved
            # artwork bounds remain identical for every motion technique.
            self.camera.frame_width = 20
            self.camera.frame_height = 11.25
            self.camera.frame_center = np.array([-2.6, -0.5, 0])
            self.title = self.label(title_text, 46, 4.85, bold=True, height=2.5, lines=4)
            self._rail_objects.append(self.title)
            for index, sentence in enumerate(summary):
                color = self.muted if index else self.accent
                self._rail_objects.append(self.label(sentence, 33, 4.85, color, height=2.95, lines=5))
            rail_group = VGroup(*self._rail_objects).arrange(DOWN, aligned_edge=LEFT, buff=0.5)
            rail_group.move_to([-12, -0.5, 0], aligned_edge=LEFT)
            # Moving scenery exits through the old left edge of the stage.
            # Mask its overscan so it cannot travel through the reading column.
            mask = Rectangle(width=5.5, height=11.25, stroke_width=0,
                             fill_color=self.bg, fill_opacity=1).move_to([-9.85, -0.5, 0])
            mask.set_z_index(1000)
            rail_group.set_z_index(1001)
            self._rail_objects.insert(0, mask)
            self.add(*self._rail_objects)
        elif show_title:
            self.reserve("title", self.title)
            self.add(self.title)
        # Retain indexable narration for older custom subclasses without drawing a second transcript.
        self.lecture = VGroup(*[self.label(s, 25, 11) for s in lecture_lines])
        self.grid = {f"{row}{col+1}": np.array([(col-2.5)*2.06, 1.67-i*0.81, 0])
                     for i, row in enumerate("ABCDEF") for col in range(6)}
        self._focused = []

    def label(self, value, size, width, color=None, bold=False, height=None, lines=1):
        import re
        value = str(value).strip()
        uses_cjk = bool(re.search(r"[\u3400-\u9fff]", value))
        if uses_cjk and not self.cjk:
            raise ValueError("Install a Chinese font such as Noto Sans CJK SC to render these labels")
        font = self.cjk if uses_cjk else self.sans

        def make(text):
            return Text(text, font=font, font_size=size, color=color or self.ink,
                        weight="BOLD" if bold else "NORMAL", disable_ligatures=True)

        def fit(text):
            scale = min(1, width/max(text.width, 1e-6), (height or 8)/max(text.height, 1e-6))
            return text.scale(scale), scale

        label, scale = fit(make(value))
        if scale < 0.78 and lines > 1:
            # Try balanced, word-safe lines. Measure each candidate with the renderer's own fonts.
            parts = re.findall(r"[^\s\u3000-\u9fff]+|[\u3000-\u9fff]|\s+", value)
            for count in range(2, min(len(parts), lines)+1):
                opportunities = [i for i in range(1, len(parts))
                                 if parts[i] not in "，。！？、）》】.,:?!%"]
                cuts = sorted({min(opportunities, key=lambda i: abs(
                    len("".join(parts[:i])) - len(value)*row/count
                )) for row in range(1, count)}) if opportunities else []
                bounds = [0, *cuts, len(parts)]
                rows = ["".join(parts[i:j]).strip() for i, j in zip(bounds, bounds[1:])]
                if all(rows):
                    candidate, score = fit(make("\n".join(rows)))
                    if score > scale:
                        label, scale = candidate, score
        if height and size*scale < 13:
            raise ValueError(f"Unreadable label in a {width:.1f} x {height:.1f} slot: {value!r}. Shorten it")
        return label

    @staticmethod
    def bounds(item):
        return (item.get_left()[0], item.get_bottom()[1], item.get_right()[0], item.get_top()[1])

    @staticmethod
    def intersects(a, b, gap=0):
        return (min(a[2], b[2])-max(a[0], b[0]) > -gap and
                min(a[3], b[3])-max(a[1], b[1]) > -gap)

    def reserve(self, name, item, pad=0):
        # Reserve the visible extent, including any planned pulse, before animating.
        left, bottom, right, top = self.bounds(item)
        box = (left-pad, bottom-pad, right+pad, top+pad)
        if box[0] < -6.78 or box[2] > 6.78 or box[1] < -3.12 or box[3] > 3.62:
            raise ValueError(f"Off-stage object: {name} {box}")
        for other, previous in self._slots:
            if self.intersects(box, previous, 0.045):
                raise ValueError(f"Overlapping slots: {name} and {other}")
        self._slots.append((name, box))
        return item

    def check_visible_text(self):
        # Also check custom scenes which do not use the pre-planned slots.
        seen, labels = set(), []
        for group in self.mobjects:
            for obj in group.get_family():
                if id(obj) in seen or not isinstance(obj, (Text, MathTex, Tex)):
                    continue
                seen.add(id(obj))
                if obj.width < 0.01 or obj.height < 0.01 or not any(
                    p.get_fill_opacity() > 0.5 for p in obj.family_members_with_points()
                ):
                    continue
                box = self.bounds(obj)
                text = getattr(obj, "text", type(obj).__name__)
                if obj in self._rail_objects:
                    if box[0] < -12.6 or box[2] > -7 or box[1] < -6.125 or box[3] > 5.125:
                        raise ValueError(f"Clipped summary: {text!r}")
                elif box[0] < -6.95 or box[2] > 6.95 or box[1] < -3.72 or box[3] > 3.72:
                    raise ValueError(f"Clipped text: {text!r}")
                for other, prev in labels:
                    if self.intersects(box, prev, -0.025):
                        raise ValueError(f"Overlapping text: {text!r} and {other!r}")
                labels.append((text, box))
        return labels

    def check_artwork(self, labels):
        # Exclude glyph paths from the subject, including glyph paths inside a group.
        fills, panels = [], []
        def visit(item):
            if item in self._rail_objects or isinstance(item, (Text, MathTex, Tex)):
                return
            if isinstance(item, ImageMobject):
                self._illustrated = self._illustrated or item.width*item.height >= 1.5
                return
            if (isinstance(item, VMobject) and item.has_points() and item.get_fill_opacity() > 0.05
                    and min(item.width, item.height) > 0.15):
                fills.append(item.width * item.height)
                if isinstance(item, Rectangle) and item.get_fill_opacity() > 0.8:
                    panels.append(self.bounds(item))
            for sub in item.submobjects:
                visit(sub)
        for item in self.mobjects:
            visit(item)
        for _, text in labels:
            for panel in panels:
                if self.intersects(text, panel, -0.06) and not (
                    panel[0] <= text[0] and panel[1] <= text[1] and
                    panel[2] >= text[2] and panel[3] >= text[3]
                ):
                    raise ValueError("Text crosses the edge of a filled panel")
        if len(fills) >= 2 and sum(fills) > 1.5:
            self._illustrated = True

    def check_frame(self):
        labels = self.check_visible_text()
        if getattr(self, "_stage_groups", None):
            self.check_stage()
        if len(self._slots) <= 1:
            self.check_artwork(labels)

    def update_to_time(self, t):
        # Inspect every animated frame after all object and scene updaters have run.
        super().update_to_time(t)
        if self._layout_error is not None:
            return
        try:
            self.check_frame()
        except ValueError as exc:
            # Defer the exception until Manim has closed the movie writer thread.
            self._layout_error = f"{exc} at {self.renderer.time:.3f}s"

    def play(self, *args, **kwargs):
        self._layout_error = None
        result = super().play(*args, **kwargs)
        if self._layout_error:
            raise ValueError(self._layout_error)
        self.check_frame()
        return result

    def wait(self, *args, **kwargs):
        self.check_frame()
        return super().wait(*args, **kwargs)

    def tear_down(self):
        self.check_frame()
        if len(self._slots) <= 1 and not self._illustrated:
            raise ValueError("Sparse drawing: show a substantial illustrated subject with filled components")
        super().tear_down()

    def place_at_grid(self, mobject, grid_pos, scale_factor=1.0):
        point = self.grid[grid_pos]
        w = 2 * (6.25 - abs(point[0]))
        h = 2 * min(2.14 - point[1], point[1] + 2.82)
        scale = min(scale_factor, w/max(mobject.width, 1e-6), h/max(mobject.height, 1e-6))
        return mobject.scale(scale).move_to(point)

    def place_in_area(self, mobject, top_left, bottom_right, scale_factor=1.0):
        start, end = self.grid[top_left], self.grid[bottom_right]
        width, height = np.abs(start-end)[:2] + np.array([1.90, 0.74])
        fit = min(width/max(mobject.width, 1e-6), height/max(mobject.height, 1e-6))
        return mobject.scale(fit * min(scale_factor, 1)).move_to((start+end)/2)

    def shadow_card(self, rect, offset=(0.06, -0.06, 0), shadow_opacity=0.15):
        shadow = rect.copy().set_fill(self.ink, opacity=shadow_opacity).set_stroke(width=0).shift(offset)
        group = VGroup(shadow, rect)
        self.play(FadeIn(group, shift=UP*0.10), run_time=0.4)
        return group

    def focus_on(self, target, scale=1.10, dim=0.4, run_time=0.5):
        if self._focused:
            self.unfocus()
        others = [m for m in self.mobjects if target not in m.get_family()
                  and m not in target.get_family() and m is not self.title]
        self._focused = [(m, m.copy()) for m in [target, *others]]
        self.play(target.animate.scale(scale), *[m.animate.fade(1-dim) for m in others], run_time=run_time)

    def unfocus(self, scale=None, run_time=0.4):
        if self._focused:
            self.play(*[Transform(m, original) for m, original in self._focused], run_time=run_time)
            self._focused = []

    def wipe(self, color=None, run_time=0.5):
        w, h = config.frame_width, config.frame_height
        bar = Rectangle(width=w, height=h, fill_color=color or self.accent, fill_opacity=1, stroke_width=0)
        bar.move_to([-w, 0, 0])
        self.play(bar.animate.move_to([w, 0, 0]), run_time=run_time, rate_func=linear)
        self.remove(bar)

    def kinetic_reveal(self, text, at_grid, mask_color=None, run_time=0.8):
        self.place_at_grid(text, at_grid)
        self.play(FadeIn(text, shift=UP*0.18), run_time=run_time)
        return text

    def letters_assemble(self, text, at_grid, run_time=1.0):
        self.place_at_grid(text, at_grid)
        self.play(LaggedStart(*[FadeIn(c, shift=UP*0.18) for c in text], lag_ratio=0.1), run_time=run_time)
        return text

    def handoff(self, old, new, run_time=0.6):
        new.move_to(old)
        self.play(FadeIn(new, shift=UP*0.1), FadeOut(old, shift=UP*0.1), run_time=run_time)
        return new

    def count_up(self, at_grid, start, end, unit="", font_size=44, color=None, run_time=1.2):
        places = max(len(str(v).partition(".")[2]) for v in (start, end))
        def number(value):
            label = self.label(f"{value:.{places}f}{unit}", font_size, 5, color or self.accent)
            return self.place_at_grid(label, at_grid)
        label = number(start)
        self.play(UpdateFromAlphaFunc(label, lambda m, t: m.become(number(start+(end-start)*t))),
                  run_time=run_time)
        return label

    def square_on_edge(self, a, b, color=None):
        # Walk a counterclockwise polygon. Its exterior lies to the right of each edge.
        a, b = np.array(a), np.array(b)
        x, y = (b-a)[:2]
        offset = np.array([y, -x, 0])
        return Polygon(a, b, b+offset, a+offset, color=color or self.ink,
                       fill_opacity=0.08, stroke_width=3)

    def show_leg_squares(self, a, b):
        if min(a, b) <= 0:
            raise ValueError("Both legs must be positive")
        points = [ORIGIN, RIGHT*a, UP*b]
        tri = Polygon(*points, color=self.ink, fill_color=self.soft, fill_opacity=1, stroke_width=3)
        marker = RightAngle(Line(ORIGIN, RIGHT), Line(ORIGIN, UP), length=0.12*min(a, b),
                            color=self.muted, stroke_width=2)
        squares = VGroup(*[self.square_on_edge(start, end, self.accent if i==1 else self.ink)
                           for i, (start, end) in enumerate(zip(points, points[1:]+points[:1]))])
        diagram = VGroup(tri, marker, squares)
        self.place_in_area(diagram, "A1", "F3")
        # A very slender triangle still needs visible areas. Keep tiny values in the equation.
        squares.set_fill(opacity=0.26)
        from decimal import Decimal
        a, b = Decimal(str(a)), Decimal(str(b))
        values = [a*a, a*a+b*b, b*b]
        def fmt(x):
            return format(x, "f").rstrip("0").rstrip(".") if x % 1 else str(int(x))
        labels = VGroup(*[self.label(fmt(v), 37, square.width*0.78,
                                     self.accent if i==1 else self.ink, True).move_to(square)
                          for i, (v, square) in enumerate(zip(values, squares))])
        equality = VGroup(*[self.label(text, 47, 1.5, self.accent if i==4 else self.ink, True)
                            for i, text in enumerate([fmt(a*a), "+", fmt(b*b), "=", fmt(a*a+b*b)])])
        equality.arrange(RIGHT, buff=0.23)
        if equality.width > 5.6:
            equality.scale_to_fit_width(5.6)
        equality.move_to([3.1, -0.35, 0])
        self.add(tri, marker)
        for i, j in ((0, 0), (2, 2), (1, 4)):
            self.play(DrawBorderThenFill(squares[i]), run_time=0.72)
            parts = [FadeIn(equality[j], shift=RIGHT*0.18)]
            if labels[i].height >= 0.22:
                self.play(FadeIn(labels[i]), run_time=0.30)
                parts.append(Indicate(labels[i], color=self.accent, scale_factor=1.08))
            if j:
                parts.append(FadeIn(equality[j-1]))
            self.play(*parts, run_time=0.64)
        self.wait(1.25)
'''
