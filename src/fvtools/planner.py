import json
import re
from decimal import Decimal
from itertools import islice, pairwise

from fvtools.acting import propose
from fvtools.composition import GOALS, allowed_layouts
from fvtools.motion import model_intent, ordered_views
from fvtools.events import normalize_scene, path_spans, payload_for, scene_from_brief
from fvtools.storyboard import (
    COMPARE,
    CYCLE,
    LABEL_LIMITS,
    METRIC,
    NUMBER,
    SHARE,
    TREND,
    UNITS,
    chart_groups,
    check_storyboard,
)
from fvtools.subjects import subject_for, subjects
from prompts.direction import requested_count


def read_json(text):
    # Accept fenced JSON or a leading explanation without evaluating model output.
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("A repeated JSON key would silently drop an action")
        return result

    decoder = json.JSONDecoder(object_pairs_hook=unique)
    if not isinstance(text, str):
        raise ValueError("Expected a JSON response")
    for start in islice(re.finditer(r"[\[{]", text), 64):
        try:
            value, _ = decoder.raw_decode(text, start.start())
        except (json.JSONDecodeError, RecursionError):
            continue
        if isinstance(value, (dict, list)):
            return value
    raise ValueError("No JSON object or array found")


def outline_document(value, brief):
    if isinstance(value, dict) and "sections" not in value and "title" in value:
        value = [value]
    if isinstance(value, list):
        value = {"sections": value}
    if not isinstance(value, dict) or not isinstance(value.get("sections"), list):
        raise ValueError("Expected a list of shots")
    value.setdefault("topic", " ".join(brief.split())[:500])
    value.setdefault("target_audience", "General")
    for i, item in enumerate(value["sections"], 1):
        if isinstance(item, dict):
            item.setdefault("id", f"section_{i}")
    return value


def _chart(brief, zh):
    # Require two or more explicitly named measurements, with the same unit.
    units = "|".join(map(re.escape, sorted((n for group in UNITS for n in group), key=len, reverse=True)))
    compare = COMPARE.search(brief)
    kind = "trend" if TREND.search(brief) else "share" if SHARE.search(brief) and not compare else "compare"
    rows = []
    for token in NUMBER.finditer(brief):
        suffix = re.match(rf"\s*({units})(?![a-zA-Z])", brief[token.end() :])
        if not suffix:
            continue
        prefix = brief[: token.start()].rstrip(" :：=")
        after = brief[token.end() + suffix.end() :]
        label_after = re.match(r"\s+(?:in|for|on)\s+([A-Za-z0-9_-]+)", after, re.IGNORECASE)
        if label_after:
            label = label_after[1]
        else:
            prefix = re.sub(
                r"(?:约为|等于|占比为|占比|占|为|是|的|\bis)\s*$", "", prefix, flags=re.IGNORECASE
            ).strip()
            period = re.search(
                r"\b(?:day|week|month|year|quarter|step|round|phase|run)\s+\d+$", prefix, re.IGNORECASE
            )
            last = re.split(r"[。，,、:：；;\s]|从|到|至|为|由|和|与|对比|比较|展示", prefix)[-1]
            if not rows and (match := METRIC.search(last)) and match.end() < len(last):
                last = last[match.end():]
            label = period[0] if period else last.strip()
        value = Decimal(token[0].replace(",", "").replace("−", "-"))
        if kind == "share" and value == 100 and re.search(r"合计|总计|总共|共计|\btotal\b", label, re.IGNORECASE):
            continue
        if not label or len(label) > 18 or value < 0:
            return
        rows.append((token.start(), label, int(value) if value == int(value) else float(value), suffix[1]))
    low, high = LABEL_LIMITS[kind]
    if not low <= len(rows) <= high or len({r[1] for r in rows}) != len(rows):
        return
    if not any(all(r[3] in group for r in rows) for group in UNITS):
        return
    title = re.search(
        r"[\w-]+\s+(?:rate|size|time|latency|throughput)s?\b|(?:单步|传输|请求|响应|执行|平均)?(?:耗时|时延|延迟|占用率|吞吐量|准确率|成功率|大小|带宽|耗电量)",
        brief,
        re.IGNORECASE,
    )
    heading = re.sub(r"^(?:show|compare|the|comparing|of|for)\s+", "", title[0], flags=re.IGNORECASE) if title else ""
    if kind == "trend":
        heading = (
            (heading + "趋势" if zh else (heading + " trend").strip()) if heading else ("变化趋势" if zh else "Trend")
        )
    elif kind == "share":
        match = re.search(
            r"(?:请求来源|流量来源|存储空间|市场|渠道|用户|支出|收入|成本|设备)(?:构成|占比|份额)", brief
        )
        heading = match[0] if match else ("各项占比" if zh else "Share of total")
    return (
        rows[0][0],
        heading or ("数据对比" if zh else "Comparison"),
        {"kind": kind, "labels": [r[1] for r in rows], "values": [r[2] for r in rows], "unit": rows[0][3]},
    )


def _loop(brief, zh):
    cue = CYCLE.search(brief)
    if not cue:
        return
    tail = re.split(r"[。;；!\n]|\.\s", brief[cue.end() :])[0].strip(" :：，,。.")
    labels = re.split(r"\s*(?:、|→|->|,|，)\s*", tail)
    if len(labels) >= 2 and labels[-1].casefold() == labels[0].casefold():
        labels.pop()
    if 3 <= len(labels) <= 4 and len(set(labels)) == len(labels) and all(0 < len(l) <= 28 for l in labels):
        title = (
            ("反馈闭环" if zh else "Feedback loop")
            if re.search(r"闭环|feedback", cue[0], re.IGNORECASE)
            else ("循环过程" if zh else "Cycle")
        )
        return cue.start(), title, {"kind": "cycle", "labels": labels}


def _ordered_layers(text):
    if re.search(r"自下而上|从下到上|bottom[ -]up", text, re.IGNORECASE):
        return []
    names = re.split(r"[、，,。]|以及|和|与|从上到下|依次|介绍|解释|里的|中的|是|包括|为|[:：]", text)
    return [m[1] for part in names if (m := re.match(r"^\s*([\w-]{1,8}层)(?:的|之间|$)", part))]


def _events(brief, zh):
    # Source statements take precedence over a model that reverses an operation or loses a measurement.
    if re.search(r"勾股|pythagor|直角三角形|right triangle", brief, re.IGNORECASE) and re.search(
        r"面积|正方形|square", brief, re.IGNORECASE
    ):
        numbers = [
            float(m[0].replace(",", ""))
            for m in NUMBER.finditer(brief)
            if not re.match(r"\s*(?:个?镜头|小节|shots?|scenes?)", brief[m.end() :], re.IGNORECASE)
        ]
        if len(numbers) == 3:
            a, b, c = sorted(numbers)
            if abs(a * a + b * b - c * c) < 1e-8:
                return [
                    (0, "三边上的正方形" if zh else "Squares on the three sides", {"kind": "squares", "legs": [a, b]})
                ]
    events = []
    loop = _loop(brief, zh)
    if loop:
        events.append(loop)
    # Independent chart instructions can share a brief without sharing units or a scale.
    for start, text in chart_groups(brief):
        chart = _chart(text, zh)
        if chart:
            pos, title, visual = chart
            events.append((start + pos, title, visual))
    layers = _ordered_layers(brief)
    if 2 <= len(layers) <= 4 and len(set(layers)) == len(layers):
        events.append((brief.index(layers[0]), "分层结构", {"kind": "layers", "labels": layers}))
    image = re.search(r"图片|图像|照片|\b(?:image|photo|picture)\b", brief, re.IGNORECASE)
    phrases = re.sub(r"\s+(?:and|then)\s+(?=(?:run|open|execute|save|edit)\b)", ",", brief, flags=re.IGNORECASE)
    for clause in re.finditer(r"[^，。！？,;；!\n]+", phrases):
        phrase = re.split(r"(?<!\d)\.\s+", clause[0])[-1].strip()
        phrase = re.sub(r"^(?:then|next|finally|show how to)\s+", "", phrase, flags=re.IGNORECASE)
        if re.search(r"不要|不能|不得|不应|请勿|\b(?:avoid|do not|never)\b", phrase, re.IGNORECASE):
            continue
        if re.search(r"为例$|for example$", phrase, re.IGNORECASE):
            continue
        if loop and CYCLE.search(phrase):
            continue
        items = subjects(phrase)
        devices = [
            (k, v) for k, v in items if k not in ("photo", "document", "code", "training", "inference", "attention")
        ]
        named = {}
        for kind, name in devices:
            named.setdefault(kind, name)
        kinds = list(named)
        pos = clause.start()
        if (
            "screen" in named
            and "phone" in named
            and re.search(r"桌面|屏幕|触控|键鼠|desktop|screen|input|tap|touch", phrase, re.IGNORECASE)
        ):
            touch = re.search(r"触控|点击|键鼠|tap|touch|input", phrase, re.IGNORECASE)
            title = (
                ("触控返回电脑" if zh else "Input returns to the computer")
                if touch
                else ("桌面传到手机" if zh else "Desktop to phone")
            )
            labels = [named["screen"], named["phone"]]
            if re.search(r"手机(?:屏幕|桌面)|phone screen", phrase, re.IGNORECASE):
                continue
            events.append(
                (
                    pos,
                    title,
                    {
                        "kind": "route",
                        "labels": labels[::-1] if touch else labels,
                        "payload": "touch" if touch else "screen",
                    },
                )
            )
        elif set(kinds) <= {"water", "cloud", "rain"} and re.search(
            r"下落|落下|涟漪|fall\w*|ripple\w*", phrase, re.I
        ):
            continue
        elif 2 <= len(kinds) <= 4 and re.search(
            r"从|经由?|传给|传到|发往|→|->|\b(?:from|via|to)\b", phrase, re.IGNORECASE
        ):
            labels = list(named.values())
            title = ("从" + labels[0] + "到" + labels[-1]) if zh else f"{labels[0]} to {labels[-1]}"
            material = payload_for(phrase)
            if material == "data" and image:
                material = "image"
            events.append((pos, title, {"kind": "route", "labels": labels, "payload": material}))
        elif re.search(
            r"写入|读取|读出|返回|留在|运行|执行|编辑|编写|打开|保存|\b(?:read|store|open|edit|run|execute|stay)\b",
            phrase,
            re.IGNORECASE,
        ):
            if not items:
                continue
            if "phone" in named and re.search(r"在手机|on (?:the |your )?phone", phrase, re.IGNORECASE):
                icon = "phone"
            elif "code" in dict(items) and "chip" not in named:
                icon = "code"
            else:
                icon = kinds[-1] if kinds else items[0][0]
            detail = re.split(r"[:：]", phrase)[-1].strip().rstrip(".")
            if re.search(r"镜头|宣传片|\b(?:shots?|scenes?|promo)\b", detail, re.IGNORECASE):
                continue
            if not detail or len(detail) > 48:
                continue
            title = next((word for kind, word in items if kind == icon), items[0][1])
            visual = {"kind": "focus", "icon": icon, "detail": detail}
            if image and icon in ("screen", "phone", "chip"):
                visual["payload"] = "image"
            events.append((pos, title, visual))
    return sorted(events, key=lambda e: e[0])


def _subject_actions(brief, zh):
    # Use only explicitly named actions or standard object behavior. Avoid unrelated props.
    names = dict(subjects(brief))
    if "agent" in names and "tool" in names and re.search(r"调用|call|invoke", brief, re.IGNORECASE):
        a, b = names["agent"], names["tool"]
        return [
            (0, "调用工具" if zh else "Call the tool", {"kind": "route", "labels": [a, b]}),
            (1, "接收结果" if zh else "Return the result", {"kind": "route", "labels": [b, a]}),
        ]
    if "flash" in names and re.search(r"原理|工作|存储|writes?|works?", brief, re.IGNORECASE):
        return [
            (
                0,
                names["flash"],
                {
                    "kind": "focus",
                    "icon": "flash",
                    "detail": "数据写入闪存单元" if zh else "Write to flash memory cells",
                },
            )
        ]
    if re.search(r"缓存|cache", brief, re.IGNORECASE):
        events = []
        for hit in re.finditer(r"未命中|命中|cache miss|cache hit", brief, re.IGNORECASE):
            miss = hit[0].lower() in ("未命中", "cache miss")
            if miss:
                labels = ["数据源", "缓存", "应用"] if zh else ["Origin", "Cache", "App"]
            else:
                labels = ["缓存", "应用"] if zh else ["Cache", "App"]
            title = ("缓存" + hit[0]) if zh else hit[0]
            events.append((hit.start(), title, {"kind": "route", "labels": labels}))
        if events:
            return events
    if "attention" in names and re.search(r"机制|原理|mechanism|works?", brief, re.IGNORECASE):
        return [
            (
                0,
                names["attention"],
                {
                    "kind": "focus",
                    "icon": "attention",
                    "detail": "不同位置的权重不同" if zh else "Weights vary by position",
                },
            )
        ]
    # Short, explicitly ordered actions can stand on their own as a process.
    if re.search(r"流程|步骤|process|workflow", brief, re.IGNORECASE):
        tail = re.split(r"[:,：，。]", brief)[-1].strip(" .。")
        labels = re.split(r"\s*(?:、|→|->)\s*", tail)
        if 2 <= len(labels) <= 4 and all(1 <= len(v) <= 18 for v in labels):
            return [(0, "处理流程" if zh else "Process", {"kind": "route", "labels": labels})]
    return []


def plan_from_objects(brief, beats, style):
    zh = bool(re.search(r"[\u4e00-\u9fff]", brief)) and not re.search(r"英文|英语|in English", brief, re.IGNORECASE)
    requested = requested_count(brief)
    # Parse explicit paths in their own sentence. Keep other actions and data in the
    # original order, without treating a later photo as an earlier request's payload.
    events, remainder = [], list(brief)
    for start, end in path_spans(brief):
        sentence = brief[start:end].strip(" .")
        if CYCLE.search(sentence):
            continue
        scene = scene_from_brief(sentence, zh)
        if scene:
            events.append((start, *scene))
            remainder[start:end] = " " * (end - start)
    events.extend(_events("".join(remainder), zh))
    events.sort(key=lambda e: e[0])
    if (
        not any(event[2]["kind"] in ("scene", "trend", "share", "compare", "cycle", "squares") for event in events)
        and beats
        and all(beat.get("events") for beat in beats)
        and re.search(r"分支|汇总|分头|分发|合流|分流|并发|\b(?:split|branch|merge|join|in parallel)\b", brief, re.I)
    ):
        # A recognized pair of endpoints alone can miss a named split in a prose description.
        events = []
    if not events:
        events = _subject_actions(brief, zh)
    count = requested or len(events) or len(beats)
    if count == 1 and len(events) == 2 and events[0][2]["kind"] == "route" and events[1][2]["kind"] == "focus":
        start, end = (row[2] for row in events)
        if len(start["labels"]) < 4 and re.search(
            r"写入|传给|保存到|\b(?:save|write|forward)\b", end["detail"], re.IGNORECASE
        ):
            labels = start["labels"] + [subjects(end["detail"])[-1][1]]
            title = f"从{labels[0]}到{labels[-1]}" if zh else f"{labels[0]} to {labels[-1]}"
            events = [(0, title, dict(start, labels=labels))]
    if (
        not events
        and (count == 2 or requested is None)
        and re.search(r"区别|差别|不同|从.+到|difference|versus|from.+to", brief, re.IGNORECASE)
    ):
        # Show an action for each side of a qualitative comparison, without inventing a metric.
        actions = [item for item in subjects(brief) if item[0] in ("training", "inference")]
        if len({kind for kind, _ in actions}) == len(actions) == 2:
            count = 2
            for kind, title in actions:
                details = {
                    "training": "更新模型参数" if zh else "Update model weights",
                    "inference": "使用已有参数计算输出" if zh else "Apply the learned weights",
                }
                events.append((0, title, {"kind": "focus", "icon": kind, "detail": details[kind]}))
    if (
        not events
        and (count == 1 or requested is None)
        and re.search(r"全注意力|长上下文.{0,12}注意力计算|full attention|dense attention", brief, re.IGNORECASE)
    ):
        count = 1
        events = [
            (
                0,
                "全注意力" if zh else "Full attention",
                {
                    "kind": "focus",
                    "icon": "attention",
                    "detail": "序列越长，位置配对越多" if zh else "Longer sequences create more pairs",
                },
            )
        ]
    if count == 1 and len(events) == 2 and all(e[2]["kind"] == "route" for e in events):
        start, end = (e[2] for e in events)
        if start["labels"][-1] == end["labels"][0] and len(start["labels"]) + len(end["labels"]) <= 5:
            labels = start["labels"] + end["labels"][1:]
            title = f"从{labels[0]}到{labels[-1]}" if zh else f"{labels[0]} to {labels[-1]}"
            events = [(0, title, dict(start, labels=labels))]
    if not events and not any(beat.get("events") for beat in beats):
        events = propose(brief, beats, zh, requested)
        if events:
            count = len(events)
    if len(events) != count:
        # For simple named processes the model can supply ordered nouns without any coordinates.
        events = []
        for beat in beats:
            title = beat["title"]
            if any(n[0] not in brief for n in NUMBER.finditer(title)):
                return
            if len(title) > 48 or (zh and not re.search(r"[\u4e00-\u9fff]", title)):
                return
            if beat.get("events"):
                graph = normalize_scene({"events": beat["events"]}, brief)
                events.append((0, beat["title"], graph))
                continue
            labels = beat.get("objects")
            if (
                not isinstance(labels, list)
                or not 2 <= len(labels) <= 4
                or not all(isinstance(label, str) and label.lower() in brief.lower() for label in labels)
            ):
                return
            if len(set(labels)) != len(labels) or any(
                subject_for(label) == "node" and re.search(r"画线|白线|文字|字幕|标题|重叠|坐标", label)
                for label in labels
            ):
                return
            if CYCLE.search(brief) and 3 <= len(labels) <= 4 and count == 1:
                events.append((0, title, {"kind": "cycle", "labels": labels}))
            elif all(re.search(r"层$|\blayer$", l, re.IGNORECASE) for l in labels):
                events.append((0, title, {"kind": "layers", "labels": labels}))
            elif re.search(r"从|到|经过|传输|变成|→|->|\b(?:from|via|to|send|through)\b", brief, re.IGNORECASE):
                events.append((0, title, {"kind": "route", "labels": labels}))
            else:
                return
    if len(events) == count and count > 1 and all(e[2] == events[0][2] for e in events):
        # A repeated full process can instead be presented one leg at a time.
        chain = events[0][2].get("labels", [])
        if events[0][2]["kind"] == "route" and len(chain) == count + 1:
            events = [
                (i, f"{a} → {b}", {"kind": "route", "labels": [a, b]}) for i, (a, b) in enumerate(pairwise(chain))
            ]
    if not events or len(events) != count:
        return
    sections = []
    product = re.search(r"\b([A-Z][a-zA-Z0-9-]+(?: [A-Z][a-zA-Z0-9-]+){0,2})\s*(?:把|让|将|支持)", brief)
    for i, (_, title, visual) in enumerate(events, 1):
        if product and style == "promo" and visual["kind"] == "focus":
            title = product[1]
        # Give a single, grounded narration cue to downstream tools even if the
        # generated prose introduces an unsupported number or causal claim.
        cue = visual.get("detail", title)
        sections.append({"id": f"section_{i}", "title": title, "visual": visual, "lecture_lines": [cue]})
        # When a model splits a single grounded event into several prose beats,
        # keep only a shared intention. Never align conflicting cues by position.
        if len(beats) == count or (count == 1 and beats):
            intent = model_intent(beats[i - 1])
            if count == 1 and any(model_intent(beat) != intent for beat in beats):
                intent = None
            if intent:
                sections[-1]["intent"] = intent
        if len(beats) == count:
            if visual["kind"] != "stage":
                for key in ("design", "designs"):
                    if key in beats[i - 1]:
                        sections[-1][key] = beats[i - 1][key]
            hint = beats[i - 1].get("composition")
            if isinstance(hint, dict) and hint.get("emphasis") in tuple(GOALS):
                sections[-1]["composition"] = {"emphasis": hint["emphasis"]}
        if count == 1 and visual["kind"] != "stage":
            ordered = ordered_views(brief, visual, allowed_layouts(visual))
            if ordered:
                sections[-1].pop("designs", None)
                sections[-1]["design"] = ordered
    return check_storyboard({"sections": sections}, count, brief, style=style)
