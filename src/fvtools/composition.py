from dataclasses import replace
from math import prod
from unicodedata import east_asian_width

from fvtools.events import actors
from fvtools.motion import FAMILY, TECHNIQUES, motion_options, name_of, score_motion

# A layout describes the reading geometry. The same layout can express several different kinds of facts.
LAYOUTS = {
    "stage": (),
    "route": ("track", "weave", "relay"),
    "cycle": ("loop", "flow", "relay"),
    "scene": ("flow", "weave", "relay"),
    "focus": ("closeup", "hero", "inspect"),
    "compare": ("bars", "columns", "tiles"),
    "trend": ("area", "columns", "tiles"),
    "share": ("ring", "mosaic", "ribbon"),
    "layers": ("stack", "strata", "cutaway"),
    "squares": ("proof", "dissection", "balance"),
    "custom": ("custom",),
}
GOALS = {
    "overview": {"flow", "track", "stack", "loop", "ring", "columns", "hero", "proof"},
    "sequence": {"relay", "weave", "dissection", "area", "strata"},
    "detail": {"inspect", "closeup", "cutaway", "tiles", "mosaic", "dissection"},
    "result": {"hero", "balance", "bars", "ribbon", "area", "flow"},
}
LAYOUT_FAMILIES = {
    "track": "horizontal",
    "bars": "horizontal",
    "ribbon": "horizontal",
    "strata": "horizontal",
    "area": "series",
    "columns": "series",
    "stack": "stack",
    "cutaway": "stack",
    "inspect": "detail",
    "relay": "detail",
    "loop": "radial",
    "ring": "radial",
}


def _width(label):
    return sum(2 if east_asian_width(c) in "WF" else 1 for c in label)


def allowed_layouts(visual):
    kind = visual.get("kind", "custom")
    if kind in ("compare", "trend") and not any(visual["values"]):
        # A common zero cannot be drawn as three distinct positive-area encodings.
        return ("zero",)
    return LAYOUTS[kind]


def check_composition(composition, visual):
    if composition is None:
        return
    if not isinstance(composition, dict) or not composition.keys() <= {
        "layout",
        "emphasis",
        "reveal",
        "technique",
        "design",
    }:
        raise ValueError("Composition accepts only layout, emphasis, reveal, technique and design")
    if "design" in composition:
        index = composition["design"]
        if (
            composition.keys() - {"design", "emphasis"}
            or type(index) is not int
            or not 1 <= index <= len(visual.get("designs", []))
        ):
            raise ValueError("Choose an existing design without a layout or technique")
    if "technique" in composition:
        if "layout" in composition or "reveal" in composition:
            raise ValueError("A saved animation technique owns its stage. Remove the layout and reveal")
        if composition["technique"] not in tuple(option[0] for option in motion_options(visual)):
            raise ValueError(f"Incompatible animation technique for {visual['kind']}")
    layout = composition.get("layout", "auto")
    if layout != "auto" and layout not in allowed_layouts(visual):
        raise ValueError(f"Choose a compatible layout for {visual['kind']}: {allowed_layouts(visual)}")
    if composition.get("emphasis", "overview") not in tuple(GOALS):
        raise ValueError("Use overview, sequence, detail or result as the emphasis")
    if "reveal" in composition:
        if composition["reveal"] not in ("progressive", "together") or layout not in ("flow", "weave"):
            raise ValueError("Use a progressive or together reveal with flow or weave")


def layout_options(section, style):
    visual = section.visual or {"kind": "custom"}
    hint = section.composition or {}
    kind = visual["kind"]
    check_composition(hint, visual)
    choices = allowed_layouts(visual)
    pinned = hint.get("layout", "auto")
    scores = {name: 100 - 3 * i for i, name in enumerate(choices)}
    reasons = {name: [] for name in choices}

    def prefer(name, points, why):
        if name in scores:
            scores[name] += points
            reasons[name].append(why)

    labels = visual.get("labels", [])
    longest = max(map(_width, labels), default=0)
    if kind == "compare":
        if len(labels) > 2:
            prefer("columns", 9, "three or more values on one baseline")
        else:
            prefer("bars", 7, "paired values and a signed difference")
        if longest > 15:
            prefer("tiles", 18, "extra room for long names")
    elif kind == "share":
        if len(labels) > 3:
            prefer("mosaic", 10, "more than three parts")
        if min(visual["values"]) < 5:
            prefer("ribbon", 13, "external labels for small parts")
    elif kind == "trend":
        prefer("area", 9, "preserve chronological order")
    elif kind == "scene":
        events = visual["events"]
        if any(len(e.get("from", [])) + len(e.get("to", [])) > 2 for e in events):
            prefer("flow", 11, "make parallel branches legible")
        if len(actors(events)) > 5 or max(map(_width, actors(events))) > 18:
            prefer("relay", 18, "read the active endpoints at a larger scale")
    elif kind == "route":
        if visual.get("payload") in ("touch", "screen"):
            prefer("track", 16, "preserve device positions on the return leg")
        elif visual.get("payload") == "image":
            prefer("relay", 11, "show the transferred picture")
        if longest > 16:
            prefer("relay", 15, "separate long destination names")
    elif kind == "focus":
        if visual.get("payload") == "image":
            prefer("inspect", 9, "keep the original and enlarged detail in view")
        if style == "promo":
            prefer("hero", 8, "lead with a full-size product action")
        if _width(visual["detail"]) > 28:
            prefer("hero", 9, "wider caption region")
    elif kind == "layers" and longest > 15:
        prefer("strata", 14, "full-width labels")
    elif kind == "squares":
        a, b = visual["legs"]
        if max(a, b) > 2 * min(a, b):
            prefer("balance", 12, "labels outside unequal areas")
    if hint.get("emphasis"):
        for name in GOALS[hint["emphasis"]]:
            prefer(name, 24, "requested " + hint["emphasis"])
    return [
        {"layout": name, "score": scores[name], "reasons": reasons[name]}
        for name in choices
        if pinned in ("auto", name)
    ]


def _related(first, second):
    left, right = first.visual or {}, second.visual or {}
    if any("design" in (s.composition or {}) for s in (first, second)):
        return False
    # A training/inference comparison is easiest to read on the same network.
    # Explicitly authored shots can still opt into two different treatments.
    if (left.get("kind") == right.get("kind") == "focus"
            and {left["icon"], right["icon"]} == {"training", "inference"}):
        return name_of(first.composition) == name_of(second.composition)
    return (
        left.get("kind") == right.get("kind") == "route"
        and left["labels"] == right["labels"][::-1]
        and bool(left.get("reverse")) != bool(right.get("reverse"))
    )


def linked_groups(sections):
    # Keep the stage fixed during a comparison or a return trip.
    result = []
    for i in range(len(sections)):
        if i and _related(sections[i - 1], sections[i]):
            result[-1].append(i)
        else:
            result.append([i])
    return result


def _blocks(sections, ranked):
    blocks = []
    for indices in linked_groups(sections):
        weights = {}
        for i in indices:
            for choice in ranked[i]:
                name = name_of(choice)
                weights.setdefault(name, []).append(choice["score"])
        choices = [(name, sum(values)) for name, values in weights.items() if len(values) == len(indices)]
        if not choices:
            raise ValueError("Use one compatible layout for a transfer and its return")
        blocks.append((indices, choices))
    return blocks


def _motion_keys(sections, blocks):
    # The first design of a shot need not resemble the first design of the
    # next. Compare the choreography itself when checking adjacent repetition.
    keys = {}
    for position, (indices, _) in enumerate(blocks):
        visual = sections[indices[0]].visual or {}
        for index, design in enumerate(visual.get("designs", []), 1):
            pattern = []
            for beat in design["beats"]:
                if "show" in beat:
                    pattern.append(FAMILY.get(beat["show"], beat["show"]))
                else:
                    pattern.append(
                        tuple(
                            sorted((move.get("effect", ""), tuple(sorted(move))) for move in beat["moves"].values())
                        )
                    )
            keys[position, f"design-{index}"] = tuple(pattern)
    return keys


def _arrangements(blocks, count, rotate=False, *, keys=None):
    # Keep the best distinct paths for each final layout. This avoids enumerating an exponential product.
    available = prod(len(choices) for _, choices in blocks)
    if count > available:
        raise ValueError(f"Only {available} distinct arrangement(s) available. Reduce --variations or unpin layouts")
    selected = []

    def action(pos, key):
        return (keys or {}).get((pos, key), key)

    for _ in range(count):
        states = {"": [(0, ())]}
        for position, (indices, choices) in enumerate(blocks):
            following = {}
            seen = {FAMILY.get(p[position], p[position]) for p in selected}
            fresh = [(k, w) for k, w in choices if FAMILY.get(k, k) not in seen]
            # An automatic rerun must use a new action while one remains.
            # Explicit variation counts can also explore combinations of layouts.
            if rotate and fresh:
                choices = fresh
            for name, weight in choices:
                used = sum(previous[position] == name for previous in selected)
                family = FAMILY.get(name, name)
                similar = family in seen
                current = action(position, name)
                actual = FAMILY.get(current, current)
                paths = []
                for last, options in states.items():
                    last = action(position - 1, last)
                    repeated = current == last
                    same_family = LAYOUT_FAMILIES.get(last, last) == LAYOUT_FAMILIES.get(current, current)
                    cost = 28 if repeated else 6 if same_family else 0
                    if FAMILY.get(last, last) == actual:
                        cost = max(cost, 32)
                    if similar:
                        cost += 140 * len(indices)
                    for score, path in options:
                        # Prefer a fresh action over A-B-A when both fit the brief.
                        # Linked comparisons are already grouped into a single block.
                        previous = action(position - 2, path[-2]) if len(path) >= 2 else None
                        echo = FAMILY.get(previous, previous) == actual
                        total = score + weight - cost - 300 * len(indices) * used
                        paths.append((total - (24 if echo else 0), (*path, name)))
                following[name] = sorted(paths, key=lambda pair: -pair[0])[:count]
            states = following
        options = sorted((pair for paths in states.values() for pair in paths), key=lambda pair: -pair[0])
        best = next(names for _, names in options if names not in selected)
        selected.append(best)
    return selected


def _seeded(blocks, ranked, seed, keys=None):
    # Digit zero always means the choice from the best whole-film plan, even if
    # avoiding adjacent repetition moved it away from the local favorite.
    preferred = _arrangements(blocks, 1, keys=keys)[0]
    result = []
    for (indices, choices), first in zip(blocks, preferred):
        order = [first] + [k for k, _ in sorted(choices, key=lambda pair: -pair[1]) if k != first]
        seed, digit = divmod(seed, len(order))
        name = order[digit]
        for i in indices:
            item = next(item for item in ranked[i] if name_of(item) == name)
            item["reasons"].append("requested seed")
        result.append((indices, [(k, score + (240 * len(indices) if k == name else 0)) for k, score in choices]))
    return result


def select_presentation(section, name):
    if name == "custom":
        return section
    hint = section.composition or {}
    spec = {k: v for k, v in hint.items() if k == "emphasis"}
    if name.startswith("design-"):
        return replace(section, composition={**spec, "design": int(name.removeprefix("design-"))})
    if name in TECHNIQUES:
        return replace(section, composition={**spec, "technique": name})
    spec["layout"] = name
    if name in ("flow", "weave"):
        spec["reveal"] = hint.get("reveal", "progressive" if name == "weave" else "together")
    return replace(section, composition=spec)


def compose(sections, style, count=1, seed=0, *, brief="", rotate=False):
    if not sections or type(count) is not int or count < 1:
        raise ValueError("Request a positive number of variations of a non-empty storyboard")
    ranked = []
    for section in sections:
        # A brief-wide cue about one measurement must not direct unrelated shots.
        context = brief if len(sections) == 1 else ""
        options = score_motion(section, style, layout_options(section, style), context)
        ranked.append(sorted(options, key=lambda item: -item["score"]))
    blocks = _blocks(sections, ranked)
    keys = _motion_keys(sections, blocks)
    if seed:
        blocks = _seeded(blocks, ranked, seed, keys)
    if rotate:
        # Plan only as many cuts as there are distinct ways to act out the
        # most flexible beat. Do not count a new placement as a new action.
        count = max(len({FAMILY.get(name, name) for name, _ in choices}) for _, choices in blocks)
    plans = []
    for names in _arrangements(blocks, count, rotate=rotate, keys=keys):
        result = []
        for (indices, _), name in zip(blocks, names):
            for i in indices:
                result.append(select_presentation(sections[i], name))
        plans.append(result)
    return plans, {section.id: items for section, items in zip(sections, ranked)}
