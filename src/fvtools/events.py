import re

from fvtools.subjects import SUBJECTS, STEPS

# An event names participants and a change. Positions and paths belong to the renderer.
MATERIALS = {
    "image": r"图片|照片|相片|图像|\b(?:photo|image|picture|png|jpg)\b",
    "parcel": STEPS["parcel"],
    "document": r"文件|文档|发票|申请表|稿件|报销单|\b(?:file|document|invoice|manuscript)\b",
}
PAYLOADS = ("data", "screen", "touch", *MATERIALS)
MAX_ACTORS = 8
MAX_EVENTS = 12


def payload_for(text):
    return next((key for key, pattern in MATERIALS.items() if re.search(pattern, text, re.IGNORECASE)), "data")


def check_payload(payload, brief):
    if payload not in PAYLOADS:
        raise ValueError(f"Unsupported payload, use one of {PAYLOADS}")
    if brief and payload in MATERIALS and not re.search(MATERIALS[payload], brief, re.IGNORECASE):
        raise ValueError(f"The brief mentions no {payload}. Use data for requests")


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 50 or not value.isprintable():
        raise ValueError("Use a single-line object name of 1–50 characters")
    return value.strip()


def participants(value):
    if not isinstance(value, list):
        value = [value]
    names = [_name(name) for name in value]
    if not names or len(names) > 4 or len(set(names)) != len(names):
        raise ValueError("A transfer needs 1–4 distinct objects on each side")
    return names


def normalize_scene(visual, brief=None):
    events = visual.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_EVENTS:
        raise ValueError(f"A scene needs 1–{MAX_EVENTS} ordered events")
    objects, steps = {}, []
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Each event needs from and to, or focus")
        if set(event) == {"focus"}:
            name = _name(event["focus"])
            objects[name] = None
            steps.append({"focus": name})
            continue
        if not {"from", "to"} <= event.keys() <= {"from", "to", "payload"}:
            raise ValueError("Use only from, to and optional payload for a transfer")
        senders, receivers = participants(event["from"]), participants(event["to"])
        if set(senders).intersection(receivers) or min(len(senders), len(receivers)) != 1:
            raise ValueError("Use separate events for self-links or many-to-many transfers")
        payload = event.get("payload", "data")
        check_payload(payload, brief)
        objects.update(dict.fromkeys(senders + receivers))
        steps.append({"from": senders, "to": receivers, "payload": payload})
    if not 2 <= len(objects) <= MAX_ACTORS:
        raise ValueError(f"Use 2–{MAX_ACTORS} objects per scene. Split larger systems into shots")
    if brief and any(name.casefold() not in brief.casefold() for name in objects):
        raise ValueError("Copy scene participants from the brief")
    icons = visual.get("icons", {})
    if not isinstance(icons, dict) or any(
        name not in objects or icon not in (*SUBJECTS, *STEPS, "node") for name, icon in icons.items()
    ):
        raise ValueError("Assign known icons only to named participants")
    return {"kind": "scene", "events": steps, **({"icons": icons} if icons else {})}


def actors(events):
    names = {}
    for event in events:
        group = [event["focus"]] if "focus" in event else event["from"] + event["to"]
        names.update(dict.fromkeys(group))
    return list(names)


def path_spans(brief):
    # Semicolon-separated arrows can share stations. Keep any adjacent chart
    # or product action outside that path, even when it shares a sentence.
    current = None
    for part in re.finditer(r"[^。；;\n]+?(?=。|；|;|\.\s|\n|$)", brief):
        start, end = part.span()
        if current:
            a, b = current
            if (
                re.fullmatch(r"\s*[;；]\s*", brief[b:start])
                and re.search(r"→|->", brief[a:b])
                and re.search(r"→|->", part[0])
            ):
                current = (a, end)
                continue
            yield current
        current = (start, end)
    if current:
        yield current


def _fan(brief):
    # Only infer simultaneous transfers from explicit send/receive verbs.
    cn = re.search(
        r"(?:从|由|[:：，。；;]|^)\s*(?:让|演示|展示|说明|画出)?([\w-]{1,18}?)(?:把|将)?(?:请求|消息|数据|图片|照片)?(?:同时|并行|分别)"
        r"(?:发送给|发给|分发给|发往|传给|传到|发送到|分发到|送到|发到)"
        r"([\w、-]+?)(?=[，,。；;\n]|然后|再|最后|$)"
        r"(?:[，,]?\s*(?:然后|再|最后)?(?:(?:将|把)?(?:结果|响应|数据))?(?:汇总到|汇聚到|合并到|返回给|回到)([\w-]{1,18}))?",
        brief,
    )
    if cn:
        actor = re.sub(r"^(?:请|用[一1]个?镜头|展示|表现|演示|说明|画出|让)+", "", cn[1])
        return actor, re.split(r"、|以及|和|与", cn[2]), cn[3]
    en = re.search(
        r"(?:^|[.:;]\s*)(?:the |a )?([\w-]+) (?:sends?|fans? out|routes?|forwards?)"
        r" (?:the |a )?(?:data |request |image |photo )?to (?:both )?"
        r"((?:[\w-]+, ){0,2}[\w-]+,? and [\w-]+)(?: in parallel| simultaneously)?"
        r"(?:,? (?:then )?(?:the )?(?:results? )?(?:merge|join|converge|return|combine)s? (?:at|in|to) (?:the )?([\w-]+))?"
        r"(?=[.;\n]|$)",
        brief,
        re.IGNORECASE,
    )
    if en:
        return en[1], re.split(r",? and |, ", en[2], flags=re.IGNORECASE), en[3]


def scene_from_brief(brief, zh):
    # A compact notation also works for unfamiliar subjects: X -> [Y,Z] -> W.
    payload = payload_for(brief)
    fan = _fan(brief)
    if fan:
        source, branches, target = fan
        if len(branches) >= 2:
            records = [{"from": source, "to": branches, "payload": payload}]
            if target:
                records.append({"from": branches, "to": target})
            heading = (
                ("并行处理与汇总" if zh else "Split and join")
                if target
                else ("并行分发" if zh else "Parallel dispatch")
            )
            return heading, normalize_scene({"events": records}, brief)
    if not re.search(r"→|->", brief):
        return
    paths = [p for p in re.split(r"[；;\n。]", brief) if re.search(r"→|->", p)]
    events = []
    for path in paths:
        path = re.split(r"[:：]", path)[-1].strip(" .")
        if re.search(r"\d\s*(?:ms|毫秒|秒|KB|GB|MB|%|％)|趋势|走势|对比|比较", path):
            return
        chain = re.split(r"\s*(?:→|->)\s*", path)
        groups = []
        for term in chain:
            term = term.strip()
            if term.startswith(("[", "［", "【")) != term.endswith(("]", "］", "】")):
                raise ValueError("Enclose a complete group, e.g. [A,B]")
            names = [s.strip() for s in re.split(r"[+、,，]", term.strip(" []［］【】"))]
            if not all(re.fullmatch(r"[\w ./-]{1,32}", s) for s in names):
                return
            groups.append(names)
        for senders, receivers in zip(groups, groups[1:]):
            events.append({"from": senders, "to": receivers, "payload": payload})
    if events:
        visual = normalize_scene({"events": events}, brief)
        branched = any(max(len(e["from"]), len(e["to"])) > 1 for e in visual["events"])
        if not branched and len(paths) == 1 and len(events) < 4 and len(actors(visual["events"])) == len(events) + 1:
            labels = actors(visual["events"])
            heading = f"从{labels[0]}到{labels[-1]}" if zh else f"{labels[0]} to {labels[-1]}"
            return heading, {"kind": "route", "labels": labels, "payload": payload}
        heading = ("并行路径" if zh else "Parallel paths") if branched else ("传递路径" if zh else "Transfers")
        return heading, visual
