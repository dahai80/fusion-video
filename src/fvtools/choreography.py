"""Validate authored timelines as data. Never look up a model-supplied method."""

import math
import re

from fvtools.events import actors

# Each layer has a local coordinate system. Shape names, palette roles and
# motion channels are independent. A timeline is not a named shot template.
SHAPES = {"box", "oval", "circle", "triangle", "diamond", "ring", "line", "polygon", "symbol"}
COLORS = {"ink", "blue", "teal", "amber", "coral", "mint", "violet", "ice", "paper", "slate"}
EFFECTS = {"pulse", "scan", "assemble", "scatter", "bounce", "highlight", "tilt", "wave", "breathe", "spin", "blink"}
ALIASES = {
    "发光": "highlight",
    "聚焦": "highlight",
    "强调": "highlight",
    "高亮": "highlight",
    "旋转": "spin",
    "转动": "spin",
    "扫描": "scan",
    "跳动": "bounce",
    "跳跃": "bounce",
    "弹跳": "bounce",
    "放大": "zoom",
    "缩小": "shrink",
    "升起": "rise",
    "上升": "rise",
    "下降": "fall",
    "下落": "fall",
    "展开": "assemble",
    "组装": "assemble",
    "组合": "assemble",
    "脉冲": "pulse",
    "呼吸": "breathe",
    "摆动": "tilt",
    "摇摆": "tilt",
    "波动": "wave",
    "消失": "exit",
    "出现": "enter",
    "rotate": "spin",
    "glow": "highlight",
    "focus": "highlight",
    "appear": "enter",
    "grow": "zoom",
    "circle": "spin",
    "pop": "bounce",
    "fade": "exit",
    "draw": "assemble",
    "reveal": "enter",
}
EASINGS = {"smooth", "linear", "in", "out"}
LIMIT = 6


def subjects(visual):
    if visual["kind"] == "scene":
        return actors(visual["events"])
    if visual["kind"] == "focus":
        return [visual["icon"]]
    return visual.get("labels", [])


def _number(n, low, high):
    if type(n) not in (int, float) or not low <= n <= high or not math.isfinite(n):
        raise ValueError(f"Expected a number in [{low}, {high}]")
    return n


def _point(pair):
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("Use a pair of coordinates")
    return [_number(n, -100, 200) for n in pair]


def _part(layer):
    if not isinstance(layer, list) or not layer or not isinstance(layer[0], str) or layer[0] not in SHAPES:
        raise ValueError("Unknown shape in artwork")
    if layer[0] == "symbol":
        from fvtools.illustrations import NAMES
        from fvtools.subjects import STEPS, SUBJECTS

        if len(layer) != 5 or not isinstance(layer[1], str) or layer[1] not in {*NAMES, *SUBJECTS, *STEPS}:
            raise ValueError("Use a known symbol, its position and its size")
        return ["symbol", layer[1], *_point(layer[2:4]), _number(layer[4], 1, 200)]
    if layer[0] == "polygon":
        if len(layer) != 3 or not isinstance(layer[1], list) or not 3 <= len(layer[1]) <= 20:
            raise ValueError("A polygon needs 3–20 vertices")
        color = layer[2]
        result = ["polygon", [_point(p) for p in layer[1]], color]
    else:
        if len(layer) not in (6, 7):
            raise ValueError("Draw each part with shape, x, y, width, height, color and optional angle")
        kind, x, y, w, h, color, *angle = layer
        result = [kind, *_point([x, y]), _number(w, 0.1, 200), _number(h, 0.1, 200), color]
        if angle:
            result.append(_number(angle[0], -360, 360))
    if not isinstance(color, str) or color not in COLORS:
        raise ValueError("Choose a palette color for each shape")
    return result


def _layers(value):
    if not isinstance(value, (dict, list)) or not 1 <= len(value) <= 32:
        raise ValueError("Supply 1–32 parts per actor")
    if isinstance(value, dict):
        if not all(isinstance(key, str) and key.strip() and len(key) <= 40 and key.isprintable() for key in value):
            raise ValueError("Use short names for drawing parts")
        groups = {}
        total = 0
        for key, layer in value.items():
            group = layer if isinstance(layer, list) and layer and isinstance(layer[0], list) else [layer]
            total += len(group)
            if total > 32:
                raise ValueError("Use up to 32 layers in total per actor")
            groups[key] = [_part(p) for p in group]
        return groups
    return [_part(layer) for layer in value]


def _move(raw, layers, keys, *, nested=False):
    if isinstance(raw, list):
        raw = {"to": raw}
    if isinstance(raw, str):
        key = ALIASES.get(raw.strip().lower(), raw.strip().lower())
        special = {
            "rise": {"by": [0, -24]},
            "fall": {"by": [0, 24]},
            "spin": {"turn": 360},
            "zoom": {"scale": 1.28},
            "shrink": {"scale": 0.72},
            "enter": {"opacity": 1},
            "exit": {"opacity": 0},
        }
        raw = special.get(key, {"effect": key})
    if not isinstance(raw, dict) or not raw:
        raise ValueError("Each actor needs at least one change")
    result = {}
    for key, value in raw.items():
        if key == "via" and isinstance(value, list) and value and isinstance(value[0], list):
            if not 1 <= len(value) <= 6:
                raise ValueError("Use at most six curve control points")
            result[key] = [_point(p) for p in value]
        elif key in ("to", "by", "via", "pivot"):
            result[key] = _point(value)
        elif key == "stretch":
            result[key] = [_number(v, 0.1, 5) for v in _point(value)]
        elif key == "color" and isinstance(value, str) and value in COLORS:
            result[key] = value
        elif key == "parts" and not nested:
            if not isinstance(value, list) or not 1 <= len(value) <= len(layers):
                raise ValueError("Assign changes to separate parts of the drawing")
            changes = [_move(v, layers, keys, nested=True) for v in value]
            ids = [n for move in changes for n in move.get("part", ())]
            if any("part" not in move for move in changes) or len(set(ids)) != len(ids):
                raise ValueError("Simultaneous part changes must name disjoint layers")
            result[key] = changes
        elif key in ("vertices", "polygon") and isinstance(value, list) and 3 <= len(value) <= 20:
            # Models often say "polygon" for the vertex-morph channel.
            result[key] = [_point(p) for p in value]
        elif key == "turn":
            result[key] = _number(value, -1440, 1440)
        elif key == "scale":
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value == 0:
                # Models write scale 0 to mean "hidden"; the supported
                # channel for that is opacity.
                result["opacity"] = 0
            else:
                result[key] = _number(value, 0.05, 5)
        elif key == "opacity":
            result[key] = _number(value, 0, 1)
        elif key == "effect" and isinstance(value, str) and ALIASES.get(value, value) in EFFECTS:
            result[key] = ALIASES.get(value, value)
        elif key == "part":
            ids = value if isinstance(value, list) else [value]
            if len(ids) > len(layers):
                raise ValueError("Too many selected layers")
            ids = [i for n in ids for i in (keys.get(n, [None]) if isinstance(n, str) else [n])]
            if not ids or len(ids) > len(layers) or any(type(n) is not int or not 1 <= n <= len(layers) for n in ids):
                raise ValueError("Use one-based artwork layer numbers")
            result[key] = list(dict.fromkeys(ids))
        else:
            raise ValueError(f"Unknown animation channel {key!r}")
    if "to" in result and "by" in result:
        raise ValueError("Use either a relative or absolute destination")
    if "parts" in result and "part" in result:
        raise ValueError("Group all simultaneous layer changes under parts")
    if "vertices" in result:
        selected = result.get("part", [])
        polygon = layers[selected[0] - 1] if len(selected) == 1 else None
        if not polygon or polygon[0] != "polygon" or len(polygon[1]) != len(result["vertices"]):
            raise ValueError("Use the same vertex count as the selected polygon")
    if not result.keys() - {"pivot", "part", "via"}:
        raise ValueError("Missing animation on selected parts")
    return result


def normalize(source, visual, allowed=()):
    """Canonical form is stable across cache, browser export and HD replay."""
    if isinstance(source, list):
        source = {"beats": source}
    if not isinstance(source, dict) or source.keys() - {"art", "start", "size", "beats"}:
        raise ValueError("A design uses art, start, size and beats")
    beats = source.get("beats")
    if not isinstance(beats, list) or not 1 <= len(beats) <= 16:
        raise ValueError("Use 1–16 beats per design")
    names = subjects(visual)

    def actor(key):
        if isinstance(key, str):
            if key in names:
                return key
            folded = [n for n in names if n.casefold() == key.casefold()]
            if len(folded) == 1:
                return folded[0]
            if key.casefold() in ("subject", "主体") and len(names) == 1:
                return names[0]
            if re.fullmatch(r"[1-6]", key) and int(key) <= len(names):
                return names[int(key) - 1]
        raise ValueError(f"Unknown actor {key!r}")

    art, start, timeline, keys = {}, {}, [], {}
    if any(not isinstance(source.get(key, {}), dict) for key in ("art", "start", "size")):
        raise ValueError("Artwork and opening positions must be keyed by actor")
    for key, layers in source.get("art", {}).items():
        name = actor(key)
        drawing = _layers(layers)
        if isinstance(drawing, dict):
            groups, drawing, keys[name] = drawing, [], {}
            for k, pieces in groups.items():
                keys[name][k] = list(range(len(drawing) + 1, len(drawing) + len(pieces) + 1))
                drawing.extend(pieces)
        art[name] = drawing
    for key, xy in source.get("start", {}).items():
        start[actor(key)] = _point(xy)
    shows = []
    for beat in beats:
        if not isinstance(beat, dict):
            raise ValueError("Each beat must name the actors moving together")
        if "show" in beat:
            name = beat["show"]
            if len(beat) != 1 or name not in allowed or name in shows or len(shows) >= 3:
                raise ValueError("Use distinct compatible actions for the supplied facts")
            shows.append(name)
            timeline.append({"show": name})
            continue
        duration = _number(beat.get("seconds", 1.05), 0.25, 4)
        ease = beat.get("ease", "smooth")
        if not isinstance(ease, str) or ease not in EASINGS:
            raise ValueError("Invalid easing")
        moves = beat.get("moves", {k: v for k, v in beat.items() if k not in ("seconds", "ease")})
        if not isinstance(moves, dict) or not moves or len(names) > LIMIT or not names:
            raise ValueError("Move between one and six named actors")
        if "moves" in beat and beat.keys() - {"moves", "seconds", "ease"}:
            raise ValueError("Group simultaneous changes under moves")
        changes, parts = {}, {}
        for key, item in moves.items():
            # Part names spare a model from counting layers. Resolve names
            # once so replays and exports depend only on ordered geometry.
            owners = [name for name in keys if key in keys[name]]
            if key not in names and len(owners) == 1:
                name = owners[0]
                if isinstance(item, dict):
                    if "part" in item:
                        raise ValueError("A named part already selects its layer")
                    item = dict(item, part=key)
                change = _move(item, art[name], keys[name], nested=True)
                change["part"] = keys[name][key]
                parts.setdefault(name, []).append(change)
                continue
            name = actor(key)
            if name in changes:
                raise ValueError("An actor can have only one move per beat")
            changes[name] = _move(item, art.get(name, []), keys.get(name, {}))
        for name, local in parts.items():
            root = changes.setdefault(name, {})
            root["parts"] = [*root.get("parts", []), *local]
            changes[name] = _move(root, art[name], keys[name])
        timeline.append({"moves": changes, "seconds": duration, "ease": ease})
    sizes = {actor(key): _number(n, 0.05, 5) for key, n in source.get("size", {}).items()}
    return {"art": art, "start": start, "size": sizes, "beats": timeline}


def proposals(item):
    if "designs" in item:
        return item["designs"]
    if "design" in item:
        return [item["design"]]
    return []


def _repair_layer(layer):
    if not isinstance(layer, list) or not layer:
        return layer
    if isinstance(layer[0], list):
        return [_repair_layer(p) if isinstance(p, list) and p and isinstance(p[0], str) else p for p in layer[:33]]
    layer = layer.copy()
    if layer[0] == "polygon" and len(layer) == 3:
        points = layer[1]
        if (
            isinstance(points, list)
            and 6 <= len(points) <= 40
            and len(points) % 2 == 0
            and all(type(x) in (int, float) for x in points)
        ):
            layer[1] = [points[i : i + 2] for i in range(0, len(points), 2)]
    index = 2 if layer[0] == "polygon" else 5
    if len(layer) > index and isinstance(layer[index], str):
        colors = {
            "red": "coral",
            "orange": "amber",
            "yellow": "amber",
            "green": "teal",
            "white": "paper",
            "gray": "slate",
            "grey": "slate",
            "purple": "violet",
            "black": "ink",
            "dark": "ink",
            "silver": "ice",
        }
        layer[index] = colors.get(layer[index].lower(), layer[index].lower())
    return layer


def recover_art(source, names):
    """An unusable action does not invalidate otherwise well-formed layers."""
    if not isinstance(source, dict):
        return {}
    table = source.get("art", source)
    if isinstance(table, list) and len(names) == 1:
        table = {names[0]: table}
    if (
        isinstance(table, dict)
        and len(names) == 1
        and names[0] not in table
        and all(isinstance(v, list) for v in table.values())
    ):
        table = {names[0]: table}
    art = {}
    if isinstance(table, dict):
        for name in names:
            layers = table.get(name)
            try:
                if isinstance(layers, dict) and len(layers) <= 32:
                    layers = {k: _repair_layer(v) for k, v in layers.items()}
                else:
                    layers = _repair_layer(layers)
                art[name] = _layers(layers)
            except ValueError:
                continue
    return art


def fallback_design(source, names):
    """Rescue a design that draws art but omits the beats array. Weak models
    repeatedly produce art-only designs; synthesizing one static-ish beat
    beats discarding the whole drawing."""
    if not isinstance(source, dict):
        raise ValueError("Expected a design object")
    beats = source.get("beats")
    if isinstance(beats, list) and beats:
        raise ValueError("Design already has beats")
    art = source.get("art")
    if not isinstance(art, dict) or not art:
        raise ValueError("Nothing to animate")
    keys = list(art.keys())
    if len(names) == 1 and len(keys) == 1 and keys[0] not in names:
        source = dict(source, art={names[0]: art[keys[0]]})
        keys = [names[0]]
    if any(key not in names and key.casefold() not in {n.casefold() for n in names} for key in keys):
        raise ValueError("Art keys do not match the stage subjects")
    return dict(source, beats=[{key: "pulse" for key in keys}])


def repair_format(source, names):
    """Tolerate common model spellings. Strict validation still runs afterwards."""
    if isinstance(source, list):
        source = {"beats": source}
    if not isinstance(source, dict) or not isinstance(source.get("beats"), list):
        raise ValueError("Expected animation beats")
    if len(source["beats"]) > 16:
        raise ValueError("Too many beats")
    result = {k: v for k, v in source.items() if k not in ("title", "art") and k not in names}
    result["art"] = recover_art(source, names)
    beats = []
    initial = result.get("start", {})
    if not isinstance(initial, dict):
        raise ValueError("Invalid starting positions")
    result["start"] = initial.copy()
    seen = set()
    for item in source["beats"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid beat")
        if "show" in item:
            beats.append(item)
            continue
        group = item.get("beats", item.get("moves", item.get("objects", item)))
        if not isinstance(group, dict):
            raise ValueError("Expected moving subjects")
        if len(names) == 1 and ("part" in group or "parts" in group):
            group = {names[0]: {k: v for k, v in group.items() if k not in ("seconds", "duration", "ease")}}
        moves, durations = {}, []
        for name, value in group.items():
            if name in ("seconds", "ease", "duration") or value in ("still", "静止", "不动", "hold", {}):
                continue
            if isinstance(value, dict):
                value = value.copy()
                if "from" in value:
                    source_point = value.pop("from")
                    if name not in seen:
                        result["start"].setdefault(name, source_point)
                seen.add(name)
                for key in ("seconds", "duration"):
                    if key in value:
                        durations.append(_number(value.pop(key), 0, 60))
                if value.get("effect") in ("none", "无"):
                    value.pop("effect")
                if isinstance(value.get("scale"), list) and "stretch" not in value:
                    value["stretch"] = value.pop("scale")
                for key in ("rotate", "angle"):
                    if key in value and "turn" not in value:
                        value["turn"] = value.pop(key)
                if value.keys() <= {"turn", "scale"} and not value.get("turn") and value.get("scale", 1) == 1:
                    continue
            moves[name] = value
        if moves:
            duration = item.get("seconds", item.get("duration", max(durations, default=1.05)))
            beats.append(
                dict(
                    moves=moves, seconds=max(0.25, min(4, _number(duration, 0, 60))), ease=item.get("ease", "smooth")
                )
            )
    result["beats"] = beats
    return result


def install(visual, item, allowed, *, required=False, strict=False):
    """A weak model's unusable suggestion cannot invalidate a grounded fact."""
    raw = proposals(visual) if "designs" in visual or "design" in visual else proposals(item)
    if not isinstance(raw, list) or len(raw) > 8:
        if strict:
            raise ValueError("Use a list of at most eight designs per shot")
        raw = []
    results = []
    for design in raw:
        try:
            proposal = normalize(design, visual, allowed)
            if proposal not in results:
                results.append(proposal)
        except ValueError:
            if strict:
                raise
            try:
                proposal = normalize(fallback_design(design, subjects(visual)), visual, allowed)
                if proposal not in results:
                    results.append(proposal)
            except ValueError:
                try:
                    proposal = normalize(repair_format(design, subjects(visual)), visual, allowed)
                    if proposal not in results:
                        results.append(proposal)
                except ValueError:
                    continue
    if required and not results:
        raise ValueError("A stage needs an animation for the supplied objects")
    visual.pop("design", None)
    visual.pop("designs", None)
    if results:
        visual["designs"] = results
