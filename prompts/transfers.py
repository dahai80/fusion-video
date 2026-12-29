# Standalone Manim choreography for moving objects and changing ownership.
from manim import *


class MotionShots:
    def cargo(self, payload, size):
        obj = self.landscape(1) if payload == "image" else self.packet(payload)
        return obj.scale(size / max(obj.width, obj.height)).set_z_index(5)

    def journey(self, labels=None, kinds=None, payload="data", reverse=False, events=None, icons=None):
        if events:
            labels = events[0]["from"] + [e["to"][0] for e in events]
            kinds, payload = [icons[label] for label in labels], events[0]["payload"]
        direction = LEFT if reverse else RIGHT
        n = len(labels)

        # Keep type still as the world scrolls. The active station is the only
        # large label, so even an eight-stop itinerary fits without squashing it.
        def caption(i):
            return self.label(labels[i], 40, 9.45, bold=True, height=0.76, lines=2).move_to(DOWN * 2.52)

        label = caption(0)
        self.reserve("station name", Rectangle(width=9.50, height=0.80).move_to(label))
        self.add(label)
        drive = payload == "parcel" and "truck" in kinds[1:-1] and n == 3
        if drive:
            return self.delivery(kinds, direction, label, caption)
        stage = self.reserve("tracking field", Rectangle(width=13.25, height=3.94).move_to(DOWN * 0.03))
        stations = VGroup()
        for i, kind in enumerate(kinds):
            device = self.device(kind, moving_parcel=payload == "parcel")
            device.scale(2.30 / max(device.width, device.height))
            device.move_to(UP * 0.69 + direction * (i * 9.0))
            stations.add(device)
        belt = self.plate(stage.width, 0.49, "#9DC3E0", 0.24).shift(DOWN * 1.60)
        rollers = VGroup(
            *[
                VGroup(
                    Dot(radius=0.143, color=self.muted),
                    Dot(radius=0.078, color=self.paper),
                    Dot(RIGHT * 0.086, radius=0.03, color=self.paper),
                ).move_to([x, -1.60, 0])
                for x in np.linspace(-6.30, 6.30, 23)
            ]
        )
        packet = self.cargo(payload, 1.31)
        rest = DOWN * (1.37 - packet.height / 2)
        self.add(stations, belt, rollers)
        self.play(FadeIn(packet.move_to(rest), shift=DOWN * 0.43, scale=0.50), run_time=0.47)
        for i in range(1, n):
            # The belt rotates underneath a tracked object. Near and distant motion
            # are derived from the same displacement, with pauses at each stop.
            self.play(
                stations.animate.shift(-direction * 9),
                *[Rotate(r, -direction[0] * TAU * 1.65, about_point=r.get_center()) for r in rollers],
                packet.animate(rate_func=there_and_back).shift(direction * 1.03),
                FadeOut(label),
                run_time=1.38 if self.promo else 1.74,
            )
            label = caption(i)
            self.play(
                FadeIn(label), stations[i].animate(rate_func=there_and_back).scale(1.055), run_time=0.46
            )
        target = stations[-1]
        if payload in ("document", "image", "screen") and kinds[-1] in ("phone", "screen"):
            dest = packet.copy().scale_to_fit_width(target[1].width * 0.96).move_to(target[1])
            if dest.height > target[1].height:
                dest.scale_to_fit_height(target[1].height)
            self.play(Transform(packet, dest), FadeOut(target[1]), run_time=0.60)
        else:
            self.play(
                FadeOut(packet, shift=UP * 1.02, scale=0.34),
                target.animate(rate_func=there_and_back).scale(1.06),
                run_time=0.60,
            )
        self.wait(1.06)

    def delivery(self, kinds, direction, label, caption):
        # Side-scrolling location shot. The actual carton moves into the truck,
        # travels with it and comes out at the destination. No extra stop is added.
        self.reserve("road", Rectangle(width=13.30, height=3.96).shift(DOWN * 0.04))
        start, end = self.device(kinds[0]), self.device(kinds[-1])
        for obj, x in ((start, -4.35), (end, 14.95)):
            obj.scale(min(3.05 / obj.height, 3.62 / obj.width))
            obj.move_to(direction * x + DOWN * 1.14, aligned_edge=DOWN)
        truck = self.device("truck").scale_to_fit_width(4.38)
        if direction[0] < 0:
            truck.flip()
        truck.move_to(DOWN * 1.34, aligned_edge=DOWN).set_z_index(3)
        parcel = truck[3].set_opacity(0)
        cargo = self.cargo("parcel", 1.33).move_to(-direction * 3.61 + DOWN * 0.78)
        road = self.plate(14.5, 0.54, self.muted, 0).move_to(DOWN * 1.57)
        marks = VGroup(
            *[
                self.plate(0.64, 0.067, self.paper).move_to([x, -1.66, 0])
                for x in np.arange(-8, 26, 1.45) * direction[0]
            ]
        )
        town = VGroup()
        for i in range(18):
            h = (1.13, 2.07, 1.63, 2.46, 1.36)[i % 5]
            house = self.plate(1.38, h, "#BFDEF2" if i % 2 else "#B0D2E9", 0.05)
            windows = VGroup(*[self.plate(0.18, 0.18, "#D8EEF9", 0.02) for _ in range(6)])
            windows.arrange_in_grid(2, 3, buff=0.12).move_to(house.get_top() + DOWN * 0.47)
            town.add(
                VGroup(house, windows).move_to(direction * (1.56 * i - 8.4) + DOWN * 1.25, aligned_edge=DOWN)
            )
        for wheel in truck[5]:
            wheel.add(self.plate(0.09, 0.36, self.paper).move_to(wheel).set_z_index(4))
        self.add(town, start, end, road, marks, truck, cargo)
        self.play(
            cargo.animate(path_arc=-direction[0] * 0.82).scale_to_fit_width(parcel.width).move_to(parcel),
            run_time=0.96,
        )
        self.remove(cargo, label)
        parcel.set_opacity(1)
        label = caption(1)
        self.add(label)
        distance = 10.60
        self.play(
            town.animate.shift(-direction * 4.32),
            marks.animate.shift(-direction * distance),
            VGroup(start, end).animate.shift(-direction * distance),
            *[
                Rotate(w, -direction[0] * distance / (w.height / 2), about_point=w.get_center())
                for w in truck[5]
            ],
            run_time=2.36,
        )
        # Pull up on the near side of the shop.
        self.remove(label)
        self.add(caption(2))
        cargo = parcel.copy().set_z_index(5)
        parcel.set_opacity(0)
        self.add(cargo)
        self.play(
            cargo.animate(path_arc=direction[0] * 0.93).move_to(
                end.get_center() - direction * 0.44 + DOWN * 0.65
            ),
            run_time=0.85,
        )
        self.wait(1.03)

    def dispatch(self, labels=None, kinds=None, payload="data", reverse=False, events=None, icons=None):
        if not events:
            events = [{"from": [a], "to": [b], "payload": payload} for a, b in zip(labels, labels[1:])]
            icons = dict(zip(labels, kinds))
        slots = self._slots.copy()

        def cast(names, side):
            group = VGroup()
            pitch = min(2.46, 4.88 / len(names))
            for i, name in enumerate(names):
                y = -0.43 + ((len(names) - 1) / 2 - i) * pitch
                obj = self.device(icons[name], moving_parcel=event.get("payload") == "parcel")
                large = len(names) == 1
                span = 3.13 if large else min(1.86, pitch - 0.21)
                obj.scale(span / max(obj.width, obj.height)).move_to(
                    side * (4.31 if large else 3.44) + UP * y
                )
                if large:
                    obj.shift(UP * 0.44)
                    text = self.label(name, 33, 4.44, bold=True, height=0.79, lines=2).move_to(
                        side * 4.31 + DOWN * 2.46
                    )
                else:
                    text = self.label(name, 27, 2.12, bold=True, height=pitch - 0.22, lines=3)
                    text.move_to(side * 4.55 + UP * y, aligned_edge=-side)
                self.reserve("participant", obj, 0.04)
                self.reserve("name", text)
                group.add(VGroup(obj, text))
            return group

        source, target = None, None
        side = RIGHT if reverse else LEFT
        previous = []
        for event in events:
            self._slots = slots.copy()
            if "focus" in event:
                name = event["focus"]
                if name in previous:
                    item = target[previous.index(name)]
                    self.play(
                        item[0].animate(rate_func=there_and_back).scale(1.09),
                        item[1].animate.set_color("#117C76"),
                        run_time=0.88,
                    )
                else:
                    self.remove(*(obj for obj in self.mobjects if obj is not self.title and obj not in self._rail_objects))
                    item = cast([name], ORIGIN)
                    self.add(item)
                    self.play(item[0][0].animate(rate_func=there_and_back).scale(1.13), run_time=0.93)
                    previous = []
                continue
            # A shared set of endpoints stays still across a split and its join.
            if event["from"] == previous:
                self.remove(source)
                source = target
                side = -side
            else:
                self.remove(*(obj for obj in self.mobjects if obj is not self.title and obj not in self._rail_objects))
                source = cast(event["from"], side)
                self.add(source)
            target = cast(event["to"], -side)
            self.play(FadeIn(target, shift=side * 0.20), run_time=0.36)
            previous = event["to"]
            count = max(len(target), len(source))
            size = 1.68 if count == 1 else min(1.16, 3.45 / count)
            objects, moves = [], []
            for i in range(count):
                a, b = source[i % len(source)][0], target[i % len(target)][0]
                # Give every copy its own lane, including the instant a split
                # leaves a single sender or a join reaches a single recipient.
                start = a.get_y() if len(source) == count else 0.82 * b.get_y()
                end = b.get_y() if len(target) == count else 0.82 * a.get_y()
                p = side * 1.64 + UP * start
                q = -side * 1.64 + UP * end
                prop = self.cargo(event["payload"], size).move_to(p)
                path = CubicBezier(p, p - side * 1.58, q + side * 1.58, q)
                objects.append(prop)
                moves.append(MoveAlongPath(prop, path))
            self.play(*[FadeIn(prop, scale=0.35) for prop in objects], run_time=0.30)
            self.play(*moves, run_time=0.97 if self.promo else 1.26)
            self.play(
                *[FadeOut(obj, scale=0.48, shift=-side * 0.28) for obj in objects],
                *[person[1].animate.set_color(self.accent) for person in target],
                run_time=0.34,
            )
            self.wait(0.26)
        self.wait(0.98)

    def carousel(self, labels, kinds):
        # Rotate the wheel beneath an upright set of illustrations. The reader
        # sees the previous stage return, rather than an arrow pointing off screen.
        center = np.array([-3.56, -0.47, 0])
        count = len(labels)
        rim = Annulus(inner_radius=1.42, outer_radius=1.89, color=self.soft).move_to(center)
        self.reserve("wheel", Circle(radius=2.48).move_to(center))
        self.reserve("active stage", Rectangle(width=5.86, height=4.94).move_to([3.04, -0.45, 0]))
        self.add(rim)
        wheel = []
        for i, kind in enumerate(kinds):
            obj = self.device(kind)
            obj.scale(1.04 / max(obj.width, obj.height))
            mount = Dot(radius=0.72, color=self.paper, stroke_color=self.muted, stroke_width=2.6)
            item = VGroup(mount, obj.move_to(ORIGIN))
            angle = TAU * i / count
            item.move_to(center + 1.655 * np.array([np.cos(angle), np.sin(angle), 0]))
            wheel.append(item)
        self.add(Dot(center, radius=0.42, color=self.accent), Dot(center, radius=0.17, color=self.paper))

        # Do not animate a mount and its parent simultaneously. Manim can
        # detach children during a transform, letting them drift on later laps.
        def turn(group, alpha):
            for j, obj in enumerate(group):
                angle = TAU * (j - step - alpha) / count
                obj.move_to(center + 1.655 * np.array([np.cos(angle), np.sin(angle), 0]))

        assembly = VGroup(*wheel)
        self.add(assembly)
        for step in range(count + 1):
            i = step % count
            active = wheel[i]
            hero = self.device(kinds[i])
            hero.scale(3.39 / max(hero.width, hero.height)).move_to([3.04, 0.18, 0])
            name = self.label(labels[i], 39, 5.66, self.accent, True, height=0.85, lines=2).move_to(
                [3.04, -2.43, 0]
            )
            halo = Circle(radius=0.72, color=self.accent, stroke_width=6).move_to(active)
            self.play(FadeIn(halo), TransformFromCopy(active[1], hero), FadeIn(name), run_time=0.47)
            self.wait(0.33 if step < count else 1.01)
            if step < count:
                self.play(
                    FadeOut(name),
                    FadeOut(hero),
                    FadeOut(halo),
                    UpdateFromAlphaFunc(assembly, turn),
                    run_time=0.71,
                )

    def mirror(self, labels, kinds, payload, reverse=False):
        # The two devices keep their positions on the return leg. A touch has
        # an observable consequence on the other display, without moving files.
        screens, names = [], []
        for i, (label, kind) in enumerate(zip(labels, kinds)):
            x = (2 * i - 1) * (-3.27 if reverse else 3.27)
            center = np.array([x, 0.20, 0])
            phone = kind == "phone"
            width = 5.65 if phone else 5.92
            body = VGroup(
                self.plate(
                    width,
                    3.28 if phone else 3.50,
                    ["#67829F", "#CEDDED", self.muted],
                    0.44 if phone else 0.16,
                ),
                self.plate(width - 0.12, 3.16 if phone else 3.38, self.ink, 0.38 if phone else 0.12),
            )
            if phone:
                body.add(
                    self.plate(0.47, 0.12, "#526986").shift(UP * 1.42),
                    self.plate(1.38, 0.045, self.paper).shift(DOWN * 1.44),
                )
            else:
                body.add(
                    self.plate(0.47, 0.57, self.muted).shift(DOWN * 1.96),
                    self.plate(2.36, 0.15, self.ink).shift(DOWN * 2.21),
                )
            self.add(self.reserve(f"device {i}", body.shift(center)))
            name = self.label(label, 33, 5.72, bold=True, height=0.74, lines=2).move_to([x, -2.62, 0])
            self.add(self.reserve(f"name {i}", name))
            names.append(name)
            screens.append(self.desktop().scale_to_fit_width(4.44 if phone else 5.28).move_to(center))

        self.add(screens[0])
        if payload == "screen":
            self.play(names[0].animate.set_color(self.accent), run_time=0.31)
            # The two screens refresh in place. Moving a window on the source
            # then has an immediate, visible consequence on the destination.
            beams = [
                self.plate(0.064, display.height * 0.94, "#43D9D4", 0.02)
                .move_to(display.get_left() + RIGHT * 0.06)
                .set_z_index(5)
                for display in screens
            ]
            self.add(*beams)
            self.play(
                *[
                    beam.animate.shift(RIGHT * (display.width - 0.12))
                    for beam, display in zip(beams, screens)
                ],
                FadeIn(screens[1]),
                run_time=1.14,
            )
            self.remove(*beams)
            self.play(*[display[1:].animate.shift(RIGHT * 0.34) for display in screens], run_time=0.63)
            self.play(*[display[1:].animate.shift(LEFT * 0.34) for display in screens], run_time=0.64)
        else:
            self.add(screens[1])
            for i, display in enumerate(screens):
                tap = display[2].get_center()
                pointer = self.cargo("touch", 0.57).move_to(tap + DR * 0.22)
                self.play(FadeIn(pointer, shift=UL * 0.33), run_time=0.42)
                ripple = Circle(radius=0.23, color=self.accent, stroke_width=4).move_to(tap)
                self.play(
                    FadeOut(ripple, scale=3.23),
                    display[2].animate(rate_func=there_and_back).scale(0.82),
                    FadeOut(pointer),
                    run_time=0.46,
                )
            self.play(*[display[3].animate.set_color(self.accent) for display in screens], run_time=0.38)
        self.play(names[1].animate.set_color(self.accent), run_time=0.29)
        self.wait(1.22)
