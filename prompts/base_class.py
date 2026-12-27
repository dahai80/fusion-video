base_class = """
class TeachingScene(Scene):
    def setup_layout(self, title_text, lecture_lines):
        # BASE
        self.camera.background_color = "#e0f2fe"
        self.title = Text(title_text, font_size=28, color="#0f172a").to_edge(UP)
        self.add(self.title)

        # Left-side lecture content (bullets with "-")
        lecture_texts = [Text(line, font_size=22, color="#334155") for line in lecture_lines]
        self.lecture = VGroup(*lecture_texts).arrange(DOWN, aligned_edge=LEFT).scale(0.8)
        self.lecture.to_edge(LEFT, buff=0.2)
        self.add(self.lecture)

        # Define fine-grained animation grid (4x4 grid on right side)
        self.grid = {}
        rows = ["A", "B", "C", "D", "E", "F"]  # Top to bottom
        cols = ["1", "2", "3", "4", "5", "6"]  # Left to right

        for i, row in enumerate(rows):
            for j, col in enumerate(cols):
                x = 0.5 + j * 1
                y = 2.2 - i * 1
                self.grid[f"{row}{col}"] = np.array([x, y, 0])

    def place_at_grid(self, mobject, grid_pos, scale_factor=1.0):
        mobject.scale(scale_factor)
        mobject.move_to(self.grid[grid_pos])
        return mobject

    def place_in_area(self, mobject, top_left, bottom_right, scale_factor=1.0):
        tl_pos = self.grid[top_left]
        br_pos = self.grid[bottom_right]

        # Calculate center of the area
        center_x = (tl_pos[0] + br_pos[0]) / 2
        center_y = (tl_pos[1] + br_pos[1]) / 2
        center = np.array([center_x, center_y, 0])

        mobject.scale(scale_factor)
        mobject.move_to(center)
        return mobject

    # ===== kinetic helpers (call these for promo-style motion) =====

    def shadow_card(self, rect, offset=(0.06, -0.06, 0), shadow_opacity=0.25):
        # Pseudo-3D card: dark copy behind the panel as a drop shadow.
        shadow = rect.copy().set_fill("#0f172a", opacity=shadow_opacity).set_stroke(width=0)
        shadow.shift(offset)
        self.play(FadeIn(shadow, run_time=0.3))
        self.play(FadeIn(rect, run_time=0.4))
        return VGroup(shadow, rect)

    def focus_on(self, target, scale=1.15, dim=0.4, run_time=0.6):
        # Zoom emphasis: scale the active element up, dim everything else.
        others = [m for m in self.mobjects if m is not target and m is not self.title]
        anims = [target.animate.scale(scale)]
        for m in others:
            anims.append(m.animate.set_opacity(dim))
        self.play(*anims, run_time=run_time)

    def unfocus(self, scale=1 / 1.15, run_time=0.5):
        # Restore opacity of everything except the lecture/title anchors.
        anchors = set()
        if hasattr(self, "title"):
            anchors.add(self.title)
        if hasattr(self, "lecture"):
            anchors.add(self.lecture)
        anims = []
        for m in self.mobjects:
            if m in anchors:
                continue
            anims.append(m.animate.set_opacity(1.0))
        if anims:
            self.play(*anims, run_time=run_time)

    def wipe(self, color="#7c3aed", run_time=0.5):
        # Full-screen accent rectangle sweeping left-to-right as a transition.
        w, h = self.camera.frame_width, self.camera.frame_height
        bar = Rectangle(width=w, height=h, fill_color=color, fill_opacity=1.0, stroke_width=0)
        bar.move_to([-w, 0, 0])
        self.play(bar.animate.move_to([w, 0, 0]), run_time=run_time, rate_func=linear)
        self.remove(bar)

    def kinetic_reveal(self, text, at_grid, mask_color="#7c3aed", run_time=0.8):
        # Masked sweep reveal: a colored block passes over the word, leaving it behind.
        self.place_at_grid(text, at_grid)
        mask = Rectangle(width=text.width + 0.3, height=text.height + 0.2,
                         fill_color=mask_color, fill_opacity=1.0, stroke_width=0)
        mask.move_to(text.get_center() + np.array([-text.width - 0.2, 0, 0]))
        self.add(text)
        self.play(mask.animate.move_to(text.get_center() + np.array([text.width + 0.2, 0, 0])),
                  run_time=run_time, rate_func=smooth)
        self.remove(mask)
        return text

    def letters_assemble(self, text, at_grid, run_time=1.0):
        # Kinetic typography: letters fly in with a staggered wave.
        self.place_at_grid(text, at_grid)
        chars = VGroup(*[c for c in text])
        self.play(LaggedStart(*[FadeIn(c, shift=UP * 0.4) for c in chars],
                              lag_ratio=0.12, run_time=run_time))
        return text

    def handoff(self, old, new, run_time=0.6):
        # Occlusion handoff: new element covers the old exactly where it sat.
        new.move_to(old.get_center())
        self.play(FadeIn(new, scale=1.1), FadeOut(old, scale=0.9), run_time=run_time)
        return new

    def count_up(self, at_grid, start, end, unit="", font_size=44, color="#7c3aed", run_time=1.2):
        # Animated number counter (pure Text, no LaTeX dependency).
        tracker = ValueTracker(start)
        label = Text(str(int(start)), font_size=font_size, color=color)
        label.add_updater(lambda m: m.become(
            Text(str(int(round(tracker.get_value()))), font_size=font_size, color=color).move_to(m.get_center())
        ))
        self.place_at_grid(label, at_grid)
        if unit:
            unit_text = Text(unit, font_size=font_size * 0.5, color="#334155")
            unit_text.next_to(label, RIGHT, buff=0.1)
            self.play(FadeIn(unit_text, run_time=0.2))
        self.play(tracker.animate.set_value(end), run_time=run_time)
        label.clear_updaters()
        if unit:
            return VGroup(label, unit_text)
        return label
"""
