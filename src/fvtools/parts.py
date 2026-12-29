"""Attach visible parts to a subject recovered from prose.

This layer supplies missing artwork and local pivots only. The model or the
verb reader still owns the order, duration, destinations and concurrency.
"""

import re
from copy import deepcopy

from fvtools.illustrations import bar, identity, oval, poly, radial, substantial


def whole_objects(names):
    """Keep parts inside their inferred parent instead of creating another actor."""
    if len(names) >= 2:
        for owner, part in (
            (r"花$|blossom|bloom", r"花瓣|petals?"),
            (r"苗|树|plant|tree", r"绿叶|叶子|leaves"),
            (r"车$|\bcar\b|\brobot\b", r"车轮|轮胎|\bwheels?\b"),
            (r"火箭|\brocket\b", r"尾焰|火焰|\b(?:jet|flame|thruster)s?\b"),
            (r"太阳|sun\b", r"光芒|光线|rays?"),
        ):
            if re.search(owner, names[0], re.IGNORECASE):
                return [names[0], *(n for n in names[1:] if not re.search(part, n, re.IGNORECASE))]
    return names


def amount(text, part, default):
    match = re.search(
        r"(两|二|三|四|五|六|七|八|九|十|two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)"
        r"(?:[片根条个只]|[\s-]+)(?:[a-zA-Z]+ |[红白蓝绿紫金黄]色?){0,2}(?:" + part + ")",
        text,
        re.IGNORECASE,
    )
    if not match:
        return default
    count = match[1].lower()
    words = "two three four five six seven eight nine ten".split()
    if count.isnumeric() and count.isascii():
        return int(count)
    if count in words:
        return 2 + words.index(count)
    return 2 + "二三四五六七八九十".index(count.replace("两", "二"))


def illustrate(text):
    """Construct back-to-front groups with stable names for further animation."""

    def has(pattern):
        return re.search(pattern, text, re.IGNORECASE)

    art, joints = {}, {}
    red = has(r"红色?|red\b")
    blue = has(r"蓝色?|blue\b")
    radial_body = has(r"花瓣|petals?|光芒|sun rays|太阳|sun\b")
    leaves = has(r"树苗|嫩芽|绿叶|sapling|sprout|leaves")
    tendrils = has(r"触须|触手|tentacles?|水母|jellyfish")
    rocket = has(r"喷口|火箭|尾焰|\brocket\b|thrusters?")
    wheels = has(r"车轮|轮胎|车身|\bwheels?\b|\bcar\b")
    wings = has(r"翅膀|双翼|猫头鹰|\bwings?\b|\bowl\b")
    face = has(r"眨眼|眼睛|双眼|机器人|blink|\beyes?\b|\brobot\b") or wings
    if radial_body:
        petals = has(r"花瓣|petals?")
        count = amount(text, r"花瓣|petals?|光芒|rays?", 8 if petals else 10)
        if petals:
            art["outer"] = radial(
                count, 50, 50, 26, min(35, 180 / count), 43, ["coral"] if red else ["violet", "coral"]
            )
            art["center"] = [oval(50, 50, 31, 31, "amber"), *radial(5, 50, 50, 9, 4, 4, ["ink"])]
        else:
            art["outer"] = radial(count, 50, 50, 40, 8, 17, ["amber", "coral"])
            art["center"] = [
                oval(50, 50, 58, 58, "coral"),
                oval(50, 48, 53, 51, "amber"),
                oval(41, 36, 18, 7, "paper", -35),
            ]
        joints["turn"] = joints["assemble"] = {"part": "outer", "pivot": [50, 50]}
    elif leaves:
        art["stem"] = [bar(50, 62, 7, 61, "slate"), bar(49, 62, 2, 57, "amber"), oval(50, 92, 66, 9, "teal")]
        art["leaves"] = [
            oval(31, 43, 26, 51, "teal", -48),
            oval(68, 29, 29, 55, "mint", 38),
            bar(34, 46, 2, 38, "mint", -48),
            bar(65, 34, 2, 40, "teal", 38),
        ]
        joints["assemble"] = {"part": "leaves", "pivot": [50, 53]}
        joints["zoom"] = {"part": ["stem", "leaves"], "pivot": [50, 92]}
    elif tendrils:
        count = amount(text, r"tentacles?|触须|触手", 5)
        art["strands"] = [
            bar(
                50 + (i - (count - 1) / 2) * 58 / count,
                69,
                min(9, 42 / count),
                48 - (i % 2) * 10,
                "violet",
                7 * (i % 3 - 1),
            )
            for i in range(count)
        ]
        art["cap"] = [oval(50, 34, 89, 59, "blue"), oval(50, 48, 79, 26, "teal"), oval(39, 19, 31, 12, "ice", -18)]
        joints["tilt"] = {"part": "strands", "pivot": [50, 45]}
        joints["zoom"] = {"part": "cap", "pivot": [50, 45]}
    elif rocket:
        art["fins"] = [
            poly("coral", (39, 46), (24, 66), (24, 83), (43, 70)),
            poly("coral", (61, 46), (76, 66), (76, 83), (57, 70)),
        ]
        art["jet"] = [poly("amber", (39, 70), (50, 99), (61, 70)), poly("coral", (45, 70), (50, 89), (55, 70))]
        art["body"] = [
            bar(50, 48, 32, 56, "blue" if blue else "slate"),
            poly("coral", (33, 26), (50, 1), (67, 26)),
            bar(50, 75, 27, 7, "ink"),
            oval(50, 42, 24, 24, "ink"),
            oval(50, 42, 17, 17, "ice"),
            oval(47, 39, 6, 6, "paper"),
        ]
        joints["rise"] = {"parts": [{"part": "jet", "effect": "pulse", "pivot": [50, 72]}]}
    elif wheels and not face:
        color = "coral" if red else "blue"
        art["body"] = [
            poly(color, (15, 54), (31, 27), (63, 27), (80, 54)),
            poly("ice", (24, 50), (35, 32), (60, 32), (73, 50)),
            bar(47, 42, 4, 23, color),
            bar(50, 59, 96, 28, color),
            bar(87, 56, 12, 7, "amber"),
            bar(46, 66, 76, 4, "slate"),
        ]
    elif face:
        body = oval if wings else bar
        art["body"] = [
            body(50, 60, 56, 60, "teal"),
            body(50, 71, 33, 26, "ice"),
            body(50, 33, 67, 56, "ink"),
            body(50, 32, 60, 48, "violet" if wings else "blue"),
        ]
        if wings:
            art["nose"] = poly("amber", (43, 40), (57, 40), (50, 50))
        else:
            art["nose"] = bar(50, 45, 16, 3, "ice")
        for side, x in (("left", 19), ("right", 81)):
            art[side] = body(x, 63, 20 if wings else 13, 42, "violet" if wings else "amber", 15 if x < 50 else -15)
        art["feet"] = [bar(x, 91, 20, 10, "amber" if wings else "ink") for x in (35, 65)]
        art["eyes"] = [
            layer
            for x in (37, 63)
            for layer in [oval(x, 29, 20, 22, "paper"), oval(x + 1, 29, 11, 14, "ink"), oval(x - 1, 26, 4, 5, "ice")]
        ]
        joints["wave"] = {"part": "right", "pivot": [77, 46], "turn": -80}
        joints["tilt"] = {
            "parts": [
                {"part": "left", "pivot": [23, 46], "turn": 45},
                {"part": "right", "pivot": [77, 46], "turn": -45},
            ]
        }
        joints["highlight"] = {"part": "eyes"}
        joints["pulse"] = {"part": "eyes", "effect": "blink"}
    elif has(r"螺丝|螺栓|\b(?:bolt|screw)\b"):
        art["shaft"] = [bar(50, 59, 26, 74, "slate"), *[bar(50, 40 + 10 * i, 32, 5, "ice", -15) for i in range(6)]]
        art["head"] = [bar(50, 20, 60, 28, "blue"), bar(50, 16, 56, 5, "ice"), bar(50, 16, 9, 18, "ink")]
    elif has(r"垫圈|垫片|\bwasher\b"):
        art["rim"] = [
            oval(50, 57, 93, 58, "slate"),
            oval(50, 48, 93, 58, "ice"),
            oval(50, 48, 70, 44, "paper"),
            oval(50, 48, 47, 32, "slate"),
            oval(50, 54, 43, 22, "ice"),
        ]
    if wheels and "body" in art:
        art.pop("feet", None)
        y = 90 if face else 73
        for x in (25, 75):
            art[f"wheel{x}"] = [oval(x, y, 25, 25, "ink"), oval(x, y, 14, 14, "ice"), bar(x, y, 4, 13, "slate", 22)]
        joints["turn"] = {"parts": [{"part": f"wheel{x}", "pivot": [x, y], "turn": 360} for x in (25, 75)]}
    return art, joints


def attach_parts(design, names, text):
    """Bind a verb to the appropriate part, retaining other concurrent channels."""
    for name in names:
        if identity(name) != "node":
            continue
        art, joints = illustrate(text if len(names) == 1 else name)
        if not art:
            continue
        layers = [p for group in art.values() for p in (group if isinstance(group[0], list) else [group])]
        if not substantial(layers):
            continue
        design.setdefault("art", {})[name] = art
        ordered = re.search(r"先|然后|再|之后|接着|随后|\b(?:before|after|then|finally)\b", text, re.IGNORECASE)
        collected = []
        for beat in design["beats"]:
            move = beat["moves"].get(name)
            last = collected[-1] if collected else None
            collected.append(beat)
            action = move if isinstance(move, str) else "turn" if move and "turn" in move else ""
            if action not in joints:
                continue
            binding = deepcopy(joints[action])
            if "parts" in binding and action in ("turn", "tilt"):
                result = binding
                if action == "turn":
                    prior = last["moves"].get(name) if last else None
                    moving = isinstance(prior, dict) and "by" in prior and prior["by"][0]
                    for part in result["parts"]:
                        part["turn"] = move["turn"] * (-1 if moving and prior["by"][0] < 0 else 1)
                    # Wheels roll during travel unless the text separates the events.
                    if moving and not ordered and len(beat["moves"]) == 1:
                        last["moves"][name] = {**prior, **result}
                        last["seconds"] = max(last["seconds"], beat["seconds"])
                        collected.pop()
                        continue
            else:
                result = {**(move if isinstance(move, dict) else {"effect": action}), **binding}
                if action == "rise":
                    result = {"by": [0, -24], **binding}
                if action == "zoom":
                    result = {"scale": 1.25, **binding}
            beat["moves"][name] = result
        design["beats"] = collected
