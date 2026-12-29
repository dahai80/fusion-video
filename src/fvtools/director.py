"""Compile data into independent stage passages and verified fact actions."""

from copy import deepcopy

from fvtools.blocking import Stage
from fvtools.choreography import normalize, subjects
from fvtools.composition import allowed_layouts
from fvtools.illustrations import artwork
from fvtools.motion import motion_options


def _adjust(move, symbol, repaired):
    # Indices into rejected artwork never address unrelated replacement parts.
    if repaired:
        move.pop("part", None)
        move.pop("pivot", None)
        move.pop("parts", None)
        move.pop("vertices", None)
        if not move:
            move["effect"] = "assemble"
    if "part" in move:
        return
    spinning = move.get("turn") or move.get("effect") == "spin"
    if symbol in ("windmill", "radar") and spinning:
        parts, pivot = ([6, 7, 8, 9], [50, 39]) if symbol == "windmill" else ([8, 9], [50, 50])
        if not move.keys() & {"to", "via", "by", "scale", "stretch"}:
            move.update(part=parts, pivot=pivot)
            return
        # Rotor length and its shaft stay fixed, even if the model also
        # requested a change to the overall framing.
        move["parts"] = [{"part": parts, "pivot": pivot, "turn": move.pop("turn", 360)}]
        if move.get("effect") == "spin":
            move.pop("effect")
        move.pop("pivot", None)
    if symbol in ("lamp", "arm") and (spinning or move.get("effect") == "tilt"):
        parts, pivot = ([5, 6, 7, 8], [41, 40]) if symbol == "lamp" else (list(range(5, 11)), [34, 45])
        move.update(part=parts, pivot=pivot)
    if symbol == "lamp" and move.get("effect") == "highlight":
        move.update(part=[7, 8])
    if symbol == "flower" and move.get("effect") == "assemble":
        move.update(part=list(range(1, 9)), pivot=[50, 50])
    if symbol == "pendulum" and (spinning or move.get("effect") == "tilt"):
        move.update(part=[1, 2, 3, 4], pivot=[50, 12])
    if symbol == "dial" and spinning:
        move.update(part=[15], pivot=[50, 50])
    if symbol == "beacon" and move.get("effect") == "scan":
        move.update(part=[10], pivot=[30, 25], effect="tilt")
    if symbol == "signal" and ("color" in move or move.get("effect") == "highlight"):
        move["part"] = [3, 4]
    if symbol == "barrier" and move.get("by", [0, 0])[1]:
        travel = move.pop("by")[1]
        move.update(part=[3, 4, 5, 6, 7], pivot=[18, 56], turn=travel * 2.8)
    if symbol == "scissors" and (move.get("effect") == "assemble" or "stretch" in move):
        angle = 21 if move.pop("effect", None) == "assemble" else -21
        move.pop("stretch", None)
        move["parts"] = [
            {"part": [1, 2, 3, 4], "turn": -angle, "pivot": [50, 52]},
            {"part": [5, 6, 7, 8], "turn": angle, "pivot": [50, 52]},
        ]
    if symbol == "sheet" and (move.get("effect") == "assemble" or "stretch" in move):
        folded = bool(move.pop("stretch", None))
        move.pop("effect", None)
        move["parts"] = [
            {"part": [1], "vertices": [[3, 3], [97, 3], [97, 97], [50, 50] if folded else [3, 97]]},
            {"part": [3], "vertices": [[6, 6], [94, 6] if folded else [6, 94], [94, 94]]},
            {"part": [4], "vertices": [[14, 9], [90, 9], [90, 86]] if folded else [[9, 14], [9, 90], [86, 90]]},
        ]


def _passage(visual, design, beats, repairs, conservative, title):
    names = subjects(visual)
    icons = visual.get("icons", {})
    if visual["kind"] == "focus":
        icons = {visual["icon"]: visual["icon"]}
    drawings = artwork(names, design, repairs, conservative, icons)
    for name, item in drawings.items():
        if item.get("symbol") == "signal":
            first = next((b["moves"][name] for b in beats if name in b["moves"]), {})
            if first.get("effect") == "highlight":
                # A lamp shown switching on must not already be lit at t=0.
                lens = item["layers"][2]
                first["color"], lens[5] = lens[5], "slate"
    for beat in beats:
        for name, move in beat["moves"].items():
            item = drawings[name]
            _adjust(move, item.get("symbol"), design["art"].get(name) != item.get("layers"))
    named = visual["kind"] == "stage" and all(k.casefold() in title.casefold() for k in names)
    hidden = names if named or visual["kind"] == "focus" else []
    stage = Stage(names, hidden)
    timeline = stage.plan(design["start"], design["size"], beats, repairs, conservative)
    for index, beat in enumerate(timeline, 1):
        poses = beat["knots"]
        for name, move in beat["moves"].items():
            still = all(p[name] == poses[0][name] for p in poses)
            if still and not (
                move.get("effect")
                or move.get("turn")
                or move.keys() & {"opacity", "parts", "color", "vertices"}
                or move.get("stretch", [1, 1]) != [1, 1]
                or ("part" in move and (move.get("scale", 1) != 1 or "to" in move or any(move.get("by", []))))
            ):
                move["effect"] = "highlight" if "part" in move or index > 1 else "assemble"
                repairs.append(dict(issue="static", beat=index, subject=name, action=move["effect"]))
    return {"drawings": drawings, "widths": stage.widths, "beats": timeline}


def compile_design(visual, index, *, conservative=False, title=""):
    """Revalidate at the source boundary. A model can never name a Python method."""
    actions = list(motion_options(visual))
    allowed = (*allowed_layouts(visual), *(name for name, _, _ in actions))
    design = normalize(visual["designs"][index - 1], visual, allowed)
    repairs, passages, beats = [], [], []

    def flush():
        if beats:
            passages.append(_passage(visual, design, deepcopy(beats), repairs, conservative, title))
            beats.clear()

    for beat in design["beats"]:
        if "show" in beat:
            flush()
            passages.append(beat)
        else:
            beats.append(beat)
    flush()
    # Creative inserts cannot replace the values, proof, route or actual product action.
    if visual["kind"] != "stage" and not any("show" in p for p in passages):
        name = max(actions, key=lambda item: item[1])[0] if actions else allowed[0]
        passages.append({"show": name})
    return passages, repairs
