import json
import math
import re
from decimal import Decimal
from pathlib import Path

from fvtools.choreography import install
from fvtools.composition import check_composition, allowed_layouts
from fvtools.motion import TECHNIQUES, name_of, motion_options
from fvtools.events import actors, check_payload, normalize_scene
from fvtools.subjects import SUBJECTS, subject_for
from prompts.direction import requested_count

# Localized spellings only. Never convert a numeric value or change its magnitude.
UNITS = (
    ("ms", "毫秒"),
    ("s", "秒"),
    ("μs", "µs", "微秒"),
    ("GB", "吉字节"),
    ("MB", "兆字节"),
    ("KB", "千字节"),
    ("%", "％"),
    ("fps", "帧/秒"),
)


def _text(value, field, limit=160):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not value.isprintable():
        raise ValueError(f"{field} must be one non-empty line, up to {limit} characters")
    return value.strip()


def check_sections(document, expected=None):
    sections = document.get("sections") if isinstance(document, dict) else None
    if not isinstance(sections, list) or not sections:
        raise ValueError("Provide a non-empty sections array")
    if expected and len(sections) != expected:
        raise ValueError(f"Expected exactly {expected} sections, received {len(sections)}")
    for index, section in enumerate(sections, 1):
        key = f"section_{index}"
        if not isinstance(section, dict) or section.get("id") != key:
            raise ValueError(f"Expected ID {key} at position {index}")
        _text(section.get("title"), f"{key} title")
    return sections


def check_outline(doc, brief):
    check_sections(doc, requested_count(brief))
    for key in ("topic", "target_audience"):
        _text(doc.get(key), key, 500)
    return doc


NUMBER = re.compile(r"(?<![.\d])[-−+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d)")
SHARED_UNIT = re.compile(r"\s*(?:[-–—→,，、/]|->|vs\.?|versus|to|and|or|和|与|到|至)\s*", re.IGNORECASE)
CHARTS = ("compare", "trend", "share")
LABEL_LIMITS = {
    "stage": (1, 6),
    "route": (2, 4),
    "layers": (2, 4),
    "cycle": (3, 4),
    "compare": (2, 4),
    "trend": (3, 6),
    "share": (2, 5),
}
TREND = re.compile(r"趋势|走势|随时间|逐[日月年周]|变化曲线|\b(?:trends?|over time|time series)\b", re.IGNORECASE)
SHARE = re.compile(r"构成|占比|份额|饼图|环形图|\b(?:breakdown|composition|shares|donut|pie chart)\b", re.IGNORECASE)
CYCLE = re.compile(r"闭环|循环|飞轮|\b(?:cycles?|feedback loop|flywheel)\b", re.IGNORECASE)
COMPARE = re.compile(r"对比|比较|升至|降到|降至|增加到|\b(?:compare|comparing|comparison|versus|vs)\b", re.IGNORECASE)
METRIC = re.compile(
    r"耗时|用时|时延|延迟|响应时间|加载时间|成功率|准确率|吞吐量|大小|占用量|差距|差多少"
    r"|\b(?:latenc\w*|duration|response time|loading time|load time|size|rate|gap|difference)\b", re.I
)


def _measurements(brief, unit=""):
    # Propagate the unit in lists such as "12, 18 and 24 ms", never across prose.
    names = {alias for group in UNITS for alias in group}
    if unit:
        names.add(unit)
    suffix = re.compile(r"\s*(" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")(?![a-zA-Z])")
    observations = []
    following, shared = len(brief), ""
    for token in reversed(list(NUMBER.finditer(brief))):
        number = Decimal(token[0].replace(",", "").replace("−", "-"))
        match = suffix.match(brief, token.end())
        if match:
            shared = match[1]
        elif not SHARED_UNIT.fullmatch(brief[token.end() : following]):
            shared = ""
        following = token.start()
        observations.append((number, shared))
    return observations[::-1]


def _check_values(visual, count, brief):
    values = visual.get("values")
    if not isinstance(values, list) or len(values) != count:
        raise ValueError("A chart needs one value per label in the same order")
    unit = visual.get("unit", "")
    if unit != "":
        unit = visual["unit"] = _text(unit, "unit", 12)
    for v in values:
        if type(v) not in (int, float) or not 0 <= v < 1e15 or not math.isfinite(v):
            raise ValueError("Use finite nonnegative chart values or use custom")
    if visual["kind"] == "share" and (unit not in ("%", "％") or sum(Decimal(str(n)) for n in values) != 100):
        raise ValueError("Shares must use % and add up to exactly 100%. No remainder is inferred")
    if brief is None:
        return
    names = next((group for group in UNITS if unit in group), (unit,))
    observations = _measurements(brief, unit)
    matched, positions = [], []
    for label, value in zip(visual["labels"], values):
        number = Decimal(str(value))
        candidates = [u for n, u in observations if n == number]
        if not candidates:
            raise ValueError("Charts need exact numbers from the brief. Use custom if absent")
        actual = next((u for u in candidates if u in names), None)
        if actual is None or (not unit and any(candidates)):
            raise ValueError("Use the exact units attached to the measurements. Never mix units")
        observations.remove((number, actual))
        matched.append(actual)
        if unit:
            # Reject a model swapping measurements between clearly named categories.
            prefix = rf"(?<![a-zA-Z0-9_]){re.escape(label)}\s*(?:[:：=]|的|为|是|占比为?|占|is)?\s*"
            suffix = r"\s*(?:" + "|".join(map(re.escape, names)) + r")(?![a-zA-Z])"
            pairs = list(re.finditer(prefix + "(" + NUMBER.pattern + ")" + suffix, brief))
            if len(pairs) == 1:
                source = Decimal(pairs[0][1].replace(",", "").replace("−", "-"))
                if number != source:
                    raise ValueError(f"Keep the measurement paired with {label!r}")
                positions.append(pairs[0].start())
    if visual["kind"] == "trend" and positions != sorted(positions):
        raise ValueError("Preserve the order of the time series")
    if unit:
        visual["unit"] = matched[0]


def _needs_compare(brief):
    if not COMPARE.search(brief):
        return False
    units = [unit for _, unit in _measurements(brief) if unit]
    return any(sum(u in group for u in units) >= 2 for group in UNITS)


def chart_groups(brief):
    # A line break between a metric and its values is common in pasted tables.
    start = None
    for clause in re.finditer(r"[^；;\n]+", brief):
        if not any(cue.search(clause[0]) for cue in (COMPARE, SHARE, TREND)) and not (
            METRIC.search(clause[0]) and sum(bool(unit) for _, unit in _measurements(clause[0])) >= 2
        ):
            continue
        if start is not None:
            text = brief[start : clause.start()]
            if sum(bool(u) for _, u in _measurements(text)) < 2:
                continue
            yield start, text
        start = clause.start()
    if start is not None:
        yield start, brief[start:]


def check_brief(brief):
    for _, text in chart_groups(brief):
        if SHARE.search(text) and not TREND.search(text) and not COMPARE.search(text):
            parts = [n for n, unit in _measurements(text) if unit in ("%", "％")]
            if len(parts) >= 2 and sum(parts) != 100:
                stated = re.search(
                    r"(?:合计|总计|总共|共计|\btotal\b)\s*[:：=]?\s*100(?:\.0+)?\s*[%％]", text, re.IGNORECASE
                )
                if not (stated and len(parts) > 2 and sum(parts) == 200):
                    raise ValueError("Shares must add up to exactly 100%. Supply every category explicitly")
    if not COMPARE.search(brief):
        return
    readings = [(n, u) for n, u in _measurements(brief) if u]
    if (
        re.search(r"没有给测量值|未提供数值|缺少数据|no measurements|no values", brief, re.IGNORECASE)
        and not readings
    ):
        raise ValueError("Comparison lacks measurements. Give at least two labeled values in one unit")
    if re.search(r"禁止换算|不要换算|no conversion|do not convert", brief, re.IGNORECASE):
        units = {next((group[0] for group in UNITS if unit in group), unit) for _, unit in readings}
        if len(units) > 1:
            raise ValueError(f"Comparison mixes units {sorted(units)}. Supply the values in the same unit")


def local_document(doc):
    if isinstance(doc, list):
        doc = {"sections": doc}
    if not isinstance(doc, dict) or not isinstance(doc.get("sections"), list):
        raise ValueError("Expected a JSON array of shots or an object containing sections")
    if doc.get("style", "auto") not in ("auto", "promo", "explainer"):
        raise ValueError("Set storyboard style to auto, explainer or promo")
    for index, item in enumerate(doc["sections"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"section_{index} must be an object")
        item.setdefault("id", f"section_{index}")
        if "visual" not in item and "kind" in item:
            fields = {
                "kind",
                "labels",
                "unit",
                "values",
                "icon",
                "detail",
                "payload",
                "reverse",
                "illustrative",
                "legs",
                "events",
                "icons",
            }
            item["visual"] = {k: item.pop(k) for k in list(item) if k in fields}
    return check_storyboard(doc, offline=True)


def check_storyboard(doc, expected=None, brief=None, offline=False, style=None):
    try:
        return _validate(doc, expected, brief, offline, style)
    except ValueError as exc:
        raise ValueError(f"Storyboard: {exc}") from exc


def _validate(doc, expected, brief, offline, style):
    previous = None
    previous_layout = None
    sections = check_sections(doc, expected)
    for section in sections:
        for key in ("lecture_lines", "animations"):
            lines = section.get(key, [])
            if not isinstance(lines, list):
                raise ValueError(f"{key} must be an array of strings")
            for line in lines:
                _text(line, key, 2000)
        visual = section.get("visual", {"kind": "custom"})
        if not isinstance(visual, dict):
            raise ValueError("visual must be an object")
        kind = visual.get("kind")
        if kind == "custom":
            if section.get("composition"):
                raise ValueError("Custom scenes already specify their own layout")
            previous = previous_layout = None
            if offline:
                raise ValueError(
                    f"{section['id']}: Offline or directed-only rendering needs {', '.join(LABEL_LIMITS)}, scene, squares or focus"
                )
            if not section.get("animations"):
                raise ValueError("custom needs at least one animation instruction")
            continue
        if isinstance(kind, str) and kind in LABEL_LIMITS:
            labels = visual.get("labels")
            low, high = LABEL_LIMITS[kind]
            if not isinstance(labels, list) or not low <= len(labels) <= high:
                raise ValueError(f"{section['id']}: {kind} needs {low} to {high} labels")
            labels = visual["labels"] = [_text(label, "label", 80) for label in labels]
            if kind != "route" and len(set(labels)) != len(labels):
                raise ValueError(f"{section['id']}: {kind} needs distinct labels")
            if kind == "stage":
                # No brief-substring check here: stage labels are the drawn
                # subject's own part names (root, canopy, trunk...), which a
                # short topic sentence never contains. Requiring substrings
                # made every non-trivial topic fail all retries. Structured
                # kinds (route, scene) still pin labels to the brief.
                if any(len(name) > 32 for name in labels):
                    raise ValueError("Use short stage names (32 characters or fewer)")
            elif kind in CHARTS:
                try:
                    _check_values(visual, len(labels), brief)
                except ValueError as exc:
                    raise ValueError(f"{section['id']}: {exc}") from exc
                if brief and re.search(
                    r"示例|演示数据|假设数据|举例|illustrative|example (?:data|values)", brief, re.IGNORECASE
                ):
                    visual["illustrative"] = True
                if not isinstance(visual.get("illustrative", False), bool):
                    raise ValueError("illustrative must be boolean")
            elif kind == "route":
                if not isinstance(visual.get("reverse", False), bool):
                    raise ValueError("reverse must be boolean")
                if brief:
                    _align_device_route(visual, brief)
                    labels = visual["labels"]
                if previous_layout == labels[::-1]:
                    visual.setdefault("reverse", True)
                payload = visual.get("payload", "data")
                if isinstance(payload, str) and re.search(r"\.(png|jpe?g|webp)$", payload, re.IGNORECASE):
                    payload = visual["payload"] = "image"
                check_payload(payload, brief)
        elif kind == "scene":
            visual = section["visual"] = normalize_scene(visual, brief)
        elif kind == "squares":
            legs = visual.get("legs")
            if (
                not isinstance(legs, list)
                or len(legs) != 2
                or not all(type(n) in (int, float) and 0 < n < 1e7 for n in legs)
            ):
                raise ValueError("squares requires two positive leg lengths")
            if brief and any(Decimal(str(n)) not in {v for v, _ in _measurements(brief)} for n in legs):
                raise ValueError("Use both leg lengths from the brief")
        elif kind == "focus":
            icon = _text(visual.get("icon"), "icon", 32).lower()
            visual["icon"] = icon if icon in SUBJECTS else subject_for(icon)
            if visual["icon"] not in SUBJECTS:
                raise ValueError(f"Choose a focus icon from {list(SUBJECTS)}, or use custom")
            detail = _text(visual.get("detail"), "detail", 120)
            context = f"{section['title']} {detail}"
            if (
                not offline
                and visual["icon"] == "screen"
                and re.search(r"代码|编程|\bcode\b", context, re.IGNORECASE)
            ):
                visual["icon"] = "code"
            if visual["icon"] in ("chip", "screen", "phone") and re.search(
                r"图片|照片|image|photo", context, re.IGNORECASE
            ):
                visual.setdefault("payload", "image")
            if visual.get("payload", "data") not in ("image", "data"):
                raise ValueError("focus payload must be image or data")
        else:
            raise ValueError(f"Unknown visual kind. Choose {', '.join(LABEL_LIMITS)}, scene, focus, squares or custom")
        allowed = (*allowed_layouts(visual), *(name for name, _, _ in motion_options(visual)))
        install(visual, section, allowed, required=kind == "stage", strict=offline and not brief)
        section.pop("design", None)
        section.pop("designs", None)
        check_composition(section.get("composition"), visual)
        signature = (json.dumps(visual, sort_keys=True), name_of(section.get("composition")))
        if signature == previous:
            raise ValueError("Two adjacent scenes repeat the same visual. Show the next state instead")
        previous_layout = None
        if kind == "route":
            previous_layout = visual["labels"][::-1] if visual.get("reverse") else visual["labels"]
        previous = signature
    kinds = {s.get("visual", {}).get("kind", "custom") for s in sections}
    if brief and style == "promo" and not kinds.intersection({"focus", "custom", "stage"}):
        raise ValueError("Promo needs a product close-up. Use focus for an action or result")
    if brief and _needs_compare(brief) and not kinds.intersection({"compare", "trend", "custom"}):
        raise ValueError("The brief asks to compare measurements. Put them in one compare shot")
    return doc


def _align_device_route(visual, brief):
    # Honor an explicit desktop-to-phone brief. Reviewed boards stay authoritative.
    if len(visual["labels"]) != 2 or not re.search(
        r"(?:电脑桌面|计算机桌面|desktop)[^，。,.;]{0,24}(?:到|在|on|to)\s*(?:(?:your|a|the)\s+)?(?:手机|phone|mobile)",
        brief,
        re.IGNORECASE,
    ):
        return
    labels = visual["labels"]
    phone = next((x for x in labels if re.search(r"手机|phone|mobile", x, re.IGNORECASE)), None)
    pc = next((x for x in labels if re.search(r"电脑|desktop|computer|\bPC\b", x, re.IGNORECASE)), None)
    if not phone or not pc or phone == pc:
        return
    if visual.get("payload") == "screen":
        visual.update(labels=[pc, phone], reverse=False)
    elif visual.get("payload") == "touch":
        visual.update(labels=[phone, pc], reverse=True)


def copy_key(text):
    return re.sub(r"[\s,，。.!！?？:：;；、→]+", "", text.casefold())


def summary_lines(title, visual, lines, seen=()):
    # Select whole sentences only: truncating a qualification can reverse a claim.
    labels = visual.get("labels", [])
    occupied = {copy_key(item) for item in [title, *labels, "".join(labels), visual.get("detail", "")]}
    chosen = []
    occupied.update(seen)
    budget = 96
    for line in lines:
        for sentence in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", line.strip()):
            text = " ".join(sentence.split())
            key = copy_key(text)
            if not key or key in occupied:
                continue
            cost = sum(2 if ord(c) > 255 else 1 for c in text)
            if cost <= min(68, budget):
                chosen.append(text)
                occupied.add(key)
                budget -= cost
                if len(chosen) == 2:
                    break
        if len(chosen) == 2:
            break
    return chosen


def _fact_action(section, spec):
    visual = section.visual
    kind = visual["kind"]
    check_composition(spec, visual)
    layout = spec.get("layout", "auto")
    method = kind
    arguments = {
        "scene": ("events",),
        "route": ("labels", "payload", "reverse"),
        "cycle": ("labels",),
        "layers": ("labels",),
        "squares": ("legs",),
        **{chart: ("labels", "values", "unit") for chart in CHARTS},
        "focus": ("icon", "detail", "payload"),
    }[kind]
    params = [f"{key}={visual[key]!r}" for key in arguments if key in visual]
    if kind in ("route", "cycle"):
        params.append(f"kinds={[subject_for(label) for label in visual['labels']]!r}")
    if kind == "focus":
        params.append(f"title={section.title!r}")
    if kind == "scene":
        icons = {label: visual.get("icons", {}).get(label, subject_for(label)) for label in actors(visual["events"])}
        params.append(f"icons={icons!r}")
    source, mixin = None, None
    if "technique" in spec:
        method = spec["technique"]
        source, mixin = TECHNIQUES[method], "MotionShots"
    elif kind == "scene" or layout in ("flow", "weave", "relay"):
        source, mixin = "graph", "GraphShots"
        method = {"route": "path_scene", "cycle": "loop_scene", "scene": "scene"}[kind]
    elif layout in ("tiles", "mosaic", "ribbon", "strata", "cutaway", "dissection", "balance", "inspect"):
        source, mixin, method = "alternatives", "VisualOptions", layout
    elif layout == "columns" and any(visual["values"]):
        method = "columns"
    elif kind in ("trend", "share", "cycle"):
        source, mixin = "figures", "FigureShots"
    return source, mixin, f"self.{method}({', '.join(params)})"


def directed_code(section, style, *, repairs=None, conservative=False, restore_motion=False):
    from prompts import base_class
    from fvtools.director import compile_design

    visual = section.visual or {}
    kind = visual.get("kind", "custom")
    if kind == "custom":
        return None
    spec = getattr(section, "composition", None) or {}
    check_composition(spec, visual)
    layout = spec.get("layout", "auto")
    if "design" in spec or kind == "stage":
        passages, fixes = compile_design(
            visual, spec.get("design", 1), conservative=conservative, title=section.title
        )
        if restore_motion:
            # A valid channel may have no visible effect (for example,
            # recoloring a hidden layer). Keep the submitted illustration
            # and its timing, and emphasize the whole active subject.
            for passage in passages:
                if "beats" not in passage:
                    continue
                moves = passage["beats"][0]["moves"]
                actor = next(iter(moves))
                move = moves[actor]
                root = {"parts": [move]} if "part" in move else move
                moves[actor] = dict(root, effect="highlight")
                fixes.append(dict(issue="static", beat=1, subject=actor, action="highlight"))
        if repairs is not None:
            repairs.extend(fixes)
    else:
        passages = [None]
    name = section.id.title().replace("_", "") + "Scene"
    title = section.title
    if kind in CHARTS:
        head, *rest = re.split(r"[:：]", title, maxsplit=1)
        if rest and head and all(str(v) in rest[0] for v in visual["values"]):
            title = head
        if visual.get("illustrative") and not re.search(r"示例|演示|example|illustrati", title, re.IGNORECASE):
            title += "（示例）" if re.search(r"[\u4e00-\u9fff]", title) else " (example)"
    summary = []
    if style == "explainer" and kind != "focus":
        summary = summary_lines(title, visual, section.lecture_lines, getattr(section, "prior_copy", ()))
    # Preserve full-size artwork for title-only clips, but keep a continuous
    # reading column across a narrated sequence even on a duplicate-only beat.
    rail = bool(summary or getattr(section, "prior_copy", ())) and kind != "focus" and style == "explainer"
    sources, lines = {"shots": "DirectedShots"}, []
    for passage in passages:
        if lines:
            lines.append("self.clear()")
        if passage is not None and "show" not in passage:
            source, mixin, action = "stage", "StageShots", f"self.stage({passage!r})"
        else:
            step = spec
            if passage:
                value = passage["show"]
                step = {"technique" if value in TECHNIQUES else "layout": value}
                lines.append(f"self.layout_name = {step.get('layout', 'auto')!r}")
            source, mixin, action = _fact_action(section, step)
        if source:
            sources[source] = mixin
        lines.append(
            f"self.setup_layout({title!r}, [], show_title={kind != 'focus'}, rail={rail}, summary={summary!r})"
        )
        lines.append(action)
    prompts = Path(__file__).resolve().parents[2] / "prompts"
    shots = "\n".join((prompts / f"{file}.py").read_text(encoding="utf-8") for file in sources)
    bases = ", ".join(reversed(sources.values()))
    script = "\n        ".join(lines)
    return f"""{shots}
{base_class}

class {name}({bases}, TeachingScene):
    promo = {style == "promo"}
    layout_name = {layout!r}
    reveal = {spec.get("reveal", "together")!r}

    def construct(self):
        {script}
"""


def apply_copy_edit(section, edit):
    from dataclasses import replace

    if not isinstance(edit, dict) or not edit.keys() <= {"title", "labels", "detail"}:
        raise ValueError("A text revision may not change the shot or data")
    visual = section.visual.copy()
    if "labels" in edit:
        if visual["kind"] not in ("route", "layers") or not isinstance(edit["labels"], list):
            raise ValueError("Labels cannot be revised for this kind of shot")
        if len(edit["labels"]) != len(visual["labels"]):
            raise ValueError("Revision changes the number of labels")
        visual["labels"] = edit["labels"]
    if "detail" in edit:
        if visual["kind"] != "focus":
            raise ValueError("Only focus shots have a detail")
        visual["detail"] = edit["detail"]
    title = edit.get("title", section.title)
    check_storyboard({"sections": [{"id": "section_1", "title": title, "visual": visual}]}, offline=True)
    for key in ("kind", "icon", "payload", "reverse"):
        if visual.get(key) != section.visual.get(key):
            raise ValueError("A text revision may not change the visual action")
    if "labels" in edit:
        old = section.visual["labels"]
        if visual["kind"] == "route" and list(map(subject_for, old)) != list(map(subject_for, edit["labels"])):
            raise ValueError("A label revision may not change the device")
        if any(label in old and label != old[i] for i, label in enumerate(edit["labels"])):
            raise ValueError("A text revision may not reorder the labels")
    for original, candidate in [
        (section.title, title),
        (section.visual.get("detail", ""), visual.get("detail", "")),
        *zip(section.visual.get("labels", []), visual.get("labels", [])),
    ]:
        if _measurements(original) != _measurements(candidate):
            raise ValueError("A text revision may not change numbers")
    return replace(section, title=title, visual=visual)
