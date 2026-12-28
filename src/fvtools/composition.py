from dataclasses import replace
from math import prod
from unicodedata import east_asian_width

from fvtools.events import actors

# A layout describes the reading geometry. The same layout can express several different kinds of facts.
LAYOUTS = {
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
FAMILIES = {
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
    if not isinstance(composition, dict) or not composition.keys() <= {"layout", "emphasis", "reveal"}:
        raise ValueError("Composition accepts only layout, emphasis and reveal")
    layout = composition.get("layout", "auto")
    if layout != "auto" and layout not in allowed_layouts(visual):
        raise ValueError(f"Choose a compatible layout for {visual['kind']}: {allowed_layouts(visual)}")
    if composition.get("emphasis", "overview") not in tuple(GOALS):
        raise ValueError("Use overview, sequence, detail or result as the emphasis")
    if "reveal" in composition:
        if composition["reveal"] not in ("progressive", "together") or layout not in ("flow", "weave"):
            raise ValueError("Use a progressive or together reveal with flow or weave")


def _candidates(section, style):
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
    return (
        left.get("kind") == right.get("kind") == "route"
        and left["labels"] == right["labels"][::-1]
        and bool(left.get("reverse")) != bool(right.get("reverse"))
    )


def linked_groups(sections):
    # Return trips stay in the same coordinate system, including across multiple legs.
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
                name = choice["layout"]
                weights.setdefault(name, []).append(choice["score"])
        choices = [(name, sum(values)) for name, values in weights.items() if len(values) == len(indices)]
        if not choices:
            raise ValueError("Use one compatible layout for a transfer and its return")
        blocks.append((indices, choices))
    return blocks


def _arrangements(blocks, count):
    # Keep the best distinct paths for each final layout. This avoids enumerating an exponential product.
    available = prod(len(choices) for _, choices in blocks)
    if count > available:
        raise ValueError(f"Only {available} distinct arrangement(s) available. Reduce --variations or unpin layouts")
    selected = []
    for _ in range(count):
        states = {"": [(0, ())]}
        for position, (indices, choices) in enumerate(blocks):
            following = {}
            for name, weight in choices:
                used = sum(previous[position] == name for previous in selected)
                paths = []
                for last, options in states.items():
                    repeated = name == last
                    same_family = FAMILIES.get(last, last) == FAMILIES.get(name, name)
                    cost = 28 if repeated else 6 if same_family else 0
                    for score, path in options:
                        paths.append((score + weight - cost - 300 * len(indices) * used, (*path, name)))
                following[name] = sorted(paths, key=lambda pair: -pair[0])[:count]
            states = following
        options = sorted((pair for paths in states.values() for pair in paths), key=lambda pair: -pair[0])
        best = next(names for _, names in options if names not in selected)
        selected.append(best)
    return selected


def _seeded(blocks, ranked, seed):
    # Digit zero always means the choice from the best whole-film plan, even if
    # avoiding adjacent repetition moved it away from the local favorite.
    preferred = _arrangements(blocks, 1)[0]
    result = []
    for (indices, choices), first in zip(blocks, preferred):
        order = [first] + [k for k, _ in sorted(choices, key=lambda pair: -pair[1]) if k != first]
        seed, digit = divmod(seed, len(order))
        name = order[digit]
        for i in indices:
            item = next(item for item in ranked[i] if item["layout"] == name)
            item["reasons"].append("requested seed")
        result.append((indices, [(k, score + (120 * len(indices) if k == name else 0)) for k, score in choices]))
    return result


def select_layout(section, name):
    if name == "custom":
        return section
    spec = {**(section.composition or {}), "layout": name}
    if name in ("flow", "weave"):
        spec.setdefault("reveal", "progressive" if name == "weave" else "together")
    else:
        spec.pop("reveal", None)
    return replace(section, composition=spec)


def compose(sections, style, count=1, seed=0):
    if not sections or type(count) is not int or count < 1:
        raise ValueError("Request a positive number of variations of a non-empty storyboard")
    ranked = [sorted(_candidates(section, style), key=lambda item: -item["score"]) for section in sections]
    blocks = _blocks(sections, ranked)
    if seed:
        blocks = _seeded(blocks, ranked, seed)
    plans = []
    for names in _arrangements(blocks, count):
        result = []
        for (indices, _), name in zip(blocks, names):
            for i in indices:
                result.append(select_layout(sections[i], name))
        plans.append(result)
    return plans, {section.id: items for section, items in zip(sections, ranked)}
