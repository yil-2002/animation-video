"""Story reels start on the first sound and keep a tail after the last one, whatever Whisper's times say."""
import shutil
import subprocess

import numpy as np
import pytest

import run

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")


def seconds(path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def tone_between(path, a: float, b: float, total: float) -> None:
    """Silence with a 300 Hz "voice" from a to b."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"aevalsrc=0.4*sin(2*PI*300*t)*between(t\\,{a}\\,{b}):d={total}:s=44100", str(path)], check=True)


def words(*spans):
    return [{"startMs": 0, "endMs": 0, "words": [{"startMs": a, "endMs": b} for a, b in spans]}]


@pytest.mark.parametrize("whisper_start", [100, 700, 1000])  # early, a little early, late
def test_the_reel_starts_on_the_sound_not_on_whispers_time(tmp_path, whisper_start):
    mp3 = tmp_path / "voice.mp3"
    tone_between(mp3, 0.8, 3.0, 3.0)
    beats = words((whisper_start, 1400), (1500, 1900))
    assert run.trim_lead(mp3, beats) == pytest.approx(0.75, abs=0.03)
    assert run.voice_onset(mp3) == pytest.approx(run.HOOK_LEAD_MS / 1000, abs=0.015)
    assert beats[0]["words"][0]["startMs"] == run.HOOK_LEAD_MS and beats[0]["words"][1]["startMs"] == pytest.approx(750, abs=30)
    assert seconds(mp3) == pytest.approx(2.25, abs=0.08)
    assert run.trim_lead(mp3, beats) == pytest.approx(0.0, abs=0.015)


def test_a_stray_click_is_not_the_voice():
    rms = np.array([1.0] * 4 + [0.001] * 20 + [1.0] * 30)
    assert run.onset_frame(rms, 0.1) == 24


def test_a_short_stop_inside_the_word_does_not_end_it():
    rms = np.array([1.0] * 20 + [0.01] * 12 + [1.0] * 10 + [0.01] * 40 + [1.0] * 10)
    assert run.end_frames(rms, 0.1, 10) == (42, 82)


def test_the_tail_is_found_when_whisper_ends_the_word_early(tmp_path):
    wav = tmp_path / "a.wav"
    tone_between(wav, 0.5, 2.3, 5.0)
    end, nxt = run.speech_tail(wav, 0.0, 2.1)
    assert end == pytest.approx(2.3, abs=0.03) and nxt is None


def test_end_on_silence_keeps_the_tail(tmp_path):
    mp3 = tmp_path / "voice.mp3"
    tone_between(mp3, 0.0, 6.0, 6.0)
    assert run.end_on_silence(mp3, 3.0, 4.6, tail=run.TAIL_S) == pytest.approx(3.35)


def test_speech_that_goes_on_is_not_taken_for_the_tail(tmp_path):
    wav = tmp_path / "a.wav"
    tone_between(wav, 0.5, 3.0, 5.0)  # the speaker goes on 0.9 s after "the last word"
    assert run.speech_tail(wav, 0.0, 2.1) is None


def test_a_voice_starting_too_early_gets_a_breath_of_silence(tmp_path):
    mp3 = tmp_path / "voice.mp3"
    tone_between(mp3, 0.01, 2.0, 2.0)
    beats = words((0, 600))
    assert run.trim_lead(mp3, beats) < 0
    assert run.voice_onset(mp3) == pytest.approx(run.HOOK_LEAD_MS / 1000, abs=0.015)
