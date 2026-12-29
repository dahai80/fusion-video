import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent import Section
from fvtools.review import dead_air, inspect_motion
from fvtools.storyboard import check_storyboard, directed_code
from prompts import base_class


def render(tmp_path, code, success=True):
    scene = tmp_path / "section_1.py"
    scene.write_text(code, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "manim", "-ql", "-v", "ERROR", "--disable_caching", str(scene), "Section1Scene"],
        cwd=tmp_path,
        check=False,
        text=True,
        capture_output=True,
        timeout=50,
    )
    if not success:
        assert result.returncode != 0
        return result.stderr
    assert result.returncode == 0, result.stderr[-1200:]
    movie = tmp_path / "media/videos/section_1/480p15/Section1Scene.mp4"
    assert not inspect_motion(movie, generated=True)["findings"]
    return movie


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("self.add(first, second.move_to(first))\n        self.wait(0.4)", "Overlapping text"),
        (
            "self.add(first.scale(0.20), second.scale(0.20))\n"
            "        self.play(first.animate.shift(RIGHT*6), run_time=2/15, rate_func=linear)",
            "Overlapping text",
        ),
        (
            "panel = Rectangle(width=2, height=1, fill_opacity=1).shift(LEFT*4)\n"
            "        self.add(panel, second)\n"
            "        self.play(panel.animate.shift(RIGHT*8), run_time=0.8, rate_func=linear)",
            "Text crosses the edge",
        ),
        (
            "self.add(first, second)\n        self.play(first.animate.shift(RIGHT*6), run_time=0.8)",
            "Overlapping text",
        ),
        ("self.add(first.shift(LEFT*5))\n        self.wait(0.4)", "Clipped text"),
        ("self.play(Create(Line(LEFT*4, RIGHT*4)), run_time=0.4)\n        self.wait(0.4)", "Sparse drawing"),
        (
            "self.add(Rectangle(width=3, height=1, fill_opacity=1), second.shift(RIGHT*1.5))\n        self.wait(0.4)",
            "Text crosses the edge",
        ),
    ],
)
def test_fail_unreadable_custom_scene_without_hanging(tmp_path, action, expected):
    code = f"""from manim import *
{base_class}
class Section1Scene(TeachingScene):
    def construct(self):
        self.setup_layout("Collision test", [])
        first = Text("Foreground", color=self.ink, font_size=28).shift(LEFT*3)
        second = Text("Background", color=self.ink, font_size=28)
        {action}
"""
    assert expected in render(tmp_path, code, success=False)


def test_actual_chart_preserves_sky_and_linear_scale(tmp_path):
    visual = {"kind": "compare", "labels": ["Baseline", "Candidate"], "values": [480, 320], "unit": "ms"}
    section = Section("section_1", "Processing time", [], [], visual)
    code = directed_code(section, "promo")
    movie = render(tmp_path, code)
    cap = cv2.VideoCapture(str(movie))
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, cap.get(cv2.CAP_PROP_FRAME_COUNT) - 3)
        ok, frame = cap.read()
    finally:
        cap.release()
    assert ok
    assert np.max(abs(frame[:8, :8].mean(axis=(0, 1)) - [254, 242, 224])) < 6
    # Both rows must start at the same zero. Check actual encoded pixels, including color conversion.
    spans = []
    for y in (204, 319):
        row = frame[y, 185:665]
        positions = np.where(row[:, 2] < 110)[0]
        spans.append((positions.min(), positions.max() - positions.min() + 1))
    assert abs(spans[0][0] - spans[1][0]) <= 2
    assert spans[1][1] / spans[0][1] == pytest.approx(320 / 480, abs=0.015)


def test_dense_labels_wrap_without_overflow(tmp_path):
    section = Section(
        "section_1",
        "Compare the same request across several unusually long processing stages",
        [],
        [],
        {
            "kind": "route",
            "labels": ["Mobile application", "Regional proxy", "Application server", "Storage database"],
        },
    )
    check_storyboard({"sections": [vars(section)]}, offline=True)
    render(tmp_path, directed_code(section, "explainer"))


@pytest.mark.parametrize(
    "visual",
    [
        {"kind": "compare", "labels": ["A", "B", "C"], "values": [0, 0, 0], "unit": "ms"},
        {"kind": "compare", "labels": ["North", "South", "East", "West"], "values": [3, 0, 1, 6], "unit": "GB"},
        {"kind": "cycle", "labels": ["Collect", "Evaluate", "Deploy"]},
        {"kind": "cycle", "labels": ["Collect", "Train", "Review"]},
        {"kind": "cycle", "labels": ["Collect", "Review", "Train", "Deploy"]},
        {"kind": "trend", "labels": list("ABCDEF"), "values": [0, 17, 2, 13, 6, 12], "unit": "ms"},
        {"kind": "share", "labels": ["First", "Next", "Last"], "values": [25, 50, 25], "unit": "%"},
    ],
)
def test_additional_layouts_in_real_frames(tmp_path, visual):
    section = Section("section_1", "One complete sequence", [], [], visual)
    check_storyboard({"sections": [vars(section)]}, offline=True)
    movie = render(tmp_path, directed_code(section, "explainer"))
    if visual["kind"] == "compare" and not any(visual["values"]):
        assert not dead_air(movie)
    if visual["kind"] != "share":
        return
    cap = cv2.VideoCapture(str(movie))
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, cap.get(cv2.CAP_PROP_FRAME_COUNT) - 3)
        ok, frame = cap.read()
    finally:
        cap.release()
    assert ok
    # Sample the ring clockwise in the encoded frame, including its start angle.
    theta = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    pixels = frame[np.rint(264 - 110 * np.cos(theta)).astype(int), np.rint(218 + 110 * np.sin(theta)).astype(int)]
    palette = np.array([[188, 95, 7], [42, 23, 15], [136, 138, 13]])
    categories = np.linalg.norm(pixels[:, None, :] - palette, axis=2).argmin(axis=1)
    assert list(categories[[45, 135, 225, 315]]) == [0, 1, 1, 2]
    assert np.allclose(np.bincount(categories), [90, 180, 90], atol=3)


@pytest.mark.parametrize(
    ("visual", "layout"),
    [
        ({"kind": "compare", "labels": ["Cold", "Warm", "Cached"], "values": [149, 83, 0], "unit": "ms"}, "tiles"),
        ({"kind": "share", "labels": ["First", "Other", "Zero"], "values": [99.5, 0.5, 0], "unit": "%"}, "mosaic"),
        ({"kind": "squares", "legs": [5, 12]}, "dissection"),
        ({"kind": "route", "labels": ["Phone", "Gateway", "Server"], "payload": "document"}, "relay"),
        ({"kind": "focus", "icon": "phone", "detail": "Open the photo", "payload": "image"}, "inspect"),
        (
            {
                "kind": "scene",
                "events": [
                    {"from": "Gateway", "to": ["Search", "Queue", "Cache", "Database"]},
                    {"focus": "Cache"},
                    {"from": ["Search", "Queue", "Cache", "Database"], "to": "Server"},
                ],
            },
            "flow",
        ),
        (
            {"kind": "scene", "events": [{"from": "Warehouse", "to": ["Shop", "Customer"], "payload": "parcel"}]},
            "relay",
        ),
    ],
)
def test_alternative_layouts_pass_the_real_renderer(tmp_path, visual, layout):
    item = {"id": "section_1", "title": "Worked example", "visual": visual, "composition": {"layout": layout}}
    check_storyboard({"sections": [item]}, offline=True)
    code = directed_code(Section(lecture_lines=[], animations=[], **item), "explainer")
    render(tmp_path, code)


@pytest.mark.parametrize(
    ("technique", "visual"),
    [
        ("journey", {"kind": "route", "labels": ["Warehouse", "Truck", "Shop"], "payload": "parcel"}),
        ("journey", {"kind": "route", "labels": ["Phone", "Server", "Computer"], "payload": "document"}),
        (
            "dispatch",
            {
                "kind": "scene",
                "events": [
                    {"from": "Gateway", "to": ["Search", "Queue", "Cache", "Database"]},
                    {"focus": "Cache"},
                    {"from": ["Search", "Queue", "Cache", "Database"], "to": "Server"},
                ],
            },
        ),
        ("carousel", {"kind": "cycle", "labels": ["Collect", "Review", "Train", "Deploy"]}),
        ("mirror", {"kind": "route", "labels": ["Phone", "Computer"], "payload": "touch", "reverse": True}),
        ("mirror", {"kind": "route", "labels": ["Computer", "Phone"], "payload": "screen"}),
        ("clocks", {"kind": "compare", "labels": ["A", "B", "C"], "values": [0, 50, 100], "unit": "ms"}),
        (
            "difference",
            {"kind": "compare", "labels": ["A", "B", "C"], "values": [52.6, 82.1, 62], "unit": "%"},
        ),
        ("gauge", {"kind": "trend", "labels": ["A", "B", "C", "D"], "values": [120, 0, 0, 82], "unit": "MB"}),
        ("gauge", {"kind": "compare", "labels": ["A", "B", "C"], "values": [55, 71, 66], "unit": "%"}),
        (
            "divide",
            {"kind": "share", "labels": list("ABCDE"), "values": [0, 0, 0.1, 8.95, 90.95], "unit": "%"},
        ),
        ("peel", {"kind": "layers", "labels": ["Interface", "Logic", "Data", "Hardware"]}),
        ("contact", {"kind": "focus", "icon": "phone", "detail": "Tap a photo", "payload": "image"}),
        ("anchor", {"kind": "focus", "icon": "screen", "detail": "The original stays on the computer"}),
        ("memory", {"kind": "focus", "icon": "flash", "detail": "Write to flash memory cells"}),
        ("memory", {"kind": "focus", "icon": "chip", "detail": "Read from cache"}),
        ("memory", {"kind": "focus", "icon": "flash", "detail": "Write to storage, then read the data"}),
        ("pave", {"kind": "squares", "legs": [5, 12]}),
        ("propagate", {"kind": "focus", "icon": "training", "detail": "Update the parameters"}),
        ("propagate", {"kind": "focus", "icon": "inference", "detail": "Apply the learned parameters"}),
        ("attend", {"kind": "focus", "icon": "attention", "detail": "Weigh input positions"}),
    ],
)
def test_actual_choreography(tmp_path, technique, visual):
    item = {
        "id": "section_1",
        "title": "Worked example",
        "visual": visual,
        "composition": {"technique": technique},
    }
    check_storyboard({"sections": [item]}, offline=True)
    code = directed_code(Section(lecture_lines=[], animations=[], **item), "explainer")
    assert "from fvtools" not in code
    video = cv2.VideoCapture(str(render(tmp_path, code)))
    try:
        ok, start = video.read()
        assert ok
        frames = {}
        index = 0
        while True:
            ok, frame = video.read()
            if not ok:
                break
            index += 1
            # A large moving illustration must never enter the reserved heading.
            assert cv2.absdiff(start[:96], frame[:96]).mean() < 2
            if index in (10, 17, 37, 48, 55):
                frames[index] = frame
            final = frame
    finally:
        video.release()
    if technique == "carousel":

        def wheel(frame):
            return frame[105:429, :390]

        # Turn back to the very same mounted objects, without cumulative drift.
        assert cv2.absdiff(wheel(frames[10]), wheel(frames[55])).mean() > 5
        assert cv2.absdiff(wheel(frames[10]), wheel(final)).mean() < 2
    if technique == "clocks":

        def change(x, first, last):
            return cv2.absdiff(
                frames[first][150:320, x - 85 : x + 85], frames[last][150:320, x - 85 : x + 85]
            ).mean()

        # Zero stays put. Halfway through, only the longest timer should still run.
        assert change(180, 17, 48) < 1
        assert change(427, 17, 37) > 2
        assert change(427, 37, 48) < 1
        assert change(674, 37, 48) > 2


def test_summary_stays_visible_while_artwork_moves(tmp_path):
    visual = {"kind": "compare", "labels": ["A", "B", "C"], "values": [0, 50, 100], "unit": "ms"}
    section = Section("section_1", "Elapsed time", ["The first clock stops immediately."], [],
                      visual, {"technique": "clocks"})
    movie = render(tmp_path, directed_code(section, "explainer"))
    cap = cv2.VideoCapture(str(movie))
    try:
        ok, first = cap.read()
        assert ok and first[220:360, :225].std() > 15
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            assert cv2.absdiff(first[:, :225], frame[:, :225]).mean() < 2
    finally:
        cap.release()


def test_stage_checks_real_actor_bounds_at_interior_frames(tmp_path):
    from fvtools.storyboard import local_document

    spec = {
        "kind": "stage",
        "labels": ["Balloon", "Paper plane"],
        "title": "Crossing paths",
        "design": {
            "start": {"Balloon": [20, 50], "Paper plane": [80, 50]},
            "beats": [{"Balloon": [80, 50], "Paper plane": [20, 50], "seconds": 1.4}],
        },
    }
    item = Section(**local_document([spec])["sections"][0], lecture_lines=[], animations=[])
    fixes = []
    code = directed_code(item, "explainer", repairs=fixes)
    assert any(f["issue"] == "crossing" for f in fixes)
    movie = render(tmp_path, code)
    assert inspect_motion(movie, generated=True)["changed_pairs"] > 8

    # Inject a bad interpolation *after* planning. The runtime must also
    # inspect actual Manim geometry between two fully legal endpoints.
    fault = code.replace(
        "drawing.shift([x, y, 0])",
        "drawing.shift([x, y, 0])\n                if .43 < alpha < .58: drawing.move_to(ORIGIN)",
    )
    assert "Overlapping" in render(tmp_path, fault, success=False)


def test_standalone_polygon_changes_shape_and_recolors_at_the_same_time(tmp_path):
    from fvtools.storyboard import local_document

    spec = {
        "kind": "stage",
        "labels": ["Leaf"],
        "title": "Leaf",
        "design": {
            "art": {
                "Leaf": [
                    ["polygon", [[12, 65], [20, 27], [75, 10], [84, 49], [44, 63]], "teal"],
                    ["oval", 51, 40, 29, 15, "mint", -24],
                    ["box", 23, 72, 7, 41, "ink", 29],
                ]
            },
            "beats": [
                {
                    "Leaf": {
                        "parts": [
                            {
                                "part": 1,
                                "vertices": [[21, 62], [35, 18], [83, 13], [82, 51], [48, 66]],
                                "color": "blue",
                            },
                            {"part": 2, "by": [10, 1], "turn": 45},
                        ]
                    },
                    "seconds": 1.3,
                }
            ],
        },
    }
    item = Section(**local_document([spec])["sections"][0], lecture_lines=[], animations=[])
    movie = render(tmp_path, directed_code(item, "explainer"))
    capture = cv2.VideoCapture(str(movie))
    ok, first = capture.read()
    assert ok
    capture.set(cv2.CAP_PROP_POS_FRAMES, capture.get(cv2.CAP_PROP_FRAME_COUNT) - 2)
    ok, last = capture.read()
    capture.release()
    assert ok and np.mean(cv2.absdiff(first, last)) > 0.9


def test_long_identifiers_avoid_actors_and_keep_all_characters(tmp_path):
    from fvtools.storyboard import local_document

    names = ["W" * 32, "Visible", "M" * 32, "Verbose identifier", "WM" * 16, "Status"]
    spec = dict(
        title="Captions",
        kind="stage",
        labels=names,
        design={
            "start": {k: [50, 50] for k in names},
            "beats": [{k: {"to": [10 + i * 15, 50], "turn": 90} for i, k in enumerate(names)}],
        },
    )
    item = Section(**local_document([spec])["sections"][0], lecture_lines=[], animations=[])
    fixes = []
    code = directed_code(item, "explainer", repairs=fixes)
    assert any(f["issue"] == "overlap" for f in fixes)
    assert all(name in code for name in names)
    render(tmp_path, code)


def test_a_faded_part_can_be_revealed_again(tmp_path):
    from fvtools.storyboard import local_document

    art = [["box", 50, 50, 90, 80, "ink"], ["box", 50, 50, 80, 70, "ice"], ["oval", 50, 50, 50, 50, "coral"]]
    spec = dict(
        title="Lens",
        kind="stage",
        labels=["Lens"],
        design={
            "art": {"Lens": art},
            "beats": [{"Lens": {"part": 3, "opacity": v}, "seconds": 1} for v in (0, 1)],
        },
    )
    item = Section(**local_document([spec])["sections"][0], lecture_lines=[], animations=[])
    movie = render(tmp_path, directed_code(item, "explainer"))
    cap = cv2.VideoCapture(str(movie))
    try:

        def sample(frame):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame)
            ok, image = cap.read()
            assert ok
            return image[225:290, 392:458]

        start, hidden, shown = sample(0), sample(19), sample(cap.get(cv2.CAP_PROP_FRAME_COUNT) - 2)
        assert cv2.absdiff(start, hidden).mean() > 30
        assert cv2.absdiff(start, shown).mean() < 5
    finally:
        cap.release()


def test_invisible_action_is_repaired_without_discarding_the_art(tmp_path, monkeypatch):
    from agent import TeachingVideoAgent, RunConfig
    from fvtools.storyboard import local_document

    monkeypatch.setenv("C2V_QUALITY", "ql")
    art = [["box", 50, 50, 90, 80, "ink"], ["box", 50, 50, 80, 70, "ice"], ["oval", 50, 50, 50, 50, "amber"]]
    spec = dict(
        title="Recheck",
        kind="stage",
        labels=["Gear"],
        composition={"design": 1},
        design={"art": {"Gear": art}, "beats": [{"Gear": {"part": 3, "color": "amber"}, "seconds": 1.6}]},
    )
    shot = Section(**local_document([spec])["sections"][0], lecture_lines=[], animations=[])
    job = TeachingVideoAgent(
        0, "Recheck", tmp_path, RunConfig(use_assets=False, directed_only=True, use_feedback=False)
    )
    job.generate_section_code(shot)
    assert job.render_section(shot)
    evidence = job.shot_checks[shot.id]
    assert "FAIL static scene" in evidence["repairs"][0]["reason"]
    assert evidence["repairs"][-1]["issue"] == "static"
    assert not evidence["findings"] and evidence["changed_pairs"] > 5
    assert repr(art) in job.section_codes[shot.id]


def test_slow_color_change_is_not_a_static_scene(tmp_path):
    movie = tmp_path / "gradual.avi"
    writer = cv2.VideoWriter(str(movie), cv2.VideoWriter_fourcc(*"MJPG"), 60, (320, 180))
    try:
        for i in range(180):
            frame = np.full((180, 320, 3), [254, 242, 224], np.uint8)
            frame[65:137, 100:198] = [42, 95, i + 25]
            writer.write(frame)
    finally:
        writer.release()
    evidence = inspect_motion(movie, generated=True)
    assert evidence["frames"] == 180 and not evidence["findings"]
