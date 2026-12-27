import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from fvtools import sfx, review, foley, deep  # noqa: E402


@pytest.fixture(scope="module")
def tiny_video(tmp_path_factory):
    # 3s color-bars clip with a tone, one hard cut in the middle
    out = tmp_path_factory.mktemp("vid") / "tiny.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "lavfi", "-i", "testsrc=duration=1.5:size=320x240:rate=15",
           "-f", "lavfi", "-i", "testsrc2=duration=1.5:size=320x240:rate=15",
           "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
           "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]",
           "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    return out


def test_sfx_synthesis(tmp_path):
    for name in sfx.RECIPES:
        p = sfx.get(name)
        assert p.exists() and p.stat().st_size > 4000


def test_probe_reports_streams(tiny_video):
    info = review.probe(tiny_video)
    assert float(info["format"]["duration"]) == pytest.approx(3.0, abs=0.2)


def test_review_finds_tone(tiny_video):
    rep = review.review(tiny_video, min_lufs=-40, max_lufs=-5)
    assert rep["loudness"] is not None
    assert rep["verdict"] in ("PASS", "FAIL")


def test_cuts_detects_hard_cut(tiny_video):
    ts = review.cuts(tiny_video)
    assert any(abs(t - 1.5) < 0.3 for t in ts)


def test_foley_track_matches_duration(tiny_video, tmp_path):
    wav = tmp_path / "foley.wav"
    n = foley.build_foley_track(tiny_video, wav, 3.0, section_starts=[0.0, 1.5])
    assert n >= 2
    dur = float(subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(wav)], capture_output=True, text=True).stdout)
    assert dur == pytest.approx(3.0, abs=0.2)


def test_deep_review_verdict(tiny_video, tmp_path):
    rep = deep.deep_review(tiny_video, expected_bg="#101010")
    assert rep["verdict"] in ("PASS", "FAIL")
    assert "color" in rep and "joins" in rep


def test_deep_join_findings_shape(tiny_video, tmp_path):
    rep = deep.check_join(tiny_video, 1.5, tmp_path)
    assert "findings" in rep and "t" in rep


def test_canvas_scene_all_kinds(tmp_path):
    from fvtools import canvas_scene
    for kind in ("title", "lower_third", "stat_card", "quote_card"):
        out = tmp_path / f"{kind}.mp4"
        canvas_scene.render(kind, "A", "B", out, dur=1.0)
        assert out.exists() and out.stat().st_size > 4000
