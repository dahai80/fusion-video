import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent import RunConfig, Section, TeachingVideoAgent
from fvtools.composition import compose, layout_options, linked_groups
from fvtools.motion import name_of
from fvtools.events import actors, normalize_scene
from fvtools.planner import plan_from_objects
from fvtools.presentations import plan_catalog, publish_comparison
from fvtools.storyboard import directed_code, local_document
from prompts.graph import connection, crosses_box, diagram_slots


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def shots(data):
    return [
        Section(s["id"], s["title"], [], [], s["visual"], s.get("composition"))
        for s in local_document(data)["sections"]
    ]


def presentations(plan):
    return tuple(name_of(s.composition) for s in plan)


def test_plan_once_choose_three_distinct_views_per_shot_and_replay():
    original = shots(read(ROOT / "examples/compositions.json"))
    before = json.dumps([vars(s) for s in original])
    plans, choices = compose(original, "explainer", 3)
    assert len(plans) == 3
    assert presentations(plans[0]) == ("dispatch", "clocks", "closeup")
    assert choices["section_1"][0]["technique"] == "dispatch"
    assert choices["section_1"][1]["reasons"] == ["make parallel branches legible"]
    for i, group in enumerate(zip(*plans)):
        assert len({name_of(s.composition) for s in group}) == 3
        assert all(s.visual == original[i].visual for s in group)
        for section in group:
            code = directed_code(section, "explainer")
            compile(code, section.id, "exec")
            assert "from fvtools" not in code
    assert before == json.dumps([vars(s) for s in original])
    for take, plan in zip(plan_catalog(plans, choices, "explainer", 0)["takes"], plans):
        replay, _ = compose(shots(take), "explainer", seed=22)
        assert presentations(replay[0]) == presentations(plan)


def test_plan_ranks_the_whole_sequence_and_accepts_direction():
    first = {"title": "Latency", "kind": "compare", "labels": ["A", "B"], "unit": "ms", "values": [14, 8]}
    second = dict(first, title="Memory", unit="MB", values=[6, 3])
    items = shots([first, second])
    plans, _ = compose(items, "explainer", 9)
    assert len({presentations(plan) for plan in plans}) == 9
    assert len(set(presentations(plans[0]))) == 2
    for seed in (0, 1, 72):
        assert compose(items, "promo", 3, seed) == compose(items, "promo", 3, seed)
    assert len({presentations(compose(items, "promo", seed=i)[0][0]) for i in range(9)}) == 9
    pinned = replace(items[0], composition={"layout": "columns"})
    assert presentations(compose([pinned], "promo", seed=88)[0][0]) == ("columns",)
    with pytest.raises(ValueError, match="Only 1 distinct"):
        compose([pinned], "explainer", 2)


@pytest.mark.parametrize(
    ("visual", "winner"),
    [
        ({"kind": "compare", "labels": ["Left", "Right"], "values": [2, 1]}, "bars"),
        ({"kind": "compare", "labels": ["A very long name on the left", "Right"], "values": [2, 1]}, "tiles"),
        ({"kind": "trend", "labels": ["Mon", "Tue", "Wed"], "values": [2, 0, 1]}, "area"),
        ({"kind": "share", "labels": ["A", "B"], "values": [98, 2], "unit": "%"}, "ribbon"),
        ({"kind": "focus", "icon": "phone", "detail": "Tap the photo", "payload": "image"}, "inspect"),
        ({"kind": "route", "labels": ["Disk", "Cache"], "payload": "image"}, "relay"),
        ({"kind": "squares", "legs": [1, 40]}, "balance"),
        ({"kind": "layers", "labels": ["API", "Gateway", "Server"]}, "stack"),
        ({"kind": "cycle", "labels": ["Collect", "Review", "Train"]}, "loop"),
    ],
)
def test_content_ranks_compatible_geometries(visual, winner):
    item = shots([{"title": "Subject", **visual}])
    plans, _ = compose(item, "explainer", 3)
    # An animation may outrank every layout. Retain the geometry ranking
    # separately, including the fallback for very long names.
    geometries = layout_options(item[0], "explainer")
    assert max(geometries, key=lambda o: o["score"])["layout"] == winner
    assert len(geometries) == 3
    assert len({presentations(plan) for plan in plans}) == 3


def test_shared_zero_never_becomes_a_positive_area():
    items = shots([{"title": "Latency", "kind": "compare", "labels": ["A", "B"], "values": [0, 0]}])
    plan, _ = compose(items, "explainer")
    assert presentations(plan[0]) == ("zero",)
    with pytest.raises(ValueError, match="Only 1 distinct"):
        compose(items, "explainer", 3)


def test_round_trip_paired_in_all_takes():
    items = shots(read(ROOT / "examples/remote-promo.json"))
    plans, _ = compose(items, "promo", 3)
    assert linked_groups(plans[0]) == [[0], [1, 2], [3]]
    for plan in plans:
        assert plan[1].composition == plan[2].composition
        assert plan[2].visual["reverse"] is True
    assert len({presentations(p)[1] for p in plans}) == 3
    items[1].composition = {"layout": "track"}
    items[2].composition = {"layout": "relay"}
    with pytest.raises(ValueError, match="return"):
        compose(items, "promo")


@pytest.mark.parametrize(
    "hint",
    [
        {"layout": "columns"},
        {"layout": "flow", "reveal": "x"},
        {"x": 400},
        {"layout": "relay", "reveal": "progressive"},
        {"emphasis": "copy"},
        ["auto"],
    ],
)
def test_reject_incompatible_geometry_hints(hint):
    with pytest.raises(ValueError):
        shots([{"title": "Transfer", "kind": "route", "labels": ["A", "B"], "composition": hint}])


def test_grounded_branch_wins_over_an_incomplete_model_answer():
    brief = "网关把请求同时发给搜索和数据库，再把结果汇总到服务器。"
    beats = [
        {"title": "发送请求", "objects": ["网关", "请求"]},
        {"title": "汇总结果", "objects": ["数据库", "服务器"]},
    ]
    items = shots(plan_from_objects(brief, beats, "explainer"))
    assert len(items) == 1
    a, b = items[0].visual["events"]
    assert a["from"] == ["网关"] and a["to"] == b["from"] == ["搜索", "数据库"] and b["to"] == ["服务器"]


def test_model_can_choreograph_unfamiliar_named_actors():
    brief = "一镜头。书房收到稿件后分头交给校对和编辑。"
    beat = {
        "title": "分头处理",
        "events": [{"from": "书房", "to": ["校对", "编辑"]}, {"focus": "编辑"}],
        "composition": {"emphasis": "sequence"},
    }
    item = plan_from_objects(brief, [beat], "explainer")["sections"][0]
    assert item["visual"]["kind"] == "scene"
    assert item["composition"] == {"emphasis": "sequence"}
    with pytest.raises(ValueError, match="Copy scene participants"):
        plan_from_objects(brief, [dict(beat, events=[{"from": "书房", "to": "代理"}])], "explainer")


@pytest.mark.parametrize(
    ("brief", "participants"),
    [
        ("Phone -> Gateway -> [Search, Database] -> Server", ["Phone", "Gateway", "Search", "Database", "Server"]),
        ("网关同时发给搜索和数据库。", ["网关", "搜索", "数据库"]),
        (
            "Gateway sends a request to cache and database in parallel, then results merge at server.",
            ["Gateway", "cache", "database", "server"],
        ),
        ("A -> B; A -> C; B -> D", ["A", "B", "C", "D"]),
        ("A → B → C → D → E → F → G → H", list("ABCDEFGH")),
    ],
)
def test_event_grammar(brief, participants):
    item = shots(plan_from_objects(brief, [], "explainer"))[0]
    assert item.visual["kind"] == "scene"
    assert actors(item.visual["events"]) == participants
    assert normalize_scene(item.visual) == item.visual


@pytest.mark.parametrize(
    "events",
    [
        [],
        [{"from": "A", "to": "A"}],
        [{"from": "A", "to": []}],
        [{"from": "A", "to": ["B", "B"]}],
        [{"from": ["A", "B"], "to": ["C", "D"]}],
        [{"from": "A", "to": "B", "payload": "file.png"}],
        [{"from": "A", "to": "B", "position": [1, 2]}],
        [{"focus": "A", "to": "B"}],
        [{"from": "A", "to": "B"}] * 13,
        [{"from": str(i), "to": str(i + 1)} for i in range(8)],
    ],
)
def test_invalid_graphs_fail_before_render(events):
    with pytest.raises(ValueError):
        normalize_scene({"events": events})


def test_dense_flow_paths_avoid_station_and_label_bounds():
    names = list("ABCDEFGH")
    events = [
        {"from": ["A"], "to": ["B"]},
        {"from": ["B"], "to": names[2:6]},
        {"from": names[2:6], "to": ["G"]},
        {"from": ["G"], "to": ["H"]},
        {"from": ["H"], "to": ["A"]},
    ]
    for layout in ("flow", "weave"):
        slots = diagram_slots(names, events, layout, False)
        boxes, obstacles = {}, []
        for name, (x, y, size, ty, width) in slots.items():
            r = size / 2 + 0.20
            boxes[name] = (x - r, y - r, x + r, y + r)
            obstacles.extend([boxes[name], (x - width / 2 - 0.20, ty - 0.515, x + width / 2 + 0.2, ty + 0.515)])
        for e in events:
            for a in e["from"]:
                for b in e["to"]:
                    path = connection(boxes[a], boxes[b], obstacles)
                    assert len(path) > 1
                    assert not any(crosses_box(p, q, box) for p, q in zip(path, path[1:]) for box in obstacles)


def test_separate_actions_keep_their_own_material():
    for brief, expected in [
        ("网关 → [搜索、数据库] → 服务器；对比耗时，甲 20 ms，乙 14 ms。", ["scene", "compare"]),
        ("对比耗时，甲 20 ms，乙 14 ms；网关 → [搜索、数据库] → 服务器。", ["compare", "scene"]),
    ]:
        assert [s.visual["kind"] for s in shots(plan_from_objects(brief, [], "explainer"))] == expected
    plan = plan_from_objects(
        "用两镜头。手机 → 网关 → [搜索、数据库] → 服务器。然后在手机上打开照片。", [], "explainer"
    )
    route, focus = shots(plan)
    assert route.visual["events"][0]["payload"] == "data"
    assert focus.visual["payload"] == "image"
    plan = plan_from_objects("包裹从仓库经配送车送到门店。", [], "explainer")
    assert plan["sections"][0]["visual"] == {
        "kind": "route",
        "labels": ["仓库", "配送车", "门店"],
        "payload": "parcel",
    }
    plan = plan_from_objects("文档从手机经过网关传到服务器。", [], "explainer")
    assert plan["sections"][0]["visual"]["payload"] == "document"
    with pytest.raises(ValueError, match="no parcel"):
        normalize_scene({"events": [{"from": "A", "to": "B", "payload": "parcel"}]}, brief="A sends data to B.")


def test_plan_only_fans_out_one_model_call_and_keeps_a_seeded_selection(tmp_path):
    calls = []

    def ask(prompt, max_tokens):
        calls.append(prompt)
        return '[{"title":"Split","objects":["Gateway","Server"]}]', {}

    job = TeachingVideoAgent(
        0,
        "Gateway -> [Search, Database] -> Server",
        tmp_path,
        RunConfig(api=ask, use_assets=False, variations=3, plan_only=True),
    )
    result = Path(job.GENERATE_VIDEO())
    assert len(calls) == 1 and job.directed_only
    assert result.name == "plans.json"
    assert not list(tmp_path.rglob("*.mp4"))
    catalog = read(result)
    for take in catalog["takes"]:
        data = read(result.parent / take["storyboard"])
        assert data["sections"] == take["sections"]
        local_document(data)
    original = job.output_dir
    second = TeachingVideoAgent(
        0, job.learning_topic, tmp_path, RunConfig(api=ask, use_assets=False, seed=1, plan_only=True)
    )
    selected = Path(second.GENERATE_VIDEO())
    assert selected.parent == original / "variations" / "seed-1"
    assert read(selected)["sections"][0]["composition"] != catalog["takes"][0]["sections"][0]["composition"]
    assert len(calls) == 1


def test_multitake_never_executes_cached_python(tmp_path):
    cfg = RunConfig(api=lambda *a: pytest.fail("unexpected model call"), variations=2, use_assets=False)
    job = TeachingVideoAgent(0, "An unusual story", tmp_path, cfg)
    section = {"id": "section_1", "title": "Custom", "visual": {"kind": "custom"}, "animations": ["Render it"]}
    for file in ("outline.json", "storyboard.json"):
        (job.output_dir / file).write_text(
            json.dumps({"topic": "x", "target_audience": "all", "sections": [section]})
        )
    assert job.GENERATE_VIDEO() is None
    assert not list(tmp_path.rglob("*.py"))


def test_comparison_escapes_titles_and_does_not_embed_executable_markup(tmp_path):
    text = "</script><b>untrusted</b>"
    items = shots([{"title": text, "kind": "route", "labels": ["X", "Y"]}])
    plans, opts = compose(items, "promo", 3)
    catalog = plan_catalog(plans, opts, "promo", 0)
    path = publish_comparison(tmp_path, catalog, ".preview")
    html = path.read_text(encoding="utf-8")
    assert text not in html
    assert html.count("</script>") == 2
    assert "innerHTML" not in html
    data = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
    assert data["takes"][0]["sections"][0]["title"] == text
    assert read(tmp_path / "choices.preview.json") == data


@pytest.mark.parametrize("pinned", [True, False])
def test_only_auto_can_fall_back_and_retry_same_content(tmp_path, monkeypatch, pinned):
    comparison = {"title": "Time", "kind": "compare", "labels": ["Before", "After"], "values": [16, 8], "unit": "ms"}
    if pinned:
        comparison["composition"] = {"layout": "bars"}
    source = tmp_path / "input.json"
    source.write_text(json.dumps([comparison]))
    job = TeachingVideoAgent(0, "Topic", tmp_path, RunConfig(storyboard_path=str(source)))
    attempts = []

    def fake_render(sid, *args, **kwargs):
        attempts.append(name_of(job.sections[0].composition))
        if len(attempts) == 1:
            job.render_errors[sid] = "Unreadable label in a slot"
            return False
        job.shot_checks[sid] = {}
        return True

    def render():
        job.generate_codes()
        return job.render_section(job.sections[0])

    monkeypatch.setattr(job, "debug_and_fix_code", fake_render)
    monkeypatch.setattr(job, "_render_take", render)
    assert job.GENERATE_VIDEO() == (not pinned)
    assert attempts == (["bars"] if pinned else ["clocks", "bars"])
    assert job.sections[0].visual["values"] == [16, 8]
    if not pinned:
        assert job.shot_checks["section_1"]["rejected_layouts"][0]["technique"] == "clocks"
        assert read(job.output_dir / "selected_storyboard.json")["sections"][0]["composition"]["layout"] == "bars"


def test_failed_take_cannot_publish_partial_selection(tmp_path, monkeypatch):
    job = TeachingVideoAgent(0, "A -> B", tmp_path, RunConfig(local_brief=True, variations=3))
    root = job.output_dir
    calls = []

    def fail_second():
        calls.append(job.output_dir)
        if len(calls) > 1:
            raise ValueError("Failed the media checks")
        job.section_videos = {"section_1": str(job.output_dir / "section_1.mp4")}
        return str(job.output_dir / "first.mp4")

    monkeypatch.setattr(job, "_render_take", fail_second)
    assert not job.GENERATE_VIDEO()
    assert len(calls) == 2
    assert job.output_dir == root
    assert not list(root.rglob("*.html"))


def test_avoid_returning_to_the_same_action_after_one_cut():
    from fvtools.composition import _arrangements

    blocks = [([0], [("journey", 10)]), ([1], [("track", 10)]),
              ([2], [("journey", 115), ("relay", 94)])]
    assert _arrangements(blocks, 1) == [("journey", "track", "relay")]
