"""Automatic direction, replay and history isolation for structured shots."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent import RunConfig, Section, TeachingVideoAgent, VideoFeedback
from fvtools.composition import check_composition, compose, linked_groups
from fvtools.motion import FAMILY, TECHNIQUES, model_intent, name_of
from fvtools.planner import plan_from_objects
from fvtools.presentations import board, next_cut, preview_selection, retry_order
from fvtools.storyboard import directed_code, local_document
from utils import eva_video_list, topic_to_safe_name


BRIEF = "加载耗时，首次访问 480 ms，再次访问 320 ms，命中缓存 82 ms。示例数据。"
TIMES = {"kind": "compare", "labels": ["A", "B", "C"], "values": [480, 320, 82], "unit": "ms"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def shot(visual, **changes):
    data = local_document([{"title": "Test", "visual": visual}])["sections"][0]
    return Section(**data, lecture_lines=[], animations=[], **changes)


def actions(plans):
    return [name_of(plan[0].composition) for plan in plans]


def test_same_measurements_different_ways_to_explain_them():
    data = plan_from_objects(BRIEF, [], "explainer")["sections"][0]
    assert data["visual"] == {**TIMES, "labels": ["首次访问", "再次访问", "命中缓存"], "illustrative": True}
    original = Section(**data, animations=[])
    plans, _ = compose([original], "explainer", brief=BRIEF, rotate=True)
    assert actions(plans) == ["clocks", "columns", "difference", "gauge"]
    for plan in plans:
        assert plan[0].visual == original.visual and original.composition is None
        replay = local_document(json.loads(json.dumps(board("explainer", plan))))
        saved = Section(**replay["sections"][0])
        assert compose([saved], "promo", seed=3, rotate=True)[0] == [plan]
        assert directed_code(plan[0], "explainer") == directed_code(saved, "explainer")
    assert actions(compose([original], "explainer", brief=BRIEF + "突出差距。")[0]) == ["difference"]


@pytest.mark.parametrize(
    "cue, expected",
    [
        ("duration", "clocks"),
        ("差距", "difference"),
        ("change", "gauge"),
        ({"technique": "clocks"}, "clocks"),
        ("not-a-method", "clocks"),
    ],
)
def test_model_can_influence_how_but_cannot_change_the_numbers(tmp_path, cue, expected):
    prompts = []

    def ask(prompt, max_tokens):
        prompts.append(prompt)
        return json.dumps([{"title": "访问", "objects": ["首次访问", "再次访问"], "intent": cue}]), {}

    job = TeachingVideoAgent(0, BRIEF, tmp_path, RunConfig(api=ask, plan_only=True, use_assets=False))
    result = read(Path(job.GENERATE_VIDEO()))["sections"][0]
    assert len(prompts) == 1 and "intent" in prompts[0]
    assert name_of(result["composition"]) == expected
    assert result["visual"]["values"] == TIMES["values"]
    assert not (job.output_dir / "last_cut.json").exists()
    assert model_intent({"action": "同时发送"}) == "parallel"


@pytest.mark.parametrize(
    "visual, incompatible",
    [
        (dict(TIMES, unit="MB"), "clocks"),
        (dict(TIMES, values=[0, 0, 0]), "gauge"),
        (dict(TIMES, values=[0, 0, 0]), "clocks"),
        (dict(TIMES, values=[7, 7, 7]), "difference"),
        (dict(TIMES, values=[0, 5, 7]), "difference"),
        ({"kind": "squares", "legs": [2, 3]}, "pave"),
        ({"kind": "squares", "legs": [1.5, 2]}, "pave"),
        ({"kind": "focus", "icon": "chip", "detail": "缓存未命中"}, "memory"),
        ({"kind": "focus", "icon": "attention", "detail": "Longer sequences create more pairs"}, "attend"),
        ({"kind": "focus", "icon": "phone", "detail": "关闭照片", "payload": "image"}, "contact"),
        ({"kind": "scene", "events": [{"from": "A", "to": ["B", "C"]}]}, "journey"),
        ({"kind": "scene", "events": [{"from": "A", "to": "B"}, {"from": "C", "to": "D"}]}, "journey"),
        (TIMES, "../other"),
        (TIMES, ["clocks"]),
    ],
)
def test_malformed_or_inapplicable_motion_is_rejected_before_render(visual, incompatible):
    item = shot(visual)
    with pytest.raises(ValueError, match="Incompatible"):
        check_composition({"technique": incompatible}, item.visual)
    with pytest.raises(ValueError, match="Remove the layout"):
        check_composition({"layout": "columns", "technique": "clocks"}, TIMES)


def test_distinct_actions_first_even_with_repeated_strong_preferences():
    path = shot(
        {"kind": "route", "labels": ["A", "B", "C"]}, intent="overview", composition={"emphasis": "overview"}
    )
    plans, _ = compose([path], "explainer", brief="Overview", rotate=True)
    names = actions(plans)
    assert names[0] == "track"
    assert {FAMILY.get(n, n) for n in names} == {"map", "journey", "dispatch", "relay"}
    assert len(names) == 4
    pinned = replace(path, composition={"layout": "weave", "reveal": "together"})
    assert compose([pinned], "explainer", rotate=True)[0] == [[pinned]]


def test_training_and_inference_stay_comparable_across_cuts():
    train = shot({"kind": "focus", "icon": "training", "detail": "Update weights"})
    infer = replace(shot({"kind": "focus", "icon": "inference", "detail": "Use weights"}), id="section_2")
    plans, _ = compose([train, infer], "explainer", rotate=True)
    assert actions(plans)[0] == "propagate"
    assert len(plans) == 3
    assert all(a.composition == b.composition for a, b in plans)
    assert linked_groups([replace(train, composition={"layout": "hero"}), infer]) == [[0], [1]]


def test_only_successful_runs_advance_and_preview_promotes_to_hd(tmp_path, monkeypatch):
    calls = []

    def run(quality="ql", success=True, **settings):
        monkeypatch.setenv("C2V_QUALITY", quality)
        job = TeachingVideoAgent(0, BRIEF, tmp_path, RunConfig(local_brief=True, **settings))

        def render():
            calls.append((name_of(job.sections[0].composition), job.output_dir))
            return success

        monkeypatch.setattr(job, "_render_take", render)
        job.GENERATE_VIDEO()
        return job.output_dir

    parent = run(plan_only=True)
    record = parent / "last_cut.json"
    assert not calls and not record.exists()
    run()
    assert calls[-1] == ("clocks", parent)
    run(success=False)
    assert read(record)["index"] == 0
    run()
    assert calls[-1] == ("columns", parent / "variations" / "auto-2")
    run(quality="qh")
    assert calls[-2] == calls[-1]
    run(quality="qh", seed=0)
    assert calls[-1] == ("clocks", parent / "variations" / "seed-0")
    run(quality="qh")
    run(quality="qh")
    run(quality="qh")
    assert [name for name, _ in calls[-3:]] == ["difference", "gauge", "clocks"]
    assert read(record)["count"] == 4


def test_history_rejects_stale_changed_or_corrupt_input(tmp_path):
    first = shot(TIMES)
    history = tmp_path / "last_cut.json"

    def next_for(item):
        return next_cut(history, [item], "explainer", "ql", 4)

    history.write_text("{")
    state = next_for(first)
    history.write_text(json.dumps(state))
    assert next_for(first)["index"] == 1
    assert next_for(shot(dict(TIMES, values=[12, 11, 10])))["index"] == 0
    history.write_text(json.dumps({**state, "index": -1}))
    assert next_for(first)["index"] == 0
    plans, options = compose([first], "explainer")
    assert preview_selection(plans[0], options, ["unknown"]) == plans[0]
    assert preview_selection(plans[0], options, ["bars"])[0].composition == {"layout": "bars"}


def test_batch_list_reports_latest_completed_movie(tmp_path):
    job = TeachingVideoAgent(0, BRIEF, tmp_path, RunConfig(local_brief=True))
    parent = job.output_dir
    suffix = topic_to_safe_name(BRIEF) + ".mp4"
    (parent / suffix).touch()
    latest = parent / "variations" / "auto-2"
    latest.mkdir(parents=True)
    (latest / suffix).touch()
    (parent / "last_cut.json").write_text(json.dumps({"quality": "qh", "index": 1, "source": "key"}))
    for key, folder in [("other", parent), ("key", latest)]:
        (latest / "review.json").write_text(json.dumps({"verdict": "PASS", "cut_source": key}))
        assert Path(eva_video_list([BRIEF], tmp_path)[0]["path"]) == folder / suffix


def test_failed_drawing_prefers_unseen_actions_and_hd_replays_the_success(tmp_path):
    item = shot(TIMES)
    plans, options = compose([item], "explainer", rotate=True)
    history = tmp_path / "last_cut.json"
    first = next_cut(history, [item], "explainer", "ql", len(plans))
    history.write_text(json.dumps({**first, "choices": ["clocks"]}))
    second = next_cut(history, [item], "explainer", "ql", len(plans))
    order = retry_order(plans[1][0], options, second, 0)
    assert order[:3] == ["columns", "difference", "gauge"]
    # The second drawing failed and the third was used instead.
    history.write_text(json.dumps({**second, "choices": ["difference"]}))
    export = next_cut(history, [item], "explainer", "qh", len(plans))
    hd = preview_selection(plans[1], options, export["choices"])
    assert retry_order(hd[0], options, export, 0)[0] == "difference"
    third = next_cut(history, [item], "explainer", "ql", len(plans))
    assert retry_order(plans[2][0], options, third, 0)[:2] == ["columns", "gauge"]


def test_all_techniques_have_picker_labels():
    html = (ROOT / "src/fvtools/comparison.html").read_text()
    for name in TECHNIQUES:
        assert name + ":t(" in html


def test_worker_feedback_cannot_change_one_automatic_cut(tmp_path, monkeypatch):
    job = TeachingVideoAgent(0, BRIEF, tmp_path, RunConfig(use_feedback=True, use_assets=False))
    job.cut_source = "same-plan"
    item = shot(TIMES, composition={"technique": "clocks"})

    def render(worker, sid, **kwargs):
        worker.section_videos[sid] = "clip.mp4"
        return True

    def critique(worker, section, path, round_number):
        return VideoFeedback(section.id, path, True, ["Shorten this title"])

    monkeypatch.setattr(TeachingVideoAgent, "debug_and_fix_code", render)
    monkeypatch.setattr(TeachingVideoAgent, "get_mllm_feedback", critique)
    monkeypatch.setattr(
        TeachingVideoAgent, "optimize_with_feedback", lambda *args: pytest.fail("edited facts")
    )
    _, ok, _, reviews, reviewed, _ = job.render_section_worker(
        (item, type(job), job.get_serializable_state())
    )
    assert ok and reviews[item.id] == "needs_review" and reviewed == item
