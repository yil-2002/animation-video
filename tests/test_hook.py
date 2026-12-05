"""Story reels start on their first word: the silence before it is cut and every time moves with it."""
import shutil
import subprocess

import pytest

import run

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")


def seconds(path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def test_the_lead_before_the_first_word_is_cut(tmp_path):
    mp3 = tmp_path / "voice.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=3", str(mp3)],
                   check=True)
    beats = [{"startMs": 700, "endMs": 0, "words": [{"startMs": 800, "endMs": 1100}, {"startMs": 1200, "endMs": 1500}]}]
    assert run.trim_lead(mp3, beats) == pytest.approx(0.74)
    assert [w["startMs"] for w in beats[0]["words"]] == [run.HOOK_LEAD_MS, 460] and beats[0]["startMs"] == 0
    assert seconds(mp3) == pytest.approx(2.26, abs=0.08)
    assert run.trim_lead(mp3, beats) == 0.0
