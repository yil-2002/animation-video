import json

import pytest

import studio


def words(*texts):
    return [{"text": t, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, t in enumerate(texts)]


def test_fixes_change_text_only():
    got = studio.apply_fixes(words("ʻozini", "kuzat", "di."), {"1": "kuzatdi.", "2": "-"})
    assert [w["text"] for w in got] == ["oʻzini", "kuzatdi.", "-"] and got[1]["start"] == 0.5
    with pytest.raises(SystemExit):
        studio.apply_fixes(words("a"), {"5": "b"})


def test_clip_phrases_point_into_the_whole_lecture():
    beats = studio.clip_beats(words(*["soʻz."] * 20), 5, 16)
    assert beats[0]["w0"] == 5 and beats[-1]["w1"] == 16 and [b["i"] for b in beats] == list(range(len(beats)))


def test_render_is_refused_until_the_exact_text_is_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "REELS", tmp_path)
    monkeypatch.setattr(studio.subprocess, "run", lambda *a, **k: pytest.fail("must not render"))
    (tmp_path / "sinov").mkdir()
    reel = {"slug": "sinov", "words": [{"text": "bir"}, {"text": "ikki"}], "durationS": 3, "voiceLufs": -14}
    path = tmp_path / "sinov" / "reel.json"
    path.write_text(json.dumps(reel))
    with pytest.raises(SystemExit, match="not approved"):
        studio.main(["render", "sinov"])
    studio.main(["approve", "sinov"])
    assert studio.is_approved(json.loads(path.read_text()))
    fixes = tmp_path / "f.json"
    fixes.write_text('{"1": "uch"}')
    studio.main(["text", "sinov", "--fixes", str(fixes)])  # any change withdraws the approval
    assert not studio.is_approved(json.loads(path.read_text()))


def test_reels_with_lecture_text_never_reach_git():
    ignored = (studio.run.ROOT / ".gitignore").read_text()
    assert "/video/src/reels/*/" in ignored and "!/video/src/reels/demo/" in ignored
    for bad in ("demo", "Bad_Slug", "../x"):
        with pytest.raises(SystemExit):
            studio.check_slug(bad)
