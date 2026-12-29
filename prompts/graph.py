# Standalone event choreography. No model coordinates or user-supplied code.
from heapq import heappop, heappush
from math import hypot

from manim import *


def crosses_box(a, b, box):
    # Clip the segment to the open interior. A path may travel along a padded boundary.
    lo, hi = 0.0, 1.0
    for i in (0, 1):
        delta = b[i] - a[i]
        if abs(delta) < 1e-8:
            if not box[i] + 1e-8 < a[i] < box[i + 2] - 1e-8:
                return False
        else:
            u, v = (box[i] - a[i]) / delta, (box[i + 2] - a[i]) / delta
            lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
    return hi - lo > 1e-8


def connection(start, end, obstacles):
    # Shortest visible polyline between the four ports of each actor.
    def ports(rect):
        x, y, u, v = rect
        return [(x, (y + v) / 2), (u, (y + v) / 2), ((x + u) / 2, y), ((x + u) / 2, v)]

    source, target = ports(start), ports(end)
    vertices = source + target
    for x, y, u, v in obstacles:
        vertices.extend([(x, y), (u, y), (x, v), (u, v)])
    vertices = set(point for point in vertices if -6.53 <= point[0] <= 6.53 and -2.91 <= point[1] <= 2.03)
    queue = [(0.0, p, [p]) for p in source if p in vertices]
    queue.sort()
    while queue:
        cost, point, path = heappop(queue)
        if point not in vertices:
            continue
        if point in target:
            return path
        vertices.remove(point)
        for p in vertices:
            distance = hypot(p[0] - point[0], p[1] - point[1])
            if distance < 1e-6 or any(crosses_box(point, p, box) for box in obstacles):
                continue
            heappush(queue, (cost + distance + 0.22, p, path + [p]))
    raise ValueError("No clear path between objects. Use a relay layout or divide the scene")


def ranks(labels, events):
    # Layer the acyclic portion. Return events do not move a station already placed.
    edges = {label: [] for label in labels}
    position = {label: i for i, label in enumerate(labels)}
    for event in events:
        for a in event.get("from", []):
            for b in event["to"]:
                if position[a] < position[b]:
                    edges[b].append(a)
    depth = {}
    for label in labels:
        depth[label] = max((depth[p] + 1 for p in edges[label]), default=0)
    return [[label for label in labels if depth[label] == d] for d in range(max(depth.values()) + 1)]


def diagram_slots(labels, events, layout, reverse):
    # Each row uses the outer margin for names, leaving an open passage between rows.
    n = len(labels)
    order = list(reversed(labels)) if reverse else labels
    groups = ranks(order, events)
    if layout == "weave":
        if n <= 4:
            groups = [[name] for name in order]
        else:
            groups = [order[i : i + 2][:: (-1 if i % 4 else 1)] for i in range(0, n, 2)]
    elif n == 2:
        groups = [[name] for name in order]
    elif reverse or max(map(len, groups)) > 2 or not 2 <= len(groups) <= 4:
        cut = (n + 1) // 2
        # A long path folds back on itself. The handoff to row two is a short vertical move.
        groups = [[name] for name in order[:cut]]
        for group, name in zip(reversed(groups), order[cut:]):
            group.append(name)
    span = 4.4 if len(groups) <= 2 else 4.85
    xs = np.linspace(-span, span, len(groups)) if len(groups) > 1 else [0]
    pitch = 4.50 if len(groups) <= 2 else min(3.55, 9.70 / (len(groups) - 1) - 0.30)
    slots = {}
    for i, (x, group) in enumerate(zip(xs, groups)):
        for row, name in enumerate(group):
            if len(group) == 2 or layout == "weave":
                top = row == 0 if len(group) == 2 else i % 2 == 0
                # Both rows need a continuous corridor wider than a moving packet plus clearance.
                size = 1.39 if len(group) == 2 else (2.30 if n == 2 else 1.89)
                y = (0.60 if top else -1.41) if len(group) == 2 else (0.18 if top else -1.02)
                slots[name] = (x, y, size, 1.79 if top else -2.64, pitch)
            else:
                slots[name] = (x, -0.06, min(2.75, pitch - 0.69), -2.17, pitch)
    return slots


class GraphShots:
    def path_scene(self, labels, kinds, payload="data", reverse=False):
        events = [{"from": [a], "to": [b], "payload": payload} for a, b in zip(labels, labels[1:])]
        self.scene(events, dict(zip(labels, kinds)), reverse)

    def loop_scene(self, labels, kinds):
        events = [{"from": [a], "to": [b], "payload": "data"} for a, b in zip(labels, labels[1:] + labels[:1])]
        self.scene(events, dict(zip(labels, kinds)))

    def scene(self, events, icons, reverse=False):
        if self.layout_name == "relay":
            return self.relay(events, icons, reverse)
        slots = diagram_slots(list(icons), events, self.layout_name, reverse)
        parcel = any(e.get("payload") == "parcel" for e in events)
        items, boxes, obstacles = {}, {}, []
        for i, (label, kind) in enumerate(icons.items()):
            x, y, size, ty, width = slots[label]
            icon = self.device(kind, moving_parcel=parcel)
            icon.scale(size / max(icon.height, icon.width)).move_to([x, y, 0])
            name = self.label(label, 30, width, bold=True, height=0.63, lines=2).move_to([x, ty, 0])
            self.reserve(f"object {i + 1}", icon, pad=0.04)
            self.reserve(f"label {i + 1}", name)
            items[label] = VGroup(icon, name)
            for obj in (icon, name):
                a, b, c, d = self.bounds(obj)
                box = (a - 0.20, b - 0.20, c + 0.20, d + 0.20)
                if obj is icon:
                    boxes[label] = box
                obstacles.append(box)
        visible = set()
        if self.reveal == "together":
            self.add(*items.values())
            visible.update(items)
            self.wait(0.34)
        else:
            initial = events[0].get("from", []) or [events[0]["focus"]]
            self.add(*(items[v] for v in initial))
            visible.update(initial)
        # Retain the path in a compact diagram. Clear the previous step before a dense
        # transfer or a return that would draw two opposite arrows on the same line.
        edges = [(a, b) for e in events for a in e.get("from", []) for b in e["to"]]
        clear_paths = len(icons) > 5 or len(edges) > 6 or any((b, a) in edges for a, b in edges)
        active, trails = [], []
        for event in events:
            labels = [event["focus"]] if "focus" in event else event["from"] + event["to"]
            incoming = [FadeIn(items[label], shift=UP * 0.10) for label in labels if label not in visible]
            if incoming:
                self.play(*incoming, run_time=0.42)
                visible.update(labels)
            if active or trails:
                self.play(
                    *[items[name][1].animate.set_color(self.ink) for name in active],
                    *[
                        FadeOut(trail) if clear_paths and "to" in event else trail.animate.set_opacity(0.35)
                        for trail in trails
                    ],
                    run_time=0.23,
                )
            if "focus" in event:
                active = labels
                target = items[labels[0]]
                self.play(
                    target[1].animate.set_color(self.accent),
                    target[0].animate(rate_func=there_and_back).scale(1.075),
                    run_time=0.69,
                )
                self.wait(0.33)
                continue
            active, trails, moves, packets = event["to"], [], [], []
            for left in event["from"]:
                for right in event["to"]:
                    path = connection(boxes[left], boxes[right], obstacles)
                    points = [np.array([x, y, 0.0]) for x, y in path]
                    trail = VMobject(stroke_color=self.accent, stroke_width=5).set_points_as_corners(points)
                    packet = self.packet(event["payload"])
                    packet.scale(0.33 / max(packet.width, packet.height)).move_to(points[0]).set_z_index(3)
                    packets.append(packet)
                    trails.append(trail)
                    moves.extend([Create(trail), MoveAlongPath(packet, trail.copy())])
            self.play(*moves, run_time=0.88 if self.promo else 1.13)
            self.remove(*packets)
            for trail in trails:
                end = trail.get_end()
                direction = normalize(end - trail.point_from_proportion(0.99))
                normal = np.array([-direction[1], direction[0], 0])
                tip = Polygon(
                    end + direction * 0.045,
                    end - direction * 0.16 + normal * 0.10,
                    end - direction * 0.16 - normal * 0.10,
                    fill_opacity=1,
                    fill_color=self.accent,
                    stroke_width=0,
                )
                trail.add(tip)
            self.play(*[items[label][1].animate.set_color(self.accent) for label in active], run_time=0.26)
            self.wait(0.26)
        self.wait(1.13)

    def relay(self, events, icons, reverse):
        # Stage only the current event, enlarging its payload while it changes hands.
        direction = LEFT if reverse else RIGHT
        stage_slots = self._slots.copy()
        for index, event in enumerate(events):
            if index:
                self.play(*[FadeOut(obj) for obj in self.mobjects if obj is not self.title and obj not in self._rail_objects], run_time=0.32)
            self._slots = stage_slots.copy()
            if "focus" in event:
                name = event["focus"]
                device = self.device(icons[name])
                device.scale(3.60 / max(device.width, device.height)).move_to([0, 0.06, 0])
                title = self.label(name, 36, 10, bold=True, height=0.79).move_to([0, -2.35, 0])
                self.add(self.reserve("active object", device))
                self.play(FadeIn(self.reserve("active label", title)), device.animate.scale(1.04), run_time=0.69)
                self.wait(0.70)
                continue
            groups, anchors = [], []
            for side, names in ((-direction, event["from"]), (direction, event["to"])):
                group, ports = VGroup(), []
                for j, label in enumerate(names):
                    icon = self.device(icons[label], moving_parcel=event["payload"] == "parcel")
                    if len(names) == 1:
                        icon.scale(3.15 / max(icon.width, icon.height)).move_to(side * 4.55 + UP * 0.04)
                        name = self.label(label, 30, 4.12, bold=True, height=0.87, lines=2).move_to(
                            side * 4.55 + DOWN * 2.31
                        )
                        port = side * 2.76
                    else:
                        y = -0.38 + (len(names) - 1 - 2 * j) * 2.25 / len(names)
                        cap = min(1.68, 4.12 / len(names))
                        icon.scale(cap / max(icon.width, icon.height)).move_to(side * 3.03 + UP * y)
                        name = self.label(label, 27, 2.47, bold=True, height=0.83, lines=2)
                        name.move_to(side * 4.10 + UP * y, aligned_edge=-side)
                        port = side * 1.98 + UP * y
                    self.reserve(label, icon)
                    self.reserve(label + " name", name)
                    group.add(icon, name)
                    ports.append(port)
                groups.append(group)
                anchors.append(ports)
            if event["payload"] == "image":
                packet = self.landscape()
            else:
                packet = self.packet(event["payload"])
            size = 2.56 if event["payload"] in ("screen", "image") else 1.82
            packet.scale(size / max(packet.width, packet.height)).move_to(DOWN * 0.24)
            self.reserve("in transit", packet)
            self.add(groups[0])
            self.play(FadeIn(groups[1], shift=direction * 0.16), run_time=0.41)
            for step, (ports, side) in enumerate(zip(anchors, (-direction, direction))):
                end = packet.get_edge_center(side) + side * 0.16
                arrows = []
                for point in ports:
                    a, b = (point, end) if step == 0 else (end, point)
                    arrows.append(Arrow(a, b, buff=0, color=self.accent, stroke_width=5, tip_length=0.18))
                self.play(*[GrowArrow(obj) for obj in arrows], run_time=0.40)
                if step == 0:
                    self.play(FadeIn(packet, shift=direction * 0.32, scale=0.57), run_time=0.55)
                    self.wait(0.28)
                else:
                    self.play(*[obj.animate.set_color(self.accent) for obj in groups[1][1::2]], run_time=0.27)
            self.wait(0.84 if index + 1 < len(events) else 1.43)
