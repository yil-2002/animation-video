"""The audio proof-reader only approves a text on its own when the answer is safe."""
import json

import pytest

import verify

WORDS = ["Bugun", "kitopni", "yahshi", "oqidim", "asta", "sekin."]  # synthetic text
GOOD = ["Bugun", "kitobni", "yaxshi", "oʻqidim", "asta-sekin.", "-"]


def run_with(tmp_path, words=GOOD, confidence=96, doubts=()):
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"synthetic")
    seen = []

    def ask(prompt, data):
        seen.append((prompt, data))
        return "```json\n" + json.dumps({"words": words, "confidence": confidence, "doubts": list(doubts)}) + "\n```"

    got = verify.verify_transcript(audio, WORDS, ask)
    assert seen[0][1] == b"synthetic" and "5: sekin." in seen[0][0]
    return got


def test_a_confident_spelling_pass_is_approved(tmp_path):
    got = run_with(tmp_path)
    assert got["auto"] and got["verified_text"] == "Bugun kitobni yaxshi oʻqidim asta-sekin."
    assert got["fixes"] == {"1": "kitobni", "2": "yaxshi", "3": "oʻqidim", "4": "asta-sekin.", "5": "-"} and got["confidence"] == 96


@pytest.mark.parametrize("kw", [{"confidence": 89}, {"doubts": [2]},
                                {"words": ["Bugun", "daftarni", "yaxshi", "oqidim", "asta", "sekin."]},
                                {"words": ["Bugun", "kitopni", "-", "oqidim", "asta", "sekin."]}])
def test_doubt_or_a_rewrite_waits_for_a_person(tmp_path, kw):
    got = run_with(tmp_path, **kw)
    assert not got["auto"]
    assert "daftarni" not in got["verified_text"]


def test_a_wrong_token_count_is_refused(tmp_path):
    with pytest.raises(ValueError):
        run_with(tmp_path, words=GOOD[:-1])


def test_the_command_approves_only_a_safe_answer(tmp_path, monkeypatch):
    import run
    import studio

    monkeypatch.setattr(studio, "REELS", tmp_path / "reels")
    monkeypatch.setattr(studio, "STUDIO", tmp_path / "work")
    monkeypatch.setattr(run, "PUBLIC", tmp_path)
    monkeypatch.setattr(studio, "gemini_pool", lambda: ["a key"])
    (tmp_path / "voice.mp3").write_bytes(b"synthetic")
    path = tmp_path / "reels" / "reel-x" / "reel.json"
    path.parent.mkdir(parents=True)

    def go(confidence):
        words = [{"text": t, "startMs": i * 100, "endMs": i * 100 + 90, "highlight": False} for i, t in enumerate(WORDS)]
        path.write_text(json.dumps({"slug": "reel-x", "durationS": 2, "voice": "voice.mp3", "voiceLufs": -14,
                                    "words": words, "review": True}))
        monkeypatch.setattr(verify, "gemini_asker", lambda pool, models: lambda p, a: json.dumps(
            {"words": GOOD, "confidence": confidence, "doubts": []}))
        studio.main(["verify", "reel-x"])
        return json.loads(path.read_text())

    reel = go(95)
    assert studio.is_approved(reel) and [w["text"] for w in reel["words"]][-1] == "asta-sekin."
    assert reel["words"][-1]["endMs"] == 590  # the joined word stays on screen for both tokens
    with pytest.raises(SystemExit) as stop:
        go(70)
    assert stop.value.code == 2 and not studio.is_approved(json.loads(path.read_text()))
