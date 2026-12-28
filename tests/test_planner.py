import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fvtools.planner import outline_document, plan_from_objects, read_json
from fvtools.storyboard import check_brief, local_document
from prompts import base_class
from prompts.direction import treatment
from utils import checked_scene_source, eva_video_list, get_output_dir


@pytest.mark.parametrize(
    ("brief", "kinds", "labels"),
    [
        (
            "Show a request going from a browser through a load balancer to a database.",
            ["route"],
            ["browser", "load balancer", "database"],
        ),
        ("数据从手机经过网关传到数据库", ["route"], ["手机", "网关", "数据库"]),
        ("讲解网络架构里的应用层、传输层、网络层和链路层。", ["layers"], ["应用层", "传输层", "网络层", "链路层"]),
        ("Compare image sizes. Before 108 MB, After 42 MB.", ["compare"], ["Before", "After"]),
        ("对比 A 100 ms、B 80 ms 和 C 60 ms。", ["compare"], ["A", "B", "C"]),
        ("从客户端到网关，再从网关到客户端。", ["route", "route"], ["客户端", "网关"]),
        (
            "一镜头说明浏览器经代理到应用服务器，最后写入数据库。",
            ["route"],
            ["浏览器", "代理", "应用服务器", "数据库"],
        ),
        ("Explain how an AI agent calls tools.", ["route", "route"], ["AI agent", "tools"]),
        ("One shot. Show squares on a right triangle with sides 5, 12 and 13.", ["squares"], None),
        ("做一条宣传片，在手机上打开电脑里的照片", ["focus"], None),
    ],
)
def test_compile_explicit_brief_even_if_model_proposes_unrelated_objects(brief, kinds, labels):
    weak_plan = [{"title": "Untitled", "objects": ["Input", "Encoder", "Output"]}]
    plan = plan_from_objects(brief, weak_plan, treatment(brief))
    assert plan
    visuals = [s["visual"] for s in plan["sections"]]
    assert [v["kind"] for v in visuals] == kinds
    assert visuals[0].get("labels") == labels
    if len(visuals) == 2 and labels == visuals[1]["labels"][::-1]:
        assert visuals[1]["reverse"]


def test_focus_uses_subject_from_action():
    def subject(brief):
        return plan_from_objects(brief, [], treatment(brief))["sections"][0]["visual"]["icon"]

    assert subject("做一条宣传片，在手机上打开电脑里的照片") == "phone"
    assert subject("介绍 SSD 的工作原理") == "flash"
    assert subject("在笔记本上编写代码") == "code"


def test_bad_claims_fail_before_the_model_call():
    with pytest.raises(ValueError, match="lacks measurements"):
        check_brief("比较两组耗时，未提供数值。")
    with pytest.raises(ValueError, match="mixes units"):
        check_brief("比较 A 300 ms 和 B 1.5 s，禁止换算。")
    check_brief("比较 A 300 ms 和 B 150 毫秒，禁止换算。")


def test_accept_a_compact_list_preserving_reviewed_order():
    source = [
        {"title": "On disk", "kind": "focus", "icon": "disk", "detail": "Read a file"},
        {"title": "File transfer", "kind": "route", "labels": ["Server", "Phone"], "reverse": True},
    ]
    doc = local_document(read_json("Draft\n" + json.dumps(source) + "\nEnd"))
    assert [s["id"] for s in doc["sections"]] == ["section_1", "section_2"]
    assert doc["sections"][1]["visual"]["reverse"]
    assert local_document(doc) == doc
    with pytest.raises(ValueError, match="section_2"):
        local_document([source[0], {"title": "File transfer", "kind": "route", "labels": ["Client"]}])


def test_bad_or_missing_plan_must_not_invent_events():
    with pytest.raises(ValueError):
        read_json("Only prose")
    with pytest.raises(ValueError):
        outline_document("bad", "Make a film")
    assert not plan_from_objects("An unfamiliar system", [{"title": "Something", "objects": ["X", "Y"]}], "explainer")
    assert not plan_from_objects(
        "Show a right triangle with sides 3, 4 and 8 and squares on its sides.", [], "explainer"
    )


def test_repaired_custom_code_keeps_the_layout_contract():
    src = "class Section1Scene(TeachingScene):\n    def construct(self):\n        self.setup_layout('Grid', [])"
    clean = checked_scene_source(src, "Section1Scene", base_class)
    assert "def check_visible_text(" in clean
    assert clean == checked_scene_source(clean, "Section1Scene", base_class)
    with pytest.raises(ValueError, match="inherit"):
        checked_scene_source(src.replace("(TeachingScene)", "(Scene)"), "Section1Scene", base_class)
    with pytest.raises(ValueError, match="preserve"):
        checked_scene_source(src + "\n    def play(self): pass", "Section1Scene", base_class)
    with pytest.raises(ValueError, match="before playback"):
        checked_scene_source(
            src.replace("self.setup_layout", "self.wait(1)\n        self.setup_layout"), "Section1Scene", base_class
        )


def test_eval_keeps_legacy_exports_and_prefers_new_hd(tmp_path, monkeypatch):
    monkeypatch.setenv("C2V_STYLE", "auto")
    legacy, name = get_output_dir(0, "A topic", tmp_path, True)
    legacy.mkdir()
    old = legacy / f"{name}.mp4"
    old.touch()
    assert eva_video_list(["A topic"], tmp_path)[0]["path"] == str(old)
    new = tmp_path / (legacy.name + "--explainer") / old.name
    new.parent.mkdir()
    new.touch()
    assert eva_video_list(["A topic"], tmp_path)[0]["path"] == str(new)


@pytest.mark.parametrize(
    ("brief", "kind", "labels", "values"),
    [
        ("展示时延趋势：一月 9 ms，二月 7 毫秒，三月 8 ms。", "trend", ["一月", "二月", "三月"], [9, 7, 8]),
        (
            "Show the response time trend. Week 1 42 ms, Week 2 73 ms, Week 3 31 ms.",
            "trend",
            ["Week 1", "Week 2", "Week 3"],
            [42, 73, 31],
        ),
        ("来源占比：手机 40%，电脑 35%，平板 25%。", "share", ["手机", "电脑", "平板"], [40, 35, 25]),
        ("Breakdown: Blue 27.5%, Green 72.5%.", "share", ["Blue", "Green"], [27.5, 72.5]),
        ("对比一月占比 40% 和二月占比 60%。", "compare", ["一月", "二月"], [40, 60]),
        ("画出反馈闭环：采集 → 评估 → 训练 → 部署 → 采集。", "cycle", ["采集", "评估", "训练", "部署"], None),
        ("Feedback loop: Collect -> Test -> Train -> Collect.", "cycle", ["Collect", "Test", "Train"], None),
    ],
)
def test_select_visual_from_explicit_evidence(brief, kind, labels, values):
    check_brief(brief)
    plan = plan_from_objects(brief, [{"title": "Wrong", "objects": ["Error"]}], "explainer")
    assert len(plan["sections"]) == 1
    visual = plan["sections"][0]["visual"]
    assert (visual["kind"], visual["labels"], visual.get("values")) == (kind, labels, values)


@pytest.mark.parametrize(
    "visual",
    [
        {"kind": "share", "labels": ["A", "B"], "values": [30, 60], "unit": "%"},
        {"kind": "share", "labels": ["A", "B"], "values": [30, 70], "unit": "GB"},
        {"kind": "trend", "labels": ["A", "B"], "values": [45, 35], "unit": "ms"},
        {"kind": "trend", "labels": ["A", "B", "A"], "values": [1, 2, 3]},
        {"kind": "cycle", "labels": ["A", "B", "A"]},
        {"kind": ["bad"]},
    ],
)
def test_reject_ambiguous_or_invalid_visual(visual):
    with pytest.raises(ValueError):
        local_document([{"title": "Measurements", "visual": visual}])


def test_no_model_access_for_local_brief_even_on_failure(tmp_path):
    from agent import RunConfig, TeachingVideoAgent

    cfg = RunConfig(api=lambda *_: pytest.fail("No API calls allowed"), local_brief=True, plan_only=True)
    job = TeachingVideoAgent(
        0, "用两镜头展示请求从手机到服务器，再看时延趋势：一月 4 ms，二月 1 ms，三月 2 ms。", tmp_path, cfg
    )
    assert not job.use_assets and not job.use_feedback and not job.API
    path = Path(job.GENERATE_VIDEO())
    shots = json.loads(path.read_text())["sections"]
    assert [s["visual"]["kind"] for s in shots] == ["route", "trend"]
    before = path.read_bytes()
    for brief in ("An unspecified mystery", "来源占比：电脑 20%，手机 16%。"):
        job.learning_topic = brief
        assert not job.GENERATE_VIDEO()
        assert path.read_bytes() == before


def test_process_steps_have_distinct_illustrations():
    from fvtools.subjects import subject_for

    assert [subject_for(s) for s in ["员工提交", "主管审批", "财务付款"]] == ["document", "review", "payment"]
    assert [subject_for(s) for s in ["Collect", "Review", "Train", "Deploy"]] == [
        "database",
        "review",
        "training",
        "deploy",
    ]


def test_independent_charts_keep_their_units_and_values():
    brief = "两个镜头：看请求来源占比，手机 52%，电脑 48%；接着看延迟趋势\n一月 50 ms\n二月 46 ms\n三月 48 ms。"
    check_brief(brief)
    visuals = [s["visual"] for s in plan_from_objects(brief, [], "explainer")["sections"]]
    assert [(v["kind"], v["unit"], v["values"]) for v in visuals] == [
        ("share", "%", [52, 48]),
        ("trend", "ms", [50, 46, 48]),
    ]
    with pytest.raises(ValueError, match="100%"):
        check_brief(brief.replace("48%", "47%"))
