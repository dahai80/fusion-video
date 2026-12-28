import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import agent
import gpt_request
from fvtools.review import inspect_motion
from fvtools.storyboard import check_outline, check_storyboard, directed_code
from prompts import (
    get_prompt1_outline,
    get_prompt2_storyboard,
    get_prompt3_code,
    get_prompt4_layout_feedback,
)
from prompts.direction import requested_count, treatment
from utils import topic_to_safe_name


@pytest.fixture()
def route():
    return {
        "id": "section_1",
        "title": "A photo is cached",
        "lecture_lines": ["Load the photo."],
        "animations": ["The photo travels."],
        "visual": {"kind": "route", "labels": ["Disk", "Memory"], "payload": "image"},
    }


def make_agent(tmp_path, **kwargs):
    return agent.TeachingVideoAgent(
        0, "A photo is cached", tmp_path, agent.RunConfig(use_assets=False, use_feedback=False, **kwargs)
    )


def test_same_direction_from_planning_to_critique(monkeypatch, route):
    monkeypatch.delenv("C2V_STYLE", raising=False)
    assert treatment("一条手机端宣传片") == treatment("product launch video") == "promo"
    assert treatment("How a cache works") == "explainer"
    monkeypatch.setenv("C2V_STYLE", "promo")
    section = agent.Section(**route)
    for prompt in (
        get_prompt1_outline("topic"),
        get_prompt2_storyboard({}),
        get_prompt3_code("", section, ""),
        get_prompt4_layout_feedback(section, ""),
    ):
        assert "Promo." in prompt
        assert "right side only" not in prompt
        assert "#000000" not in prompt
    monkeypatch.setenv("C2V_STYLE", "wrong")
    with pytest.raises(ValueError):
        treatment()


@pytest.mark.parametrize(
    ("brief", "count"),
    [
        ("两个小节", 2),
        ("三镜头", 3),
        ("two-shot video", 2),
        ("10 sections", 10),
        ("一小节", 1),
        ("480 ms", None),
    ],
)
def test_count(brief, count):
    assert requested_count(brief) == count


def test_paths_distinguish_topics_and_treatments(tmp_path):
    assert topic_to_safe_name("缓存命中") != topic_to_safe_name("内存容量")
    assert topic_to_safe_name("!!!") != topic_to_safe_name("???")
    assert len(topic_to_safe_name("算法" * 100).encode()) < 180
    assert topic_to_safe_name("A short test") == "A_short_test"
    assert make_agent(tmp_path, style="promo").output_dir != make_agent(tmp_path, style="explainer").output_dir


def test_reject_bad_ids_and_bad_cached_plan(route):
    with pytest.raises(ValueError, match="exactly 2"):
        check_outline({"sections": [route]}, "two shots")
    for invalid in ("../../tmp", "section_2", "section_01"):
        with pytest.raises(ValueError, match="section_1"):
            check_storyboard({"sections": [dict(route, id=invalid)]})
    with pytest.raises(ValueError, match="repeat"):
        check_storyboard({"sections": [route, dict(route, id="section_2")]})
    with pytest.raises(ValueError, match="Offline"):
        check_storyboard({"sections": [dict(route, visual={"kind": "custom"})]}, offline=True)


def test_numeric_evidence_and_units(route):
    visual = {"kind": "compare", "labels": ["Raw", "Packed"], "unit": "MB", "values": [1.5, 0.6]}
    doc = {"sections": [dict(route, visual=visual)]}
    brief = "Example data: 1.5 MB vs 0.6 MB"
    check_storyboard(doc, brief=brief)
    assert visual["illustrative"]
    for bad in ([True, 0.6], [2, 3], [float("nan"), 0], [1.5, -0.6], [1]):
        visual["values"] = bad
        with pytest.raises(ValueError):
            check_storyboard(doc, brief=brief)
    visual.update(values=[1.5, 0.6], unit="GB")
    with pytest.raises(ValueError, match="units"):
        check_storyboard(doc, brief=brief)


def test_repair_invalid_plan_before_writing(tmp_path, route):
    replies = iter([{"sections": [dict(route, id="section_12")]}, {"sections": [route]}])
    prompts = []

    def api(prompt, **_):
        prompts.append(prompt)
        return json.dumps(next(replies)), {}

    engine = make_agent(tmp_path, api=api)
    engine.outline = agent.TeachingOutline("test", "readers", [route])
    assert engine.generate_storyboard()[0].visual == route["visual"]
    assert "Expected ID section_1" in prompts[-1]
    assert json.loads((engine.output_dir / "storyboard.json").read_text())["sections"] == [route]


def test_standalone_code_and_no_model_access(tmp_path, route):
    def fail(*_args, **_kwargs):
        pytest.fail("Unexpected model call")

    engine = make_agent(tmp_path, api=fail)
    route["title"] = 'A "quoted" photo'
    section = agent.Section(**route)
    code = engine.generate_section_code(section)
    assert code == directed_code(section, engine.style)
    assert "self.route(" in code
    compile(code, "section_1.py", "exec")
    assert directed_code(agent.Section("section_1", "Custom", [], ["Custom"]), "promo") is None


def test_reject_incomplete_storyboard_and_merge_in_script_order(tmp_path, route, monkeypatch):
    engine = make_agent(tmp_path)
    engine.sections = [agent.Section(**dict(route, id=f"section_{i}")) for i in range(1, 12)]
    for section in reversed(engine.sections[1:]):
        path = engine.output_dir / (section.id + ".mp4")
        path.touch()
        engine.section_videos[section.id] = str(path)
    with pytest.raises(ValueError, match="section_1"):
        engine.merge_videos()
    first = engine.output_dir / "section_1.mp4"
    first.touch()
    engine.section_videos["section_1"] = str(first)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0))
    engine.merge_videos()
    assert (engine.output_dir / "video_list.txt").read_text().splitlines() == [
        f"file 'section_{i}.mp4'" for i in range(1, 12)
    ]


@pytest.mark.parametrize("source", ["color=c=white", "color=c=black", "smptebars"])
def test_reject_blank_or_static_movie(tmp_path, source):
    path = tmp_path / "stuck.mp4"
    sep = ":" if "=" in source else "="
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"{source}{sep}size=320x180:duration=2.5:rate=15",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
    )
    assert any(f.startswith("FAIL") for f in inspect_motion(path)["findings"])


def test_critic_samples_video_without_obsolete_grid(tmp_path, monkeypatch):
    path = tmp_path / "test.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:duration=1:rate=15", str(path)],
        check=True,
    )
    payload = {}

    def create(**kwargs):
        payload.update(kwargs)
        return "response"

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(gpt_request, "OpenAI", lambda **_: client)
    assert gpt_request.request_glm_video_img("review", str(path)) == "response"
    parts = payload["messages"][0]["content"]
    assert len([p for p in parts if p["type"] == "image_url"]) == 5
    assert len([p for p in parts if p.get("text", "").startswith("Frame at")]) == 5


def test_keep_measurements_grounded_in_the_right_units(route):
    visual = {"kind": "compare", "labels": ["A", "B"], "unit": "ms", "values": [480, 320]}
    doc = {"sections": [dict(route, visual=visual)]}
    check_storyboard(doc, brief="Compare 480 and 320 ms")
    check_storyboard(doc, brief="比较 480 毫秒和 320 毫秒")
    assert visual["unit"] == "毫秒"
    for brief in ("480 ms vs 320 GB", "480 ms and 320 frames", "480 ms vs −320 ms"):
        with pytest.raises(ValueError):
            check_storyboard(doc, brief=brief)
    visual["unit"] = ""
    with pytest.raises(ValueError, match="units"):
        check_storyboard(doc, brief="480 ms vs 320 ms")


def test_minimal_outline_does_not_need_model_code_or_coordinates(tmp_path):
    brief = "Show one scene comparing latency. Serial 240 ms versus Parallel 120 ms."
    response = [{"title": "Latency", "objects": ["Serial", "Parallel"], "action": "Both took 1 ms."}]
    calls = []

    def api(prompt, **_):
        calls.append(prompt)
        return "Here is my draft:\n" + json.dumps(response), {}

    job = agent.TeachingVideoAgent(0, brief, tmp_path, agent.RunConfig(api=api, use_assets=False, use_feedback=False))
    job.generate_outline()
    section = job.generate_storyboard()[0]
    assert section.visual["kind"] == "compare"
    assert section.visual["values"] == [240, 120]
    assert "Both took 1 ms" not in job.generate_section_code(section)
    assert len(calls) == 1


def test_reverse_legs_keep_station_positions(route):
    def leg(i, labels):
        return dict(route, id=f"section_{i}", visual={"kind": "route", "labels": labels})

    endpoints = ["Client", "Server"]
    legs = [leg(1, endpoints), leg(2, endpoints[::-1]), leg(3, endpoints)]
    check_storyboard({"sections": legs})
    assert [s["visual"].get("reverse", False) for s in legs] == [False, True, False]


def test_critic_cannot_edit_measurements_or_switch_devices(route):
    from fvtools.storyboard import apply_copy_edit

    section = agent.Section(**route)
    assert apply_copy_edit(section, {"title": "Cached photo"}).title == "Cached photo"
    for edit in (
        {"title": "Photo in 200 ms"},
        {"labels": ["Memory", "Disk"]},
        {"labels": ["Phone", "Disk"]},
        {"values": [1, 2]},
        {"payload": "data"},
        {"labels": ["Disk"]},
    ):
        with pytest.raises(ValueError):
            apply_copy_edit(section, edit)
    assert section.visual["labels"] == ["Disk", "Memory"]


def test_failed_revision_restores_source_and_video(tmp_path, route, monkeypatch):
    engine = make_agent(tmp_path, api=lambda *a, **k: ('{"title":"From disk to memory"}', {}))
    section = agent.Section(**route)
    original = engine.generate_section_code(section)
    video = engine.output_dir / "good.mp4"
    video.write_bytes(b"good")
    engine.section_videos[section.id] = str(video)

    def fail(*args, **kwargs):
        video.write_bytes(b"failed")
        return False

    monkeypatch.setattr(engine, "debug_and_fix_code", fail)
    feedback = agent.VideoFeedback(section.id, str(video), True, ["Shorten the title"])
    assert not engine.optimize_with_feedback(section, feedback)
    assert video.read_bytes() == b"good"
    assert (engine.output_dir / "section_1.py").read_text() == original
    assert section.title == route["title"]


def test_stat_text_keeps_decimal_places_and_unit():
    from fvtools.canvas_scene import stat_text

    assert stat_text("12.50%", 0.5) == "6.25%"
    assert stat_text("-1.20 ms", 0.5) == "-0.60 ms"
    for full in ("12.50%", "9", "1.20 GB", "2×", "N/A", "0.25 秒"):
        assert stat_text(full, 1) == full
    assert stat_text("N/A", 0.5) == "N/A"


def test_examples_are_renderable_without_credentials(tmp_path, monkeypatch):
    from fvtools.storyboard import local_document

    for name in ("CLAUDE_API_KEY", "GLM_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    for path in sorted((ROOT / "examples").glob("*.json")):
        board = local_document(json.loads(path.read_text()))
        cfg = agent.RunConfig(
            storyboard_path=str(path), style=board.get("style"), api=lambda: pytest.fail("model access")
        )
        job = agent.TeachingVideoAgent(0, path.stem, tmp_path, cfg)
        assert not job.API and not job.use_assets and not job.use_feedback
        job.load_sections(board)
        for section in job.sections:
            code = job.generate_section_code(section)
            assert "#e0f2fe" in code
            compile(code, section.id, "exec")


def test_final_uses_numeric_order_and_rejects_holes(tmp_path):
    from fvtools.final import section_ids

    expected = [f"section_{i}" for i in range(1, 13)]
    for name in reversed(expected):
        (tmp_path / f"{name}.py").touch()
    assert section_ids(tmp_path) == expected
    (tmp_path / "section_7.py").unlink()
    with pytest.raises(ValueError, match="consecutive"):
        section_ids(tmp_path)


def test_detect_freeze_to_last_frame(tmp_path):
    from fvtools.review import dead_air

    path = tmp_path / "frozen.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "smptebars=size=256x144:duration=4:rate=15", str(path)],
        check=True,
    )
    assert dead_air(path) == [(0.0, 4.0)]


def test_generated_qa_catches_moving_bare_lines(tmp_path):
    import cv2
    import numpy as np

    path = tmp_path / "bare.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 15, (640, 360))
    for x in range(60):
        frame = np.full((360, 640, 3), (254, 242, 224), dtype=np.uint8)
        cv2.line(frame, (40, 120 + x), (585, 245 - x), (42, 23, 15), 3)
        cv2.line(frame, (40, 210 - x), (585, 120 + x), (42, 23, 15), 3)
        writer.write(frame)
    writer.release()
    metrics = inspect_motion(path, generated=True)
    assert metrics["changed_pairs"] > 10
    assert any("sparse drawing" in f for f in metrics["findings"])
    assert not metrics["off_palette_frames"]


def test_directed_only_never_falls_through_to_custom_or_cached_code(tmp_path, route):
    custom = dict(route, visual={"kind": "custom"})
    calls = []

    def api(prompt, **_):
        calls.append(prompt)
        return json.dumps({"sections": [custom if len(calls) == 1 else route]}), {}

    engine = make_agent(tmp_path, api=api, directed_only=True)
    engine.outline = agent.TeachingOutline("test", "readers", [route])
    assert engine.generate_storyboard()[0].visual["kind"] == "route"
    assert len(calls) == 2 and "Never use custom" in calls[0]
    with pytest.raises(ValueError, match="directed-only"):
        engine.load_sections({"sections": [custom]})
    code = engine.output_dir / "section_1.py"
    code.write_text("raise RuntimeError('stale code')")
    with pytest.raises(ValueError, match="disabled"):
        engine.generate_section_code(agent.Section(**custom))
    assert len(calls) == 2


def test_weak_model_cannot_swap_named_measurements_or_scramble_periods(route):
    visual = {"kind": "trend", "labels": ["Jan", "Feb", "Mar"], "unit": "ms", "values": [30, 20, 10]}
    doc = {"sections": [dict(route, visual=visual)]}
    brief = "Trend: Jan 10 ms, Feb 20 ms, Mar 30 ms."
    with pytest.raises(ValueError, match="paired"):
        check_storyboard(doc, brief=brief)
    visual["labels"] = ["Mar", "Feb", "Jan"]
    with pytest.raises(ValueError, match="order"):
        check_storyboard(doc, brief=brief)


def test_weak_response_without_objects_recovers_explicit_visual(tmp_path):
    def api(prompt, **_):
        return '[{"title": "This title is unrelated"}]', {}

    job = agent.TeachingVideoAgent(
        0, "Compare latency. A 40 ms vs B 32 ms.", tmp_path, agent.RunConfig(api=api, use_assets=False)
    )
    job.generate_outline()
    shot = job.generate_storyboard()[0]
    assert shot.visual["kind"] == "compare"
    assert shot.visual["values"] == [40, 32]
