"""Local, replayable choices for a single validated storyboard."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from fvtools.composition import check_composition, linked_groups, select_presentation
from fvtools.motion import FAMILY, name_of


def board(style, sections):
    return {"style": style, "sections": [vars(s) for s in sections]}


def next_cut(path, sections, style, quality, count):
    # A preview and its export are one decision. Advance only after a successful
    # render of an identical request. Keep reusable takes, no global state.
    content = json.dumps(board(style, sections), sort_keys=True, ensure_ascii=False)
    key = hashlib.sha256(content.encode()).hexdigest()
    state = {"source": key, "quality": quality, "index": 0, "count": count}
    try:
        last = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return state
    if (
        not isinstance(last, dict)
        or last.get("source") != key
        or type(last.get("index")) is not int
        or not 0 <= last["index"] < count
        or last.get("quality") not in ("ql", "qh")
    ):
        return state
    export = last.get("quality") == "ql" and quality == "qh"
    state["index"] = (last["index"] + int(not export)) % count
    # Remember what actually rendered, including any successful retries.
    # Keep only this cycle and never trust a stored choice as executable code.
    previous = last.get("previous", [])
    if isinstance(previous, list) and state["index"]:
        rows = previous if export else [*previous, last.get("choices")]
        state["previous"] = [
            row
            for row in rows[-state["index"] :]
            if isinstance(row, list)
            and len(row) == len(sections)
            and all(isinstance(name, str) for name in row)
        ]
    if export:
        state["choices"] = last.get("choices")
    return state


def retry_order(section, options, state, index):
    """Favor unseen actions even when an earlier retry changed the sequence."""
    selected = name_of(section.composition)
    alternatives = [name_of(item) for item in options[section.id] if name_of(item) != selected]
    recent = [row[index] for row in state.get("previous", [])]
    if not recent:
        return [selected, *alternatives]
    seen = {FAMILY.get(name, name) for name in recent}

    def priority(name):
        return (FAMILY.get(name, name) in seen, name in recent, name == recent[-1])

    # Try one representative of each fresh family before another geometry of
    # the same failed action. Keep a successful preview first on an HD export.
    queue = [selected, *alternatives]
    ordered = [queue.pop(0)] if state.get("choices") else []
    if ordered:
        seen.add(FAMILY.get(selected, selected))
    while queue:
        name = min(queue, key=priority)
        queue.remove(name)
        ordered.append(name)
        seen.add(FAMILY.get(name, name))
    return ordered


def cut_dir(root, index):
    return root / "variations" / f"auto-{index + 1}" if index else root


def latest_cut(root, name):
    """Resolve the last successful automatic export for the batch evaluator."""
    try:
        state = json.loads((root / "last_cut.json").read_text(encoding="utf-8"))
        if type(state["index"]) is not int or state["index"] < 0:
            return
        folder = cut_dir(root, state["index"])
        suffix = {"ql": ".preview", "qh": ""}[state["quality"]]
        report = json.loads((folder / f"review{suffix}.json").read_text(encoding="utf-8"))
        if report["verdict"] == "PASS" and report["cut_source"] == state["source"]:
            return folder / f"{name}{suffix}.mp4"
    except (OSError, ValueError, TypeError, KeyError):
        return


def preview_selection(plan, options, choices):
    # A retry may have changed the successful preview. Only replay known choices
    # compatible with this input. Never import content or code from render state.
    if not isinstance(choices, list) or len(choices) != len(plan):
        return plan
    if any(name not in [name_of(o) for o in options[s.id]] for name, s in zip(choices, plan)):
        return plan
    if any(any(choices[i] != choices[group[0]] for i in group) for group in linked_groups(plan)):
        return plan
    return [select_presentation(s, name) for s, name in zip(plan, choices)]


def publish(path, content):
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2)
    with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as tmp:
        tmp.write(content)
    Path(tmp.name).replace(path)
    return path


def plan_catalog(plans, options, style, seed):
    takes = [board(style, sections) for sections in plans]
    return {
        "seed": seed,
        "style": style,
        "options": options,
        "groups": linked_groups(plans[0]),
        "takes": takes,
    }


def batch_dir(directory, catalog):
    # Edits create a separate set so a failed partial rerun cannot mix old and new takes.
    content = json.dumps(catalog, sort_keys=True, ensure_ascii=False)
    key = hashlib.sha256(content.encode()).hexdigest()[:12]
    return directory / "variations" / f"seed-{catalog['seed']}-{key}"


def publish_comparison(directory, catalog, suffix):
    template = Path(__file__).with_name("comparison.html").read_text(encoding="utf-8")
    # Never treat a title, label or filename as markup, including a literal closing script tag.
    data = json.dumps(catalog, ensure_ascii=False).replace("<", r"\u003c")
    publish(directory / f"choices{suffix}.json", catalog)
    return publish(directory / f"index{suffix}.html", template.replace("<!--CHOICES-->", data))


def compare_cuts(directory, movie_name, catalog, state):
    # Compare only successful renders of these facts at this quality. Construct
    # paths from the current request, never from an earlier report's path field.
    hd = state["quality"] == "qh"
    suffix, resolution = ("", "1080p60") if hd else (".preview", "480p15")
    reference = catalog["takes"][0]["sections"]
    takes, seen = [], set()
    for index in range(state["count"]):
        root = cut_dir(directory, index)
        story = root / f"rendered_storyboard{suffix}.json"
        movie = root / movie_name
        try:
            report = json.loads((root / f"review{suffix}.json").read_text(encoding="utf-8"))
            if report["verdict"] != "PASS" or report["cut_source"] != state["source"]:
                continue
            sections = json.loads(story.read_text(encoding="utf-8"))["sections"]
            if not isinstance(sections, list) or len(sections) != len(reference):
                continue
            clips = []
            for old, new in zip(sections, reference):
                sid = new["id"]
                if (
                    old != {**new, "composition": old["composition"]}
                    or old["composition"] != report["composition"][sid]
                ):
                    break
                check_composition(old["composition"], new["visual"])
                scene = sid.title().replace("_", "") + "Scene"
                clip = root / "media" / sid / "videos" / sid / resolution / f"{scene}.mp4"
                if not clip.is_file():
                    break
                clips.append(clip.relative_to(directory).as_posix())
            if len(clips) != len(sections) or not movie.is_file():
                continue
            key = json.dumps([s["composition"] for s in sections], sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            takes.append(
                {
                    "sections": sections,
                    "style": catalog["style"],
                    "recommended": index == 0,
                    "movie": movie.relative_to(directory).as_posix(),
                    "clips": clips,
                    "storyboard": story.relative_to(directory).as_posix(),
                    "repairs": {key: value["repairs"] for key,value in report.get("shot_checks",{}).items()
                                if value.get("repairs")},
                }
            )
        except (OSError, ValueError, TypeError, KeyError):
            continue
    if takes:
        return publish_comparison(directory, {**catalog, "takes": takes}, suffix)
