"""Local, replayable choices for a single validated storyboard."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from fvtools.composition import linked_groups


def board(style, sections):
    return {"style": style, "sections": [vars(s) for s in sections]}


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
