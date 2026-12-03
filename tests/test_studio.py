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


def test_cut_keeps_the_key_flags_for_the_captions():
    ws = [{"text": t, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, t in enumerate(["bir", "olma", "daraxt", "-", "mi?"])]
    ws[1]["key"] = ws[3]["key"] = ws[4]["key"] = True
    beat = {"i": 0, "w0": 0, "w1": 4}
    got = studio.run._beat_words(beat, {}, ws)  # no spelling pass: the path `studio.py cut` takes
    assert [bool(w.get("key")) for w in got][:2] == [False, True]
    assert bool(got[-1].get("key"))  # a flag on a glued ending stays on the whole word
    got = studio.run._beat_words(beat, {"fix": "bir olma daraxt - mi?"}, ws)
    assert bool(got[1].get("key"))


def ready_reel(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "REELS", tmp_path / "reels")
    monkeypatch.setattr(studio, "ENV_FILE", tmp_path / ".env")
    for name in studio.TG_NAMES:
        monkeypatch.delenv(name, raising=False)
    d = tmp_path / "reels" / "sinov"
    d.mkdir(parents=True)
    reel = {"durationS": 31.0, "words": [{"text": "olma"}]}
    reel["approved"] = studio.approval_hash(reel)
    (d / "reel.json").write_text(json.dumps(reel))
    (d / "index.tsx").write_text("")
    calls = []

    def fake(cmd, **kw):
        calls.append((cmd, kw))
        return studio.subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(studio.subprocess, "run", fake)
    return calls


def sends(calls):
    return [(cmd, kw) for cmd, kw in calls if any("tg_send.py" in str(c) for c in cmd)]


def test_render_without_a_token_warns_and_still_succeeds(tmp_path, monkeypatch, capsys):
    calls = ready_reel(tmp_path, monkeypatch)
    studio.main(["render", "sinov"])
    assert not sends(calls)
    assert "TELEGRAM_BOT_TOKEN <missing>" in capsys.readouterr().out


def test_render_sends_the_video_unless_told_not_to(tmp_path, monkeypatch, capsys):
    calls = ready_reel(tmp_path, monkeypatch)
    (tmp_path / ".env").write_text("OTHER=x\nexport TELEGRAM_BOT_TOKEN='sun-iy'\nTELEGRAM_CHAT_ID=1\n")
    studio.main(["render", "sinov", "--no-send"])
    assert not sends(calls)
    studio.main(["render", "sinov"])
    [(cmd, kw)] = sends(calls)
    assert cmd[2] == "--video" and cmd[3].endswith("sinov.mp4")
    assert kw["env"]["TELEGRAM_BOT_TOKEN"] == "sun-iy" and "OTHER" not in kw["env"]
    assert "sun-iy" not in " ".join(map(str, cmd)) + capsys.readouterr().out


def test_a_failed_upload_does_not_fail_the_render(tmp_path, monkeypatch, capsys):
    ready_reel(tmp_path, monkeypatch)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "sun-iy")
    monkeypatch.setattr(studio.subprocess, "run", lambda cmd, **kw: studio.subprocess.CompletedProcess(
        cmd, 1 if any("tg_send.py" in str(c) for c in cmd) else 0))
    studio.main(["render", "sinov"])
    assert "yuborilmadi" in capsys.readouterr().out
