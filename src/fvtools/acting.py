"""Recover named motion from a brief or short model answer without inventing facts."""

import re
from copy import deepcopy

from fvtools.choreography import install, proposals, recover_art
from fvtools.contacts import joint_action
from fvtools.illustrations import TERMS, identity, substantial
from fvtools.parts import attach_parts, whole_objects

# Verbs are composable. There is no mapping from a topic to a scene.
VERBS = [
    (r"越转越快|加速旋转|spin[s]? faster|accelerat\w*", {"turn": 720}),
    (r"旋转|转动|自转|转起来|\b(?:rotat\w*|spin\w*|turns?)\b", {"turn": 360}),
    (r"弯下|弯曲|弯腰|低头|俯下|bend\w*|lower\w*", {"turn": 36}),
    (r"张开|舒展|展开|绽放|开花|拼装|组装|组合|搭建|assemble\w*|bloom\w*|unfold\w*|open\w*", "assemble"),
    (r"对折|折起|合拢|折叠|\bfold\w*|close\w*", {"stretch": [0.32, 1]}),
    (r"飘走|飞散|分离|散开|解体|飘散|dispers\w*|scatter\w*", "scatter"),
    (r"熄灭|暗下|dim\w*|goes out", {"color": "slate"}),
    (r"绕行|回旋|盘旋|兜圈|circle\w*", {"turn": 360, "via": [48, -25]}),
    (r"上升|升起|升空|飞起|上浮|向上|浮起|抬起|夹起|提起|rise\w*|rising|lift\w*|float\w* up", "rise"),
    (r"落下|下落|降落|坠落|下降|向下|掉落|沉下|下潜|fall\w*|drop[s]?\b|descend\w*|dives?\b", "fall"),
    (r"起伏|波动|摇晃|摆动|摇摆|摇动|sway\w*|bob\w*|swing\w*|tilt\w*", "tilt"),
    (r"向左|左移|move\w* left", {"by": [-32, 0]}),
    (r"向右|向前|右移|前进|move\w* (?:right|forward)", {"by": [32, 0]}),
    (r"飞过|掠过|飞向|飞行|滑过|fly\w*|flies|glid\w*", "fly"),
    (r"靠近|接近|靠拢|approach\w*", "approach"),
    (r"扩散|放大|膨胀|变大|生长|长大|长高|grow\w*|expand\w*|zoom in", "zoom"),
    (r"缩小|变小|收缩|收拢|shrink\w*|contract\w*|zoom out", "shrink"),
    (r"涟漪|泛起|波纹|波浪|ripple\w*|wave\w*", "wave"),
    (r"脉冲|闪烁|跳动|眨眼|pulse\w*|pulsing|blink\w*", "pulse"),
    (r"弹起|跳跃|反弹|bounce\w*|jump\w*", "bounce"),
    (r"扫描|扫过|扫动|scan\w*|sweep\w*", "scan"),
    (r"点亮|亮起|变亮|发光|亮灯|高亮|light\w* up|glow\w*|highlight\w*", "highlight"),
    (r"消失|淡出|离开|disappear\w*|fade out", "exit"),
]
ACTION = re.compile("|".join(f"(?P<v{i}>{p})" for i, (p, _) in enumerate(VERBS)), re.IGNORECASE)
SWAP = re.compile(r"交换位置|互换|交错|对调|擦肩|swap|exchange (?:places|positions)|cross paths", re.IGNORECASE)
ORBIT = re.compile(r"环绕|绕.+转|公转|\borbit(?:s|ing)?\b|revolv\w* around", re.IGNORECASE)
NEGATIVE = re.compile(r"不要|禁止|不能|避免|不许|请勿|别让|do not|avoid|never", re.IGNORECASE)
COMPONENTS = {"塔身", "叶片", "风车叶片", "灯臂", "底座", "灯罩", "花心"}


def find_actors(text):
    """Use nouns directly attached to a motion verb when no object list is available."""
    names = []
    for segment in re.split(r"[，、,。；;.!?！？\n]", text):
        if NEGATIVE.search(segment):
            continue
        verb = ACTION.search(segment)
        found = [
            m[0]
            for m in TERMS.finditer(segment)
            if not verb or not re.search(r"\blike\b|如同|仿佛|好像", segment[verb.end() : m.start()], re.IGNORECASE)
        ]
        if not found and verb:
            prefix = re.split(
                r"(?:展示|演示|描绘|表现|画出|看到|画一个|画一只|镜头|个镜|随后|然后|让|使|一只|一个|一颗|一朵|一片|一枚|一艘|一辆|一架|一根|一扇|\b(?:show|then|the|an?)\b)",
                segment[: verb.start()],
                flags=re.IGNORECASE,
            )[-1].strip()
            prefix = re.sub(r"^(下面的|旁边的|一张)", "", prefix)
            prefix = re.split(r"怎样|如何|(?:在|从|沿)[^，。]{1,12}$", prefix)[0]
            prefix = re.sub(
                r"(?:缓慢|慢慢|不断|逐渐|快速|突然|轻轻|一直|先|开始|正在|来回|slowly|gently|quickly)$",
                "",
                prefix,
                flags=re.IGNORECASE,
            ).strip()
            if re.fullmatch(r"[\u4e00-\u9fff]{1,8}|[a-zA-Z]+(?: [a-zA-Z]+)?", prefix):
                if prefix not in ("同时", "原地", "随后", "继续", "再", "并", "逐步", "最后", "然后", "下面", "旁边"):
                    found = [prefix]
        names.extend(found)
    if any(identity(n) in ("lamp", "windmill", "flower") for n in names):
        names = [n for n in names if n not in COMPONENTS]
    for noun, alias in (("花瓣", "花朵"), ("水面", "涟漪")):
        if noun in names and alias in names:
            names.remove(alias)
    return whole_objects(list(dict.fromkeys(names)))[:6]


def _grounded(shot, brief):
    names = shot.get("objects")
    if not isinstance(names, list) or not 1 <= len(names) <= 6:
        return []
    if not all(isinstance(n, str) and 0 < len(n.strip()) <= 32 and n.casefold() in brief.casefold() for n in names):
        return []
    return names if len(set(names)) == len(names) else []


def _movement(text, names):
    """Assign each verb to the last named actor in its clause, in reading order."""
    ordered = []
    subject = None
    pattern = re.compile("|".join(map(re.escape, sorted(names, key=len, reverse=True))), re.IGNORECASE)
    for phrase in re.split(r"[,，。；;.!?！？\n]", text):
        if NEGATIVE.search(phrase):
            continue
        mentions = list(pattern.finditer(phrase))
        for verb in ACTION.finditer(phrase):
            prior = [m for m in mentions if m.end() <= verb.start()]
            if len(prior) > 1 and re.search(
                r"从|\bfrom\b", phrase[prior[0].end() : prior[-1].start()], re.IGNORECASE
            ):
                prior = prior[:1]
            if prior:
                subject = next(n for n in names if n.casefold() == prior[-1][0].casefold())
            elif len(names) == 1:
                subject = names[0]
            elif mentions and subject is None:
                subject = next(n for n in names if n.casefold() == mentions[0][0].casefold())
            if not subject:
                continue
            move = VERBS[int(verb.lastgroup[1:])][1]
            if move == "fly":
                move = {"to": [17 if names.index(subject) else 83, 34], "via": [50, 2]}
            elif move == "approach":
                move = {"to": [54 if names.index(subject) else 46, 44], "via": [53, 5]}
            elif move == "scan" and identity(subject) == "radar":
                move = {"turn": 360}
            elif move == "wave" and ordered and ordered[-1] == (subject, move):
                continue
            if (
                re.search(r"夹起|提起|抬起|lift", verb[0], re.IGNORECASE)
                and mentions
                and mentions[-1].start() >= verb.end()
            ):
                subject = next(n for n in names if n.casefold() == mentions[-1][0].casefold())
            ordered.append((subject, move))
            if re.match(r"\s*(?:两次|两下|twice)", phrase[verb.end() :], re.IGNORECASE):
                ordered.append((subject, move))
    return ordered


def interpret(text, names):
    if not names:
        return
    if len(names) == 2 and SWAP.search(text):
        a, b = names
        return {"start": {a: [20, 50], b: [80, 50]}, "beats": [{a: [80, 50], b: [20, 50], "seconds": 3.2}]}
    if len(names) == 2 and ORBIT.search(text):
        a, b = names
        if text.casefold().find(b.casefold()) < text.casefold().find(a.casefold()):
            a, b = b, a
        paths = [([50, 10], [16, 10]), ([84, 50], [84, 10]), ([50, 90], [84, 90]), ([16, 50], [16, 90])]
        beats = []
        for dest, via in paths:
            beat = {a: {"to": dest, "via": via}, "seconds": 1.1, "ease": "linear"}
            if re.search(r"自转|rotat\w*|spin\w*", text, re.IGNORECASE):
                beat[b] = {"turn": 25}
            beats.append(beat)
        return {"start": {a: [16, 50], b: [50, 50]}, "size": {a: 0.37, b: 0.56}, "beats": beats}
    actions = _movement(text, names)
    if not actions:
        return
    beats = []
    parallel = re.search(r"同时|一边|一起|并且|相向|\bwhile\b|\btogether\b|simultaneous", text, re.IGNORECASE)
    for name, move in actions[:16]:
        if (
            move == "assemble"
            and beats
            and beats[-1]["moves"].get(name) == move
            and not re.search(r"再次|重复|again", text, re.IGNORECASE)
        ):
            continue
        if parallel and beats and name not in beats[-1]["moves"]:
            beats[-1]["moves"][name] = move
        else:
            beat = {"moves": {name: move}, "seconds": 1.55}
            if move == {"turn": 720}:
                beat.update(seconds=3.6, ease="in")
            elif move == {"turn": 360}:
                beat.update(seconds=2.7, ease="linear")
            beats.append(beat)
    return {"beats": beats}


def fragments(brief, count):
    if count == 1:
        return [brief]
    groups = [s.strip() for s in re.split(r"[。；;！!]|\.\s+|\n", brief) if s.strip()]
    groups = [s for s in groups if ACTION.search(s) or ORBIT.search(s) or SWAP.search(s)]
    return groups if len(groups) == count else []


def _ground_motion(design, text, names):
    """Preserve explicit final states even for an otherwise valid animation."""
    if re.search(r"对折|折成|fold in half", text, re.IGNORECASE):
        changes = [m for b in design["beats"] for m in b["moves"].values()]
        if not any(m.keys() & {"vertices", "parts", "stretch"} for m in changes):
            return False
    for name in names:
        track = [b["moves"][name] for b in design["beats"] if name in b["moves"]]
        # A positive y offset moves DOWN. A common bad response inverts a
        # clearly stated lift. Keep the original actor and recover its action.
        first_y = next((m["by"][1] for m in track if "part" not in m and m.get("by", [0, 0])[1]), 0)
        if first_y > 0 and re.search(re.escape(name) + r"\s*(?:抬起|升起|上升|升空|rises?\b)", text, re.IGNORECASE):
            return False
        if name in design["art"]:
            continue
        if re.search(r"固定|留在原地|stays? (?:fixed|still)|stationary", text, re.IGNORECASE):
            if identity(name) in ("windmill", "arm", "lamp"):
                for move in track:
                    if move.get("turn"):
                        for key in ("to", "via", "by", "scale", "stretch"):
                            move.pop(key, None)
        if identity(name) in ("arm", "lamp") and re.search(r"弯下|弯曲|bend\w*", text, re.IGNORECASE):
            if abs(sum(m.get("turn", 0) for m in track)) > 90:
                return False
        if re.search(r"(?:脉冲|闪烁|跳动)两次|pulse\w* twice", text, re.IGNORECASE):
            pulses = [m for m in track if m.get("effect") == "pulse"]
            if pulses and len(pulses) != 2:
                return False
    if len(names) != 2:
        return True
    a, b = names
    if SWAP.search(text) and not re.search(r"回到|返回|再换|往返|return|back again", text, re.IGNORECASE):
        start = design["start"]
        start.setdefault(a, [20, 50])
        start.setdefault(b, [80, 50])
        positions = dict(start)
        axis = max((0, 1), key=lambda i: abs(start[a][i] - start[b][i]))
        for i, beat in enumerate(design["beats"]):
            for k, m in beat["moves"].items():
                if "to" in m and "part" not in m:
                    positions[k] = m["to"]
                if "by" in m and "part" not in m:
                    positions[k] = [u + v for u, v in zip(positions[k], m["by"])]
            if (positions[a][axis] - positions[b][axis]) * (start[a][axis] - start[b][axis]) < 0:
                for k, other in ((a, b), (b, a)):
                    m = beat["moves"].setdefault(k, {})
                    m.pop("by", None)
                    m["to"] = start[other]
                beat["seconds"] = max(beat["seconds"], 2.6)
                design["beats"] = design["beats"][: i + 1]
                return True
        return False
    if ORBIT.search(text):
        return sum("to" in move or "by" in move for beat in design["beats"] for move in beat["moves"].values()) >= 3
    return True


def _stage_flight(design, names, text):
    """Reserve the stated upper lane for an overflight, keeping the ground actor still."""
    if not re.search(r"右上方|左上方|upper (?:right|left)|top (?:right|left)", text, re.IGNORECASE):
        return
    for name in names:
        if not re.search(re.escape(name) + r"[^，,。；;.!?]{0,18}(?:飞过|掠过|fly|flies|glide)", text, re.IGNORECASE):
            continue
        right = re.search(r"右上方|(?:top|upper) right", text, re.IGNORECASE)
        design.setdefault("start", {})[name] = [90 if right else 10, 12]
        design.setdefault("size", {})[name] = 0.45
        for other in names:
            if other != name:
                design["start"].setdefault(other, [50, 73])
                design["size"].setdefault(other, 0.86)
                for step in design["beats"]:
                    change = step.get("moves", step).get(other)
                    if isinstance(change, dict) and not change.keys() & {"to", "by", "part"}:
                        change.pop("via", None)
        active = [b for b in design["beats"] if name in b.get("moves", b)]
        for i, beat in enumerate(active, 1):
            fraction = i / len(active)
            moves = beat.get("moves", beat)
            if not isinstance(moves[name], dict) or "part" in moves[name]:
                continue
            moves[name].pop("by", None)
            moves[name]["to"] = [90 - 80 * fraction if right else 10 + 80 * fraction, 12]
            moves[name]["via"] = [moves[name]["to"][0] + (40 if right else -40) / len(active), 4]
            beat.update(seconds=max(beat["seconds"], 2.9 / len(active)), ease="linear")
        break


def _second_reading(visual, text):
    """Derive another performance from the actual tracks, never from a topic ID."""
    if len(visual["designs"]) != 1:
        return
    other = deepcopy(visual["designs"][0])
    beats = other["beats"]
    cast = [name for beat in beats for name in beat["moves"]]
    ordered = re.search(r"先|然后|再|随后|接着|最后|依次|之后|before|after|then|finally", text, re.IGNORECASE)
    moves, start = beats[0]["moves"], other["start"]
    if (
        len(beats) == 1
        and len(cast) == 2
        and all(k in start for k in cast)
        and start[cast[0]][1] == start[cast[1]][1]
        and all(moves[k] == {"to": start[other_key]} for k, other_key in zip(cast, cast[::-1]))
    ):
        # Transform a direct exchange into one continuous pass on opposing
        # curves. Both versions keep the original actors and final positions.
        for key, y in zip(cast, (-12, 112)):
            moves[key]["via"] = [[start[key][0], y], [moves[key]["to"][0], y]]
            other["size"][key] = min(0.5, other["size"].get(key, 1))
    elif (
        not ordered
        and len(beats) > 1
        and len(cast) == len(set(cast))
        and all(len(beat["moves"]) == 1 for beat in beats)
    ):
        other["beats"] = [
            {
                "moves": {k: m for b in beats for k, m in b["moves"].items()},
                "seconds": max(b["seconds"] for b in beats),
                "ease": "smooth",
            }
        ]
    elif len(beats) < 16 and not any(
        m.get("effect") in ("assemble", "scatter") for beat in beats for m in beat["moves"].values()
    ):
        # An assembly view explains which parts belong to the moving subject.
        # End at the exact starting pose before the underlying motion starts.
        opening = {name: {"effect": "assemble"} for name in beats[0]["moves"]}
        beats.insert(0, {"moves": opening, "seconds": 1.25, "ease": "smooth"})
    else:
        return
    visual["designs"].append(other)


def stage_from(text, shot, zh, original=None):
    if re.search(
        r"对比|占比|比较|趋势|步骤|流程|分发|汇总|面积|\b(?:compare|versus|trend|share|process|proof)\b",
        text,
        re.IGNORECASE,
    ):
        return
    if re.search(r"\d[\d.,]*\s*(?:%|％|ms|秒|毫秒|GB|MB|fps)", text, re.IGNORECASE):
        return
    grounded = _grounded(shot, original or text)
    fallback = find_actors(text)
    if not grounded and not shot.get("objects") and proposals(shot):
        grounded = fallback
    if not grounded and not fallback:
        return
    # Parts of a named machine should stay on that machine, even if a weak
    # answer promoted each part to a separate object.
    if grounded and fallback and set(grounded).intersection(COMPONENTS) and set(grounded) != set(fallback):
        grounded = []
    names = grounded or fallback
    visual = {"kind": "stage", "labels": names}
    if grounded:
        install(visual, shot, ())
    designs = [d for d in visual.get("designs", []) if _ground_motion(d, text, names)]
    if designs and fallback and interpret(text, fallback):
        # Once weak artwork is replaced, local indices lose their meaning.
        # Prefer the subject's own action over replaying arbitrary joints on
        # the replacement. Retain the best drawing separately below.
        designs = [
            d
            for d in designs
            if not any(
                ("part" in m or "parts" in m) and not substantial(d["art"].get(k, []))
                for b in d["beats"]
                for k, m in b["moves"].items()
            )
        ]
    if not designs and fallback and set(fallback) != set(names):
        names = visual["labels"] = fallback
        grounded = []
    if not designs and not grounded and NEGATIVE.search(text):
        return
    joint = joint_action(text, names, designs, zh)
    if joint:
        title, name, design = joint
        visual = {"kind": "stage", "labels": [name], "designs": [design]}
        install(visual, {}, (), required=True)
        _second_reading(visual, text)
        return title, visual
    inferred = interpret(text, names)
    if not inferred and grounded and isinstance(shot.get("action"), str):
        inferred = interpret(shot["action"], names)
    if not designs and not inferred:
        return
    if inferred and len(designs) < 8:
        # Retain model-authored geometry for the independent reading of the brief.
        if designs:
            inferred["art"] = designs[0]["art"]
        elif isinstance(proposals(shot), list) and proposals(shot):
            inferred["art"] = recover_art(proposals(shot)[0], names)
        if not designs:
            attach_parts(inferred, names, text)
        designs.append(inferred)
    for design in designs:
        _stage_flight(design, names, text)
    visual["designs"] = designs
    install(visual, {}, (), required=True)
    if "designs" not in shot:
        _second_reading(visual, text)
    title = shot.get("title", "") if grounded else ""
    if (
        not isinstance(title, str)
        or not title
        or len(title) > 48
        or not title.isprintable()
        or any(n not in text for n in re.findall(r"\d+(?:\.\d+)?", title))
        or (zh and not re.search("[\u4e00-\u9fff]", title))
    ):
        title = ("与" if zh else " and ").join(names[:2])
        if 2 < len(names) <= 4:
            together = ("、" if zh else ", ").join(names)
            if len(together) <= 38:
                title = together
    if len(names) == 2 and ORBIT.search(text) and not all(n.casefold() in title.casefold() for n in names):
        title = f"{names[0]}环绕{names[1]}" if zh else f"{names[0]} orbits {names[1]}"
    return title, visual


def propose(brief, beats, zh, requested):
    count = requested or len(beats) or 1
    if beats and len(beats) != count:
        beats = []
    pieces = fragments(brief, count)
    if not pieces and not beats:
        return []
    result = []
    for i in range(count):
        text = pieces[i] if pieces else brief
        shot = beats[i] if beats else {}
        if not pieces and not proposals(shot):
            return []
        entry = stage_from(text, shot, zh, brief)
        if not entry:
            return []
        result.append((i, *entry))
    return result
