"""Preserve expressed contact when a compact answer treats components as strangers."""

import re

from fvtools.illustrations import drawing, identity


def _grip(tool, load, seconds):
    # The gripper moves with the end of a telescoping arm. Closing the
    # fingers and lifting use different sets of layers. Only after contact
    # is the load on the same transform as the fingers.
    layers = drawing("arm")
    layers.append(["symbol", identity(load), 79, 93, 19])
    reach = {"parts": [{"part": 7, "stretch": [1, 1.8], "pivot": [79, 32]}, {"part": [8, 9, 10], "by": [0, 22.4]}]}
    close = {"parts": [{"part": 9, "by": [2, 0]}, {"part": 10, "by": [-2, 0]}]}
    lift = {
        "parts": [{"part": 7, "stretch": [1, 0.42], "pivot": [79, 32]}, {"part": [8, 9, 10, 11], "by": [0, -29.232]}]
    }
    return {
        "art": {tool: layers},
        "beats": [
            {tool: reach, "seconds": seconds},
            {tool: close, "seconds": 0.55},
            {tool: lift, "seconds": seconds},
        ],
    }


def _drop(item, source, surface, seconds):
    # Local space keeps the falling subject between the two surfaces.
    layers = [
        ["symbol", identity(source), 50, 14, 51],
        ["symbol", identity(surface), 50, 90, 78],
        ["symbol", identity(item), 50, 40, 15],
    ]
    return {
        "art": {item: layers},
        "beats": [
            {item: {"part": 3, "to": [50, 79]}, "seconds": seconds, "ease": "in"},
            {
                item: {
                    "parts": [
                        {"part": 3, "opacity": 0, "stretch": [2, 0.25]},
                        {"part": 2, "scale": 1.24, "effect": "wave"},
                    ]
                },
                "seconds": 1.2,
                "ease": "out",
            },
        ],
    }


def joint_action(text, names, designs, zh):
    # A full drawing with local movement already describes how its parts interact.
    if any(
        any(("parts" in move or "part" in move) for beat in d["beats"] for move in beat["moves"].values())
        for d in designs
    ):
        return
    kinds = {identity(k): k for k in names}
    seconds = max(0.85, designs[0]["beats"][0]["seconds"]) if designs else 1.4
    if (
        len(names) == 2
        and "arm" in kinds
        and re.search(r"夹起|抓起|拾起|pick[s]? up|lift\w*|grip\w*", text, re.IGNORECASE)
    ):
        tool = kinds["arm"]
        load = next(k for k in names if k != tool)
        if identity(load) != "node":
            title = f"{tool}夹起{load}" if zh else f"{tool} lifts {load}"
            return title, tool, _grip(tool, load, seconds)
    if (
        len(names) == 3
        and {"cloud", "surface", "water"} <= kinds.keys()
        and re.search(r"落下|下落|fall\w*", text, re.IGNORECASE)
    ):
        item, source = kinds["water"], kinds["cloud"]
        title = f"{item}从{source}落下" if zh else f"{item} falls from {source}"
        return title, item, _drop(item, source, kinds["surface"], seconds)
