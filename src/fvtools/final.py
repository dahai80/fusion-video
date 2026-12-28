import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from fvtools.review import inspect_motion, review


def section_ids(folder):
    board = folder / "storyboard.json"
    if board.is_file():
        ids = [s["id"] for s in json.loads(board.read_text(encoding="utf-8"))["sections"]]
    else:
        ids = sorted(
            (p.stem for p in folder.glob("section_*.py") if re.fullmatch(r"section_\d+", p.stem)),
            key=lambda name: int(name.split("_")[1]),
        )
    if not ids or ids != [f"section_{i}" for i in range(1, len(ids) + 1)]:
        raise ValueError("Expected consecutive sections in storyboard order")
    for sid in ids:
        if not (folder / f"{sid}.py").is_file():
            raise FileNotFoundError(f"Missing scene code: {sid}.py")
    return ids


def render(folder):
    folder = folder.resolve()
    ids = section_ids(folder)
    dest = folder / "final_hd"
    dest.mkdir(exist_ok=True)
    # Only replace the previous export after every fresh render and the merged film pass QA.
    with tempfile.TemporaryDirectory(dir=dest) as work:
        tmp = Path(work)
        paths = []
        for i, sid in enumerate(ids, 1):
            scene = f"Section{i}Scene"
            print(f"[render-final] {sid} -> {scene} (1080p60)", flush=True)
            subprocess.run(
                [sys.executable, "-m", "manim", "-qh", "-v", "WARNING", "--media_dir", str(tmp), f"{sid}.py", scene],
                cwd=folder,
                check=True,
            )
            path = tmp / "videos" / sid / "1080p60" / f"{scene}.mp4"
            defects = inspect_motion(path, generated=True)["findings"]
            if defects:
                raise ValueError(f"{sid}: {defects}")
            paths.append(path.relative_to(tmp))
        listing = tmp / "list.txt"
        listing.write_text("".join(f"file '{path}'\n" for path in paths), encoding="utf-8")
        out = tmp / "full_hd.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(listing),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out),
            ],
            check=True,
        )
        report = review(out)
        if report["verdict"] != "PASS" or report["video"]["size"] != "1920x1080" or report["motion"]["fps"] != 60:
            raise ValueError(f"HD review failed: {report['findings']}")
        target = dest / out.name
        report.update(path=str(target), sections=ids)
        out.replace(target)
        (dest / "review.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"[render-final] done: {target}")


if __name__ == "__main__":
    render(Path(sys.argv[1]))
