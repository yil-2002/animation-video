"""run.py --engine blueprint: same cut voice, no pictures / Veo / queue, nothing recorded on a dry run; the used
audio span is kept as sealed FLAC. Synthetic data only."""
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

import blueprint
import keep
import run
from run import VoiceCut

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
SOURCE = json.loads((FIX / "storyboard_words.json").read_text())


PLAN = '{"scenes": []}'  # every choice then comes from code


def synthetic_cut() -> VoiceCut:
    words = [dict(w, highlight=False) for w in SOURCE["words"]]
    beats = [{"words": words[:16]}, {"words": words[16:]}]
    return VoiceCut("syn_1", beats, {}, [[10.0, 20.0], [4.0, 6.0]], words[-1]["endMs"] / 1000 + 0.2, 0.0, 4.0, 20.0)


def test_blueprint_props_come_from_the_cut_voice(tmp_path):
    ended = []
    path = blueprint.make({"url": "u"}, synthetic_cut(), {"title": "t", "caption": "c"}, lambda prompt: PLAN,
                          lambda mp3, end, total: ended.append((mp3, end, total)), out=tmp_path, public=tmp_path,
                          handle="@demo", lufs=lambda p: -14.1)
    props = json.loads(path.read_text())
    assert props["voice"] == "clips/syn_1/voice.mp3" and props["voiceLufs"] == -14.1 and props["channel"] == "demo"
    assert [w["text"] for w in props["words"]] == [w["text"] for w in SOURCE["words"]]
    assert props["durationS"] * 1000 >= SOURCE["words"][-1]["endMs"] + blueprint.TAIL_MS
    assert ended == [(tmp_path / props["voice"], SOURCE["words"][-1]["endMs"] / 1000, props["durationS"])]
    assert props["_meta"]["composition"] == "BlueprintReel" and props["_meta"]["caption"] == "c"


def test_a_useless_answer_still_makes_a_reel(tmp_path):
    path = blueprint.make({"url": "u"}, synthetic_cut(), {}, lambda prompt: "nonsense", lambda *a: None, out=tmp_path,
                          public=tmp_path, handle="demo", lufs=lambda p: None)
    assert json.loads(path.read_text())["scenes"]


def forbid(name: str):
    def stop(*a, **k):
        raise AssertionError(f"{name} must not be called by the blueprint engine")
    return stop


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    """run.main() with the lecture, the planners and the voice cut replaced; pictures and Veo are forbidden."""
    import flow_queue
    import veo

    seen = {"made": [], "persist": [], "pick": [], "queue": []}
    beats = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "a."} for i in range(4)]
    clip = {"start_i": 0, "end_i": 3, "beats": [{"i": i} for i in range(4)]}
    monkeypatch.setattr(run, "WORK", tmp_path / "work")
    monkeypatch.setattr(run, "STATE", tmp_path / "state" / "processed.json")
    monkeypatch.setattr(run, "safe_lecture", lambda v, d, **k: seen["persist"].append(k["persist"]) or (d, []))
    monkeypatch.setattr(run, "pick_video", lambda skip, **k: seen["pick"].append(k) or {"id": "syn", "url": "u"})
    monkeypatch.setattr(run, "make_beats", lambda words: beats)
    monkeypatch.setattr(run, "plan", lambda b, d, queue=True: seen["queue"].append(queue) or {"clips": [dict(clip)]})
    monkeypatch.setattr(run, "add_hook", lambda c, b, d, **k: c)
    monkeypatch.setattr(run, "_complete_span", lambda a, z, b: (a, z))
    monkeypatch.setattr(run, "cut_voice", lambda *a, **k: "cut")
    monkeypatch.setattr(blueprint, "make", lambda v, cut, *a, **k: seen["made"].append(cut))
    for module, name in ((run, "generate"), (run, "build_props"), (veo, "animate"), (veo, "animate_shots"),
                         (flow_queue, "mark_used"), (flow_queue, "purge_old_style")):
        monkeypatch.setattr(module, name, forbid(name))

    def start(*args: str) -> dict:
        monkeypatch.setattr(sys, "argv", ["run.py", *args])
        run.main()
        return seen

    return start


def test_dry_run_records_nothing_and_spends_nothing(pipeline):
    seen = pipeline("--engine", "blueprint", "--dry-run")
    assert seen["made"] == ["cut"] and seen["persist"] == [False]
    assert seen["pick"] == [{"pictures": False, "persist": False}]
    assert not run.STATE.exists()


def test_a_blueprint_production_run_marks_the_lecture_processed(pipeline):
    pipeline("--engine", "blueprint")
    assert json.loads(run.STATE.read_text()) == ["syn"]


@pytest.mark.parametrize("args", [("--engine", "hybrid", "--dry-run"), ("--prepare", "2"), ("--flow", "1")])
def test_flags_that_do_not_fit_the_engine_are_refused(pipeline, args):
    with pytest.raises(SystemExit):
        pipeline(*args)


def test_the_default_engine_is_blueprint_and_never_touches_the_queue(pipeline):
    seen = pipeline()
    assert seen["made"] == ["cut"] and seen["queue"] == [False]
    assert seen["pick"] == [{"pictures": False, "persist": True}]


def test_the_archived_hybrid_engine_is_still_selectable(pipeline, monkeypatch):
    monkeypatch.setattr(run, "pick_video", lambda skip: {"id": "syn", "url": "u"})  # called as before: no flags
    with pytest.raises(AssertionError, match="generate"):
        pipeline("--engine", "hybrid")


def test_the_reel_workflow_runs_hybrid_steps_only_when_asked():
    text = (ROOT / ".github" / "workflows" / "reel.yml").read_text()
    assert "ENGINE: ${{ inputs.engine || 'blueprint' }}" in text and '--engine "$ENGINE"' in text
    assert "src/blueprint/index.tsx BlueprintReel" in text
    for step in ("Mac Flow worker alerts", "Queue the next reels' pictures for the Mac"):
        body = text[text.index(step):]
        assert "env.ENGINE == 'hybrid'" in body[:body.index("run:")], step


def test_the_used_span_is_kept_as_sealed_flac(tmp_path, monkeypatch):
    monkeypatch.setenv("VAULT_KEY", "t" * 40)  # a throwaway test key
    d = tmp_path / "work" / "syn"
    d.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=300:d=25", "-ac", "1",
                    str(d / "source.m4a")], check=True)
    (d / "audio.mp3").write_bytes(b"re-encoded copy, not the source")
    cut = tmp_path / "cut.json"
    cut.write_text(json.dumps({"vid": "syn", "clip_id": "syn_1", "pieces": [[10.0, 20.0], [4.0, 6.0]], "words": []}))
    sealed = keep.seal(cut, tmp_path / "work")
    assert sealed is not None and sealed.read_bytes()[:8] != b"clip.flac"
    assert list(sealed.parent.iterdir()) == [sealed]  # no plain copy left behind
    assert "syn" not in sealed.name  # the public release must not name the lecture
    plain = tmp_path / "opened.tar"
    subprocess.run(["bash", str(keep.VAULT_SH), "open", str(sealed), str(plain)], check=True)
    with tarfile.open(plain) as t:
        meta = json.loads(t.extractfile("cut.json").read())
        flac = tmp_path / "clip.flac"
        flac.write_bytes(t.extractfile("clip.flac").read())
    assert meta["offsetS"] == 4.0 and meta["source"] == "source.m4a" and meta["pieces"][0] == [10.0, 20.0]
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name:format=duration", "-of",
                            "json", str(flac)], capture_output=True, text=True, check=True).stdout
    info = json.loads(probe)
    assert info["streams"][0]["codec_name"] == "flac" and float(info["format"]["duration"]) == pytest.approx(16, abs=0.1)


def test_keep_without_a_source_is_reported(tmp_path):
    cut = tmp_path / "cut.json"
    cut.write_text(json.dumps({"vid": "gone", "clip_id": "gone_1", "pieces": [[0, 1]]}))
    assert keep.seal(cut, tmp_path) is None


def test_the_dry_run_workflow_cannot_publish_anything():
    text = (ROOT / ".github" / "workflows" / "blueprint-dryrun.yml").read_text()
    code = "\n".join(line.split(" #")[0] for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "run.py --engine blueprint --dry-run" in code and "keep.py --no-upload" in code
    assert "contents: read" in code and "contents: write" not in code and "schedule" not in code
    for forbidden in ("TELEGRAM", "tg_send", "git push", "vault.sh lock", "release upload", "flow_queue", "cache/save",
                      "plan.json", "work/"):
        assert forbidden not in code, forbidden
