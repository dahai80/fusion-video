import re
from math import isqrt

from fvtools.subjects import subject_for

# New techniques own the choreography AND the stage. An old layout pin always
# keeps its original action. None of these names or calls come from model code.
TECHNIQUES = {
    "journey": "transfers",
    "dispatch": "transfers",
    "carousel": "transfers",
    "mirror": "transfers",
    "clocks": "measurements",
    "difference": "measurements",
    "gauge": "measurements",
    "divide": "measurements",
    "peel": "mechanisms",
    "contact": "mechanisms",
    "memory": "mechanisms",
    "pave": "mechanisms",
    "propagate": "mechanisms",
    "attend": "mechanisms",
    "anchor": "mechanisms",
}

# Different arrangements of the same action count as one family when the
# director looks for another way to explain a shot.
FAMILY = {
    "track": "map",
    "weave": "map",
    "flow": "map",
    "loop": "map",
    "hero": "demo",
    "closeup": "demo",
    "bars": "grow",
    "columns": "grow",
    "tiles": "grow",
    "ribbon": "parts",
    "mosaic": "parts",
    "strata": "stack",
}
INTENTS = {
    "follow": ("journey", "relay"),
    "parallel": ("dispatch",),
    "overview": ("map", "stack", "ring", "area", "proof"),
    "duration": ("clocks",),
    "gap": ("difference",),
    "change": ("gauge", "area"),
    "parts": ("divide",),
    "inside": ("memory", "peel", "inspect", "propagate", "attend"),
    "action": ("contact", "demo", "mirror", "propagate", "anchor"),
    "return": ("carousel",),
    "proof": ("pave", "dissection"),
}
ALIASES = {
    "跟随": "follow",
    "传输": "follow",
    "并发": "parallel",
    "全貌": "overview",
    "耗时": "duration",
    "差距": "gap",
    "变化": "change",
    "分配": "parts",
    "内部": "inside",
    "操作": "action",
    "回到起点": "return",
    "证明": "proof",
}
CUES = (
    (
        "gap",
        r"相差|差距|差值|节[约省]|缩短|减少了|多出|少了|差多少|\b(?:gap|difference|saved?|saving|delta)\b",
    ),
    (
        "duration",
        r"耗时|用时|等待|时延|延迟|谁先|快慢|快多少|\b(?:latenc\w*|duration|wait|finishes?|faster|loading time|response time)\b",
    ),
    ("parallel", r"同时|并行|并发|汇[聚总]|分流|合流|\b(?:parallel|simultaneously|split|merge|join)\b"),
    (
        "inside",
        r"内部|拆开|写入|读取|单元|原理|逐层|剖开|\b(?:inside|internals?|cells?|writes?|reads?|layers?)\b",
    ),
    ("action", r"点[击按]|轻触|放大|打开|\b(?:open|tap|click|zoom)\b"),
    ("follow", r"跟着|跟随|运送|沿途|传送|经过|\b(?:follow|journey|travels?|carry|through)\b"),
    ("overview", r"全貌|总览|拓扑|关系图|全景|\b(?:overview|topology|map)\b"),
)


def infer_intent(text):
    return next((key for key, pattern in CUES if re.search(pattern, text, re.I)), None)


def ordered_views(text, visual, layouts):
    """Read an explicit sequence of explanations of one fact, never a list of view names."""
    clauses = re.split(r"然后|之后|接着|最后|再(?!次)|\b(?:then|afterwards|followed by|finally)\b", text, flags=re.I)
    if len(clauses) < 2 or re.search(r"不要|无需|不必|避免|do not|avoid|skip", text, re.I):
        return []
    options = sorted(motion_options(visual), key=lambda row: -row[1])
    names = [name for name, _, _ in options] + list(layouts)
    views = []
    for clause in clauses:
        clause = re.split(r"先(?=看|用|展示|跟|计)|\bfirst\b", clause, flags=re.I)[-1]
        cue = infer_intent(clause)
        if re.search(r"秒表|计时|stopwatch|time the", clause, re.I):
            cue = "duration"
        elif re.search(r"仪表|读数|dial|gauge", clause, re.I):
            cue = "change"
        elif re.search(r"交接|handoff|pass the", clause, re.I):
            cue = "parallel"
        name = next((k for k in names if FAMILY.get(k, k) in INTENTS.get(cue, ())), None)
        if name and name not in views:
            views.append(name)
    return [{"show": k} for k in views] if 2 <= len(views) <= 3 else []


def model_intent(beat):
    hint = beat.get("intent")
    if isinstance(hint, str):
        hint = hint.strip().lower()
        if hint in INTENTS:
            return hint
        if hint in ALIASES:
            return ALIASES[hint]
        inferred = infer_intent(hint)
        if inferred:
            return inferred
    action = beat.get("action")
    return infer_intent(action) if isinstance(action, str) else None


def _can_pave(legs):
    if not all(int(n) == n and 1 <= n <= 12 for n in legs):
        return False
    area = sum(int(n) ** 2 for n in legs)
    return isqrt(area) ** 2 == area and area <= 169


def motion_options(visual):
    kind = visual.get("kind")
    if kind == "route":
        if visual.get("payload") in ("screen", "touch"):
            if len(visual["labels"]) == 2 and set(map(subject_for, visual["labels"])) == {"phone", "screen"}:
                yield "mirror", 127, "show one screen and the corresponding action on both devices"
        else:
            yield "journey", 115, "hold the cargo in view while the stations pass"
            yield "dispatch", 98, "show a complete handoff at each stop"
    elif kind == "scene":
        events = visual["events"]
        transfers = [e for e in events if "from" in e]
        if transfers:
            split = any(len(e["from"]) + len(e["to"]) > 2 for e in transfers)
            yield "dispatch", 119 if split else 107, "move the actual payload between active participants"
        if (
            transfers
            and len(events) == len(transfers)
            and transfers[0]["payload"] not in ("screen", "touch")
            and all(
                len(e["from"]) == len(e["to"]) == 1 and e["payload"] == transfers[0]["payload"]
                for e in transfers
            )
            and all(a["to"] == b["from"] for a, b in zip(events, events[1:]))
        ):
            yield "journey", 115, "one continuous path with no missing participant"
    elif kind == "cycle":
        yield "carousel", 114, "rotate the same stage back to its starting position"
    elif kind in ("compare", "trend") and any(visual["values"]):
        values = visual["values"]
        yield "gauge", 99, "read each observation in order on one calibrated dial"
        if kind == "compare":
            if visual.get("unit") in ("ms", "s", "μs", "µs", "毫秒", "秒", "微秒"):
                yield "clocks", 116, "start together and stop at the measured durations"
            if min(values) != max(values) and min(values) > 0:
                yield "difference", 103, "separate the common amount from the excess at one scale"
    elif kind == "share":
        yield "divide", 111, "cut one whole and move the measured pieces to their categories"
    elif kind == "layers":
        yield "peel", 114, "open the assembled object in the supplied layer order"
    elif kind == "focus":
        icon = visual["icon"]
        if icon in ("phone", "screen"):
            if re.search(r"留在|保留|不变|未移|不离开|\b(?:remain|stay)\w*\b", visual["detail"], re.I):
                yield "anchor", 122, "hold the original in place while the viewing window moves"
            elif visual.get("payload") == "image" and not re.search(
                r"关闭|缩小|删除|\b(?:close|dismiss|delete)\b", visual["detail"], re.I
            ):
                yield "contact", 118, "match the selected thumbnail to the full image"
        miss = re.search(r"未命中|没有命中|未找到|\b(?:miss(?:es|ed)?|not found)\b", visual["detail"], re.I)
        if (
            not miss
            and icon in ("chip", "flash")
            and visual.get("payload", "data") == "data"
            and (
                icon == "flash"
                or re.search(r"存|读|写|命中|\b(?:memory|cache|read\w*|writ\w*)\b", visual["detail"], re.I)
            )
        ):
            yield "memory", 117, "show the addressed cells and preserve the data direction"
        if icon in ("training", "inference"):
            yield "propagate", 118, "trace the calculation and distinguish parameter updates from output"
        if icon == "attention" and not re.search(
            r"序列越长|配对越多|上下文长度|\b(?:longer sequences|more pairs|context length)\b",
            visual["detail"],
            re.I,
        ):
            yield "attend", 119, "show each query gathering information from different positions"
    elif kind == "squares" and _can_pave(visual["legs"]):
        yield "pave", 118, "move every unit square once, with no rounding"


def name_of(spec):
    spec = spec or {}
    if "design" in spec:
        return f"design-{spec['design']}"
    return spec.get("technique", spec.get("layout", "custom"))


def score_motion(section, style, ranked, brief=""):
    visual = section.visual or {}
    spec = section.composition or {}
    if spec.get("layout", "auto") != "auto" or visual.get("kind", "custom") == "custom":
        return ranked
    if "technique" in spec:
        return [{"technique": spec["technique"], "score": 100, "reasons": ["saved action"]}]
    if "design" in spec:
        return [{"design": spec["design"], "score": 100, "reasons": ["saved timeline"]}]
    ranked.extend(
        {"technique": key, "score": score, "reasons": [why]} for key, score, why in motion_options(visual)
    )
    # A cue can move only an already compatible candidate. It cannot add endpoints,
    # change measurements or imply concurrency where the facts give a sequence.
    context = " ".join(
        [brief, section.title, visual.get("detail", ""), *section.lecture_lines, *section.animations]
    )
    cues = [(infer_intent(context), 23, "action"), (getattr(section, "intent", None), 44, "model")]
    if (cue := infer_intent(brief)) in ("gap", "overview", "inside"):
        cues.append((cue, 50, "brief"))
    if style == "promo" and visual.get("kind") == "focus":
        cues.append(("action", 16, "promo"))
    for option in ranked:
        name = name_of(option)
        family = FAMILY.get(name, name)
        for cue, points, source in cues:
            if family in INTENTS.get(cue, ()):
                option["score"] += points
                option["reasons"].append(f"{source}: {cue}")
    for i, design in enumerate(visual.get("designs", []), 1):
        description = f"{len(design['beats'])} authored beats in order"
        ranked.append({"design": i, "score": 240 - i, "reasons": [description]})
    return ranked
