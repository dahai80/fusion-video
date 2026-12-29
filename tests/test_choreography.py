"""Authored animation must survive planning, collision repair, render and replay."""

import json
import random
import sys
from copy import deepcopy
from itertools import combinations
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent import RunConfig, Section, TeachingVideoAgent
from fvtools.blocking import CEILING, FLOOR, LEFT, RIGHT, Stage, clear
from fvtools.choreography import normalize
from fvtools.composition import compose
from fvtools.director import compile_design
from fvtools.illustrations import substantial
from fvtools.motion import name_of
from fvtools.planner import plan_from_objects, read_json
from fvtools.presentations import board
from fvtools.storyboard import directed_code, local_document

BLADES = [
    ["box", 50, 62, 48, 15, "ink", 20],
    ["polygon", [[8, 50], [10, 24], [43, 13], [73, 28], [63, 50]], "teal"],
    ["oval", 74, 48, 29, 32, "amber"],
    ["oval", 80, 44, 7, 7, "ink"],
]
AUTHOR = {
    "art": {"Kestrel": BLADES},
    "start": {"Kestrel": [28, 40]},
    "beats": [
        {
            "Kestrel": {
                "parts": [{"part": 1, "turn": -20}, {"part": [2, 3], "stretch": [1.1, 0.8]}],
                "via": [[31, 15], [66, 35]],
                "to": [73, 56],
            },
            "seconds": 1.9,
        },
        {"Kestrel": {"part": 2, "pivot": [26, 26], "turn": 130, "color": "violet"}},
    ],
}


def stage(labels, design):
    return local_document([dict(kind="stage", title="Test", labels=labels, design=deepcopy(design))])["sections"][0][
        "visual"
    ]


def test_default_model_invents_geometry_and_actions(tmp_path):
    brief = "One shot. Kestrel opens its wing, drifts down and changes color."
    calls = []

    def ask(prompt, **_):
        calls.append(prompt)
        return json.dumps({"title": "Kestrel", "objects": ["Kestrel"], "design": AUTHOR}), {}

    job = TeachingVideoAgent(
        0, brief, tmp_path, RunConfig(api=ask, plan_only=True, directed_only=True, use_assets=False)
    )
    selected = json.loads(Path(job.GENERATE_VIDEO()).read_text())["sections"][0]
    assert len(calls) == 1 and "design" in calls[0] and "beats" in calls[0]
    assert selected["composition"] == {"design": 1}
    vis = selected["visual"]
    assert vis["kind"] == "stage"
    assert vis["designs"][0]["art"]["Kestrel"] == BLADES
    result, repairs = compile_design(vis, 1, title="Kestrel")
    assert not repairs
    assert result[0]["beats"][0]["moves"]["Kestrel"]["parts"][1]["part"] == [2, 3]
    assert result[0]["beats"][1]["moves"]["Kestrel"]["color"] == "violet"
    assert len(result[0]["beats"][0]["knots"]) > 10
    code = directed_code(Section(**selected), "explainer")
    compile(code, "standalone", "exec")
    assert "class StageShots" in code and "fvtools" not in code


def test_repeat_and_export_preserve_independent_timelines():
    another = {"art": AUTHOR["art"], "beats": [{"Kestrel": "assemble"}, {"Kestrel": {"turn": 250}}]}
    data = local_document([dict(kind="stage", title="Bird", labels=["Kestrel"], designs=[AUTHOR, another])])
    section = Section(**data["sections"][0], lecture_lines=[], animations=[])
    takes, _ = compose([section], "explainer", rotate=True)
    assert [name_of(t[0].composition) for t in takes] == ["design-1", "design-2"]
    codes = []
    for take in takes:
        exported = local_document(json.loads(json.dumps(board("explainer", take))))
        saved = Section(**exported["sections"][0])
        assert compose([saved], "explainer", rotate=True)[0] == [take]
        code = directed_code(saved, "explainer")
        assert code == directed_code(take[0], "explainer")
        codes.append(code)
    assert codes[0] != codes[1]


@pytest.mark.parametrize(
    "design",
    [
        {"beats": [{"A": {"to": [float("nan"), 30]}}]},
        {"beats": [{"A": {"by": [100, 400]}}]},
        {"beats": [{"A": "__import__('os')"}]},
        {"beats": [{"show": "__class__"}]},
        {"beats": [{"show": "clocks"}]},
        {"beats": [{"A": {"part": -1, "turn": 45}}]},
        {"beats": [{"A": {"to": [4, 7], "by": [8, 5]}}]},
        {"beats": [{"B": "rise"}]},
        {"art": {"A": [["symbol", "injected", 50, 50, 11]]}, "beats": [{"A": "rise"}]},
        {"art": {"A": BLADES}, "beats": [{"A": {"parts": [{"part": 1, "turn": 1}, {"part": 1, "turn": 2}]}}]},
        {"art": {"A": BLADES}, "beats": [{"A": {"part": 4, "color": "#e0f2fe"}}]},
        {"beats": [{"A": "rise"}] * 17},
        {"beats": [{"A": {"scale": True}}]},
        {"beats": [{"A": {"via": [1, 2], "part": 3}}]},
        {"beats": [{"A": {"opacity": -1}}]},
        {"beats": []},
    ],
)
def test_reject_unsafe_or_unbounded_storyboard(design):
    with pytest.raises(ValueError):
        stage(["A"], design)


def test_multi_action_keeps_data_and_validates_each_cut():
    shot = dict(
        title="Response",
        kind="compare",
        labels=["Cold", "Warm"],
        unit="ms",
        values=[540, 150],
        design=[{"show": "clocks"}, {"Warm": "pulse"}, {"show": "difference"}],
    )
    data = local_document([deepcopy(shot)])["sections"][0]
    item = Section(**data, lecture_lines=[], animations=[])
    take = compose([item], "explainer")[0][0][0]
    code = directed_code(take, "explainer")
    compile(code, "composite", "exec")
    assert code.index("self.clocks(labels=") < code.index("self.stage({") < code.index("self.difference(labels=")
    assert code.count("values=[540, 150]") == 2
    assert code.count("class MotionShots:") == 1
    shot["unit"] = "MB"
    with pytest.raises(ValueError):
        local_document([shot])


def test_authored_intro_cannot_drop_a_measurement_or_misrepresent_units():
    brief = "Compare file sizes. Before 108 MB, After 42 MB."
    data = plan_from_objects(brief, [dict(title="Sizes", design=[{"Before": "assemble"}])], "explainer")
    vis = data["sections"][0]["visual"]
    passages, _ = compile_design(vis, 1)
    assert vis["values"] == [108, 42] and vis["unit"] == "MB"
    assert passages[-1]["show"] not in ("clocks", "gauge")
    bad = plan_from_objects(brief, [dict(title="Sizes", design=[{"show": "clocks"}])], "explainer")
    assert "designs" not in bad["sections"][0]["visual"]


def test_format_recovery_keeps_model_rhythm_and_one_actor():
    brief = "用一镜表现风车的叶片越转越快，塔身固定。"
    draft = [{"风车": {"turn": n, "seconds": 0.5}} for n in (45, 90, 135, 180)]
    data = plan_from_objects(brief, [dict(title="风车", objects=["风车"], design=draft)], "explainer")
    vis = data["sections"][0]["visual"]
    passages, _ = compile_design(vis, 1)
    beats = passages[0]["beats"]
    assert [(b["seconds"], b["moves"]["风车"]["turn"]) for b in beats] == [(0.5, n) for n in (45, 90, 135, 180)]
    assert all(b["moves"]["风车"]["part"] == [6, 7, 8, 9] for b in beats)
    assert "part" not in draft[0]["风车"]


def test_bad_model_recovers_from_brief_without_rendering_example_object(tmp_path):
    topic = "一镜演示台灯，底座固定，灯臂弯下，灯罩亮起。"

    def ask(*args, **kwargs):
        return json.dumps([{"title": "Swing", "objects": ["Bell"], "design": [{"Bell": "spin"}]}]), {}

    job = TeachingVideoAgent(
        0, topic, tmp_path, RunConfig(api=ask, use_assets=False, plan_only=True, directed_only=True)
    )
    doc = json.loads(Path(job.GENERATE_VIDEO()).read_text())
    vis = doc["sections"][0]["visual"]
    assert vis["labels"] == ["台灯"] and "Bell" not in str(doc)
    passages, _ = compile_design(vis, 1)
    changes = [b["moves"]["台灯"] for b in passages[0]["beats"]]
    assert changes[0]["pivot"] == [41, 40]
    assert changes[1]["part"] == [7, 8] and changes[1]["effect"] == "highlight"
    with pytest.raises(ValueError):
        read_json("[" * 5000 + "bad")


def test_swept_collision_at_high_speed_and_no_false_positive_for_followers():
    bounds = Stage(["A", "B"])
    a = {"A": [-5, 0, 1.7], "B": [4, 0, 1.7]}
    b = {"A": [4, 0, 1.7], "B": [-5, 0, 1.7]}
    assert not bounds.safe_segment(a, b)
    assert bounds.safe_segment({"A": [-5, 0, 1.7], "B": [-3, 0, 1.7]}, {"A": [3, 0, 1.7], "B": [5, 0, 1.7]})
    v = stage(
        ["A", "B"],
        {"start": {"A": [10, 50], "B": [90, 50]}, "beats": [{"A": [90, 50], "B": [10, 50], "seconds": 0.25}]},
    )
    programs, fixes = compile_design(v, 1)
    b = programs[0]["beats"][0]
    assert [f["action"] for f in fixes if f["issue"] == "crossing"] == ["reroute paths"]
    assert not b["cut"] and bounds.safe_path(b["knots"])
    assert b["knots"][-1]["A"][0] > b["knots"][-1]["B"][0]


def test_bounded_curves_keep_all_six_labels_separate():
    rng = random.Random(2367)
    for count in range(1, 7):
        actors = ["first long label", "中间节点", "X", "北方站点", "signed payload", "节点"][:count]
        for _ in range(10):

            def point():
                return [rng.uniform(-90, 170) for _ in range(2)]

            def move():
                return dict(to=point(), via=[point(), point()], scale=rng.uniform(0.12, 2.5))

            design = normalize(
                {"start": {k: point() for k in actors}, "beats": [{k: move() for k in actors} for _ in range(4)]},
                {"kind": "stage", "labels": actors},
            )
            scene = Stage(actors, rng.sample(actors, rng.randint(0, count)))
            beats = scene.plan(design["start"], {}, design["beats"], [])
            previous = None
            for beat in beats:
                knots = beat["knots"]
                assert not previous or knots[0] == previous
                previous = knots[-1]
                assert beat["cut"] or scene.safe_path(knots)
                for poses in knots:
                    rects = [scene.box(k, poses[k]) for k in actors]
                    assert all(clear(a, b) for a, b in combinations(rects, 2))
                    assert all(
                        l >= LEFT - 1e-6 and r <= RIGHT + 1e-6 and b >= FLOOR - 1e-6 and t <= CEILING + 1e-6
                        for l, b, r, t in rects
                    )


@pytest.mark.parametrize(
    "layers",
    [
        [["line", 50, 30, 70, 1, "blue"]],
        [["box", 50, 50, 70, 70, c] for c in ("blue", "teal", "amber", "coral")],
        [["polygon", [[1, 1], [40, 40], [94, 94]], "blue"]] * 3,
        [*BLADES, ["box", 50, 50, 100, 100, "teal"]],
        [["ring", 50, 50, 90, 90, "blue"]],
    ],
)
def test_restore_visible_surfaces_when_art_is_bare_or_hidden(layers):
    assert not substantial(layers)
    visual = stage(["风车"], dict(art={"风车": layers}, beats=[{"风车": "spin"}]))
    passages, fixes = compile_design(visual, 1)
    assert fixes[0]["issue"] == "sparse"
    assert substantial(passages[0]["drawings"]["风车"]["layers"])
    assert visual["designs"][0]["art"]["风车"] == layers


def test_source_direction_beats_model_return_and_unrelated_nouns():
    brief = "气球和纸飞机互换位置。"
    design = [{"气球": [85, 54], "纸飞机": [10, 60]}, {"气球": [20, 35], "纸飞机": [80, 65]}]
    data = plan_from_objects(brief, [dict(title="交错", objects=["气球", "纸飞机"], design=design)], "explainer")
    vis = data["sections"][0]["visual"]
    for i in range(1, len(vis["designs"]) + 1):
        prog, _ = compile_design(vis, i)
        poses = prog[0]["beats"][-1]["knots"][-1]
        assert poses["气球"][0] > poses["纸飞机"][0]


def test_orbit_and_flyover_use_continuous_paths():
    for text in (
        "One scene. The moon orbits the planet while the planet rotates slowly.",
        "用一镜表现帆船在海面上起伏，海鸥从右上方飞过。",
    ):
        shot = plan_from_objects(text, [], "explainer")["sections"][0]
        segments, repairs = compile_design(shot["visual"], 1, title=shot["title"])
        assert not repairs
        assert all(not b["cut"] for b in segments[0]["beats"])
        start = segments[0]["beats"][0]["knots"][0]
        end = segments[0]["beats"][-1]["knots"][-1]
        if "planet" in text:
            assert start == end
            assert len({tuple(k["planet"]) for b in segments[0]["beats"] for k in b["knots"]}) == 1
        else:
            assert start["海鸥"][0] > start["帆船"][0] > end["海鸥"][0]
            assert start["帆船"] == end["帆船"]


def test_joint_motion_holds_the_load_after_gripping():
    shot = plan_from_objects("一镜头，机械臂弯下，夹起包裹。", [], "explainer")["sections"][0]
    design = shot["visual"]["designs"][0]
    assert design["art"]["机械臂"][-1][1] == "parcel"
    changes = [b["moves"]["机械臂"]["parts"] for b in design["beats"]]
    assert all(11 not in part["part"] for b in changes[:2] for part in b)
    assert changes[2][-1]["part"] == [8, 9, 10, 11]


def test_pinned_design_rechecks_after_failure_and_records_the_repair(tmp_path, monkeypatch):
    vis = stage(["Kestrel"], AUTHOR)
    section = Section("section_1", "Kestrel", [], [], visual=vis, composition={"design": 1})
    engine = TeachingVideoAgent(0, "Kestrel", tmp_path, RunConfig(directed_only=True, use_feedback=False))
    engine.generate_section_code(section)
    codes = []

    def attempt(sid, *args, **kwargs):
        codes.append(engine.section_codes[sid])
        if len(codes) == 1:
            engine.render_errors[sid] = "Visible render defects: FAIL sparse drawing"
            return False
        engine.shot_checks[sid] = {"findings": []}
        return True

    monkeypatch.setattr(engine, "debug_and_fix_code", attempt)
    assert engine.render_section(section)
    assert len(codes) == 2 and codes[0] != codes[1]
    assert engine.shot_checks["section_1"]["repairs"][0]["issue"] == "render"
    assert section.visual == vis and section.composition == {"design": 1}


def test_swatches_cannot_replace_a_folding_surface():
    brief = "用一镜展示一张方纸怎样对折成三角形，再展开。"
    colors = ["amber", "violet", "ice", "coral", "blue", "violet", "amber"]
    layers = [
        ["box", 20, 20, 60, 60, "paper"],
        ["triangle", 30, 30, 20, 20, "teal"],
        *[["box", 30 + i * 10, 30 + i * 10, 20, 20, c] for i, c in enumerate(colors)],
    ]
    assert not substantial(layers)
    design = {
        "art": {"方纸": layers},
        "beats": [{"方纸": {"part": 1, "turn": 90, "scale": 0.5}}, {"方纸": {"part": 2, "turn": 0, "scale": 1}}],
    }
    doc = plan_from_objects(brief, [dict(title="折纸", objects=["方纸"], design=design)], "explainer")
    passages, repairs = compile_design(doc["sections"][0]["visual"], 1)
    assert repairs[0]["issue"] == "sparse"
    fold, unfold = (b["moves"]["方纸"]["parts"][0]["vertices"] for b in passages[0]["beats"])
    assert fold[-1] == [50, 50] and unfold[-1] == [3, 97]


def test_connected_blades_and_existing_illustrations_keep_their_geometry():
    from fvtools.illustrations import NAMES, drawing

    for name in NAMES:
        if layers := drawing(name):
            assert substantial(layers), name


@pytest.mark.parametrize(
    ("brief", "actions"),
    [
        ("请求耗时，首次 480 ms，重试 320 ms。先计时，再看差距。", ["clocks", "difference"]),
        ("包裹从仓库经过配送车到门店，先看全貌，再跟随包裹。", ["track", "journey"]),
    ],
)
def test_explanations_follow_the_requested_order(brief, actions):
    doc = plan_from_objects(brief, [], "explainer")
    passages, _ = compile_design(doc["sections"][0]["visual"], 1)
    assert [part["show"] for part in passages] == actions


def test_alternatives_can_run_independent_tracks_together_but_keep_explicit_order():
    def timelines(brief):
        stage = plan_from_objects(brief, [], "explainer")["sections"][0]["visual"]
        return [d["beats"] for d in stage["designs"]]

    sequential, concurrent = timelines("一镜，气球上升，齿轮旋转。")
    assert len(sequential) == 2 and len(concurrent) == 1
    assert concurrent[0]["moves"] == {**sequential[0]["moves"], **sequential[1]["moves"]}
    for beats in timelines("一镜，气球先上升，齿轮再旋转。"):
        assert list(beats[-2]["moves"]) == ["气球"]
        assert list(beats[-1]["moves"]) == ["齿轮"]


def test_named_parts_compose_with_whole_actor_and_export_as_stable_indices():
    wing = [[7, 58], [19, 25], [42, 16], [81, 38], [76, 68]]
    art = dict(zip(["body", "wing", "beak", "eye"], BLADES))
    original = dict(
        art={"Kestrel": art},
        beats=[
            {"wing": {"vertices": wing}, "beak": {"turn": 20}, "Kestrel": {"by": [20, 16]}},
            {"Kestrel": {"part": ["body", "eye"], "turn": 10}},
        ],
    )
    visual = stage(["Kestrel"], original)
    program, _ = compile_design(visual, 1)
    first, last = [b["moves"]["Kestrel"] for b in program[0]["beats"]]
    assert first["by"] == [20, 16]
    assert first["parts"] == [{"part": [2], "vertices": wing}, {"part": [3], "turn": 20}]
    assert last["part"] == [1, 4]
    assert visual["designs"][0]["art"]["Kestrel"] == BLADES
    assert normalize(visual["designs"][0], visual) == visual["designs"][0]
    assert "parts" not in original["beats"][0]["Kestrel"]


def test_require_explicit_owner_for_ambiguous_part_names_and_reject_duplicate_writes():
    art = dict(zip(["body", "wing", "beak", "eye"], BLADES))
    with pytest.raises(ValueError):
        stage(["Kestrel", "Falcon"], {"art": {"Kestrel": art, "Falcon": art}, "beats": [{"wing": "spin"}]})
    with pytest.raises(ValueError):
        stage(
            ["Kestrel"],
            {
                "art": {"Kestrel": art},
                "beats": [{"wing": "spin", "Kestrel": {"parts": [{"part": "wing", "turn": 1}]}}],
            },
        )


def test_grouped_layers_receive_one_transform_and_keep_other_named_groups_independent():
    drawing = {"body": BLADES[:2], "tip": BLADES[2:]}
    visual = stage(
        ["Kestrel"],
        {
            "art": {"Kestrel": drawing},
            "beats": [{"body": "tilt", "tip": {"turn": -45}}, {"Kestrel": {"part": ["body", "tip"], "scale": 1.1}}],
        },
    )
    beats = visual["designs"][0]["beats"]
    assert beats[0]["moves"]["Kestrel"]["parts"] == [
        {"effect": "tilt", "part": [1, 2]},
        {"turn": -45, "part": [3, 4]},
    ]
    assert beats[1]["moves"]["Kestrel"]["part"] == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        stage(["Kestrel"], {"art": {"Kestrel": {"body": BLADES * 9}}, "beats": [{"body": "tilt"}]})


def test_reject_duplicated_actor_keys_instead_of_losing_a_move():
    with pytest.raises(ValueError):
        read_json('[{"A":{"turn":30},"A":{"turn":-30}}]')


def test_repeated_narrow_or_occluded_surfaces_are_repaired_even_after_insetting():
    layers = [["polygon", [[0, 0], [50, 48], [100, 100]], "paper"]]
    visual = stage(["A"], dict(art={"A": layers}, beats=[{"A": "rise"}]))
    passages, repairs = compile_design(visual, 1)
    assert repairs[0]["issue"] == "sparse"
    assert substantial(passages[0]["drawings"]["A"]["layers"])
    tile = [["box", 50, 50, 90, 90, "teal"], ["oval", 50, 50, 12, 12, "ink"], ["triangle", 50, 50, 10, 10, "ice"]]
    assert not substantial(tile)


def test_model_can_recover_named_parts_and_palette_roles_without_losing_a_trajectory():
    brief = "One shot. A glider opens its wing."
    art = {
        "body": ["box", 50, 50, 80, 40, "red"],
        "wing": ["polygon", [20, 60, 74, 9, 70, 69], "teal"],
        "lens": ["oval", 31, 44, 16, 23, "amber"],
    }
    changes = [{"wing": {"rotate": 75, "duration": 1.7}, "glider": {"to": [68, 62], "via": [59, 20]}}]
    shot = {"title": "Wing", "objects": ["glider"], "design": {"art": {"glider": art}, "beats": changes}}
    vis = plan_from_objects(brief, [shot], "explainer")["sections"][0]["visual"]
    program, repairs = compile_design(vis, 1)
    assert all(fix["issue"] == "bounds" for fix in repairs)
    assert program[0]["drawings"]["glider"]["layers"][0][-1] == "coral"
    beat = program[0]["beats"][0]
    assert beat["moves"]["glider"]["parts"] == [{"part": [2], "turn": 75}]
    assert beat["seconds"] == 1.7 and len(beat["knots"]) > 2


def test_weak_answer_binds_wheels_to_travel_and_respects_a_requested_pause():
    def first(brief):
        doc = plan_from_objects(brief, [], "explainer")
        return doc["sections"][0]["visual"]["designs"][0]["beats"]

    together = first("One shot. A red car moves right. Its wheels turn.")
    assert len(together) == 1
    move = together[0]["moves"]["red car"]
    assert move["by"][0] > 0 and len(move["parts"]) == 2 and "turn" not in move
    separate = first("One shot. A red car moves right, then its wheels turn.")
    assert len(separate) == 2


def test_explicit_part_count_and_visible_lamp_transition_survive_recovery():
    data = plan_from_objects("一镜表现梅花绽放，五片红色花瓣从黄色花心向外展开。", [], "explainer")
    shot = data["sections"][0]
    assert shot["visual"]["labels"] == ["梅花"]
    assert shot["visual"]["designs"][0]["beats"][0]["moves"]["梅花"]["part"] == [1, 2, 3, 4, 5]
    data = plan_from_objects("一镜演示铁道闸门抬起，红灯熄灭，绿灯亮起。", [], "explainer")
    segments, _ = compile_design(data["sections"][0]["visual"], 1)
    assert segments[0]["drawings"]["绿灯"]["layers"][2][5] == "slate"
    assert segments[0]["beats"][-1]["moves"]["绿灯"]["color"] == "teal"


def test_inferred_exchange_has_a_second_choreography_without_changing_the_result():
    section = plan_from_objects("用一个镜头让气球和纸飞机相向飞行，交错后互换位置。", [], "explainer")["sections"][0]
    vis = section["visual"]
    first, second = (compile_design(vis, i, title=section["title"])[0][0]["beats"][0] for i in (1, 2))
    assert len(second["knots"]) > len(first["knots"]) and not second["cut"]
    for key in first["moves"]:
        assert "via" not in first["moves"][key] and "via" in second["moves"][key]
        assert first["knots"][-1][key][:2] == second["knots"][-1][key][:2]
