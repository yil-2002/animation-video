"""Motion Engine v2 planner: the model only chooses, code times; bad plans are rejected and repaired. The fixtures
are synthetic neutral text. Layout and validation must agree with the TypeScript side (same manifest.json)."""
import copy
import itertools
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import storyboard as sbm

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
SOURCE = json.loads((FIX / "storyboard_words.json").read_text())
PLAN = json.loads((FIX / "storyboard_plan.json").read_text())
BUILT = ROOT / "video" / "src" / "blueprint" / "storyboards" / "synthetic.storyboard.json"
WORDS, DURATION = SOURCE["words"], SOURCE["durationS"]


def errors(change) -> str:
    plan = copy.deepcopy(PLAN)
    change(plan["scenes"])
    return "\n".join(sbm.validate_storyboard(plan, WORDS, DURATION))


def test_the_fixture_plan_builds_the_committed_storyboard():
    assert sbm.validate_storyboard(PLAN, WORDS, DURATION) == []
    assert sbm.build_storyboard(PLAN, SOURCE) == json.loads(BUILT.read_text())


def test_words_are_copied_and_only_keywords_are_marked():
    plan = copy.deepcopy(PLAN)
    plan["scenes"][0]["text"] = "the model may not rewrite anything"
    sb = sbm.build_storyboard(plan, SOURCE)
    assert [(w["text"], w["startMs"], w["endMs"]) for w in sb["words"]] == \
        [(w["text"], w["startMs"], w["endMs"]) for w in WORDS]
    assert [i for i, w in enumerate(sb["words"]) if w["highlight"]] == [4, 12, 17, 32, 40]
    assert "rewrite" not in json.dumps(sb)


def test_timing_comes_from_the_words():
    sb = sbm.build_storyboard(PLAN, SOURCE)
    assert sb["scenes"][0]["start"] == 0 and sb["scenes"][1]["start"] == {"word": 6}
    for k, scene in enumerate(sb["scenes"]):
        first, frames = sbm.scene_span(PLAN["scenes"], WORDS, DURATION, k)
        for seconds in scene["anchors"].values():
            assert first <= round(seconds * sbm.FPS) < first + frames
    items = [sb["scenes"][2]["anchors"][f"item{n}"] for n in range(1, 6)]
    assert items == sorted(items) and len(set(items)) == 5


def test_items_are_spread_even_without_item_words_or_when_crowded():
    for change in (lambda s: s.pop("item_word_idx"), lambda s: s.update(item_word_idx=[16, 17, 18, 19, 20])):
        plan = copy.deepcopy(PLAN)
        change(plan["scenes"][2])
        first, frames = sbm.scene_span(plan["scenes"], WORDS, DURATION, 2)
        a = sbm.anchor_frames(plan["scenes"][2], WORDS, first, frames)
        times = [a[f"item{n}"] for n in range(1, 6)]
        assert all(later - earlier >= int(0.07 * frames) for earlier, later in zip(times, times[1:]))
        assert 0 < times[0] and times[-1] < frames


@pytest.mark.parametrize("change, message", [
    (lambda s: s[0].update(template="fireworks"), "unknown template"),
    (lambda s: s[0].update(template=["pour"]), "unknown template"),
    (lambda s: s[0].update(objects={"subject": "dragon"}), "unknown object"),
    (lambda s: s[0].update(objects={"subject": "kite"}), 'does not fit slot "subject"'),
    (lambda s: s[0].update(objects={"hero": "lantern"}), 'unknown slot "hero"'),
    (lambda s: s[0].update(objects=["lantern"]), "must map a slot"),
    (lambda s: s[0].update(start_word_idx=1), "must start at word 0"),
    (lambda s: s[1].update(start_word_idx=5), "must start at word 6"),  # overlap
    (lambda s: s[1].update(start_word_idx=8), "must start at word 6"),  # gap
    (lambda s: s[-1].update(end_word_idx=999), "not inside 0..41"),
    (lambda s: s[-1].update(end_word_idx=-1), "not inside 0..41"),
    (lambda s: s[-1].update(end_word_idx=39), "must end at word 41"),
    (lambda s: s[0].update(end_word_idx="5"), "must be integers"),
    (lambda s: s[0].update(end_word_idx=True), "must be integers"),
    (lambda s: (s[0].update(end_word_idx=1), s[1].update(start_word_idx=2)), "this template takes 3-6 s"),
    (lambda s: s[1].update(template="reveal-hide"), "twice in a row"),
    (lambda s: s[1].update(template="calm-end"), "only allowed as the last scene"),
    (lambda s: s[0].update(action_word_idx=30), "action_word_idx"),
    (lambda s: s[0].pop("action_word_idx"), "action_word_idx"),
    (lambda s: s[0].update(keyword_idx=[41]), "keyword_idx"),
    (lambda s: s[2].update(item_word_idx=[22, 22, 23, 24, 25]), "item_word_idx"),
])
def test_bad_plans_are_reported(change, message):
    assert message in errors(change)


@pytest.mark.parametrize("junk", [None, [], {}, {"scenes": []}, {"scenes": "x"}, {"scenes": [1]},
                                  {"scenes": [{}]}, {"scenes": [{"start_word_idx": 10 ** 9, "end_word_idx": 0}]}])
def test_junk_answers_never_raise(junk):
    assert sbm.validate_storyboard(junk, WORDS, DURATION)
    assert sbm.validate_storyboard(PLAN, [], DURATION)


SEGMENTS = sbm.segment(WORDS, DURATION)
ALLOWED = sbm.allowed_templates(SEGMENTS, WORDS, DURATION)


def good_answer() -> dict:
    scenes, previous = [], None
    for k, (first, _) in enumerate(SEGMENTS):
        previous = next(n for n in ALLOWED[k] if n != previous)
        scenes.append({"segment": k, "template": previous, "objects": {}, "keyword_idx": [first]})
    return {"scenes": scenes}


def plan(*answers):
    prompts, warnings = [], []

    def ask(prompt: str) -> str:
        prompts.append(prompt)
        x = answers[min(len(prompts), len(answers)) - 1]
        if isinstance(x, Exception):
            raise x
        return x if isinstance(x, str) else json.dumps(x)

    sb = sbm.plan_storyboard(SOURCE, ask=ask, log=lambda m: None, warn=warnings.append)
    return sb, prompts, warnings


def renderable(sb: dict, words: list = WORDS, duration: float = DURATION) -> None:
    starts = [0 if i == 0 else sbm.word_frame(words, s["start"]["word"]) for i, s in enumerate(sb["scenes"])]
    ends = starts[1:] + [sbm.total_frames(duration)]
    for k, (scene, a, b) in enumerate(zip(sb["scenes"], starts, ends)):
        meta = sbm.TEMPLATES[scene["template"]]
        assert (b - a) / sbm.FPS >= meta["seconds"][0]
        assert (b - a) / sbm.FPS <= meta["seconds"][1] or scene["hold"]
        assert not meta.get("lastOnly") or k == len(sb["scenes"]) - 1
        assert not k or scene["template"] != sb["scenes"][k - 1]["template"]
        assert all(a <= round(t * sbm.FPS) < b for t in scene["anchors"].values())
        sbm.layout(scene["template"], scene.get("objects"))


def test_code_cuts_the_scenes():
    assert SEGMENTS[0][0] == 0 and SEGMENTS[-1][1] == len(WORDS) - 1
    assert all(b + 1 == c for (_, b), (c, _) in zip(SEGMENTS, SEGMENTS[1:]))
    assert all(len(names) >= 2 for names in ALLOWED)
    assert 4 <= len(SEGMENTS) <= 8


def test_a_good_answer_is_used_as_it_is():
    answer = good_answer()
    sb, prompts, warnings = plan(answer)
    renderable(sb)
    assert len(prompts) == 1 and not warnings
    assert [s["template"] for s in sb["scenes"]] == [s["template"] for s in answer["scenes"]]
    assert [i for i, w in enumerate(sb["words"]) if w["highlight"]] == [a for a, _ in SEGMENTS]
    assert [(w["text"], w["startMs"], w["endMs"]) for w in sb["words"]] == \
        [(w["text"], w["startMs"], w["endMs"]) for w in WORDS]


def test_one_repair_then_only_the_wrong_choices_are_replaced():
    bad = good_answer()
    bad["scenes"][0]["template"] = "fireworks"
    bad["scenes"][1]["objects"] = {"hero": "dragon"}
    bad["scenes"][2]["keyword_idx"] = [999]
    sb, prompts, warnings = plan(bad)
    renderable(sb)
    assert len(prompts) == 2 and "IT HAD THESE PROBLEMS" in prompts[1] and "fireworks" in prompts[1]
    assert len(warnings) == 3
    assert [s["template"] for s in sb["scenes"][1:]] == [s["template"] for s in bad["scenes"][1:]]
    assert "objects" not in sb["scenes"][1]

    sb, prompts, warnings = plan(bad, good_answer())
    assert len(prompts) == 2 and not warnings


@pytest.mark.parametrize("junk", ["not json", "[]", "{}", '{"scenes": "x"}', '{"scenes": [1, null]}',
                                  '{"scenes": [{"segment": 0, "template": ["pour"], "objects": [1], "keyword_idx": 5}]}',
                                  json.dumps({"scenes": [{"segment": k, "template": "part-reveal"} for k in range(9)]})])
def test_whatever_the_model_sends_a_reel_is_built(junk):
    sb, prompts, warnings = plan(junk)
    renderable(sb)
    assert len(prompts) == 2 and warnings


def test_a_failed_repair_call_keeps_the_first_answer_but_no_answer_at_all_fails():
    sb, prompts, warnings = plan("{}", RuntimeError("503"))
    renderable(sb)
    assert "repair call failed" in warnings[0]
    with pytest.raises(RuntimeError):
        plan(RuntimeError("503"))


@pytest.mark.parametrize("gap_s", [9.5, 15.0])
def test_a_stretch_too_long_to_split_is_held(gap_s):
    shift = int(gap_s * 1000)
    words = [dict(w, startMs=w["startMs"] + (shift if i > 20 else 0), endMs=w["endMs"] + (shift if i >= 20 else 0))
             for i, w in enumerate(WORDS)]
    source = dict(SOURCE, words=words, durationS=DURATION + gap_s)
    sb = sbm.plan_storyboard(source, ask=lambda p: "{}", log=lambda m: None, warn=lambda m: None)
    renderable(sb, words, source["durationS"])
    held = [s for s in sb["scenes"] if s.get("hold")]
    assert held
    for s in held:  # the beats stay within the template's longest length, then the picture rests
        start = 0 if s["start"] == 0 else words[s["start"]["word"]]["startMs"] / 1000
        assert max(s["anchors"].values()) - start <= sbm.TEMPLATES[s["template"]]["seconds"][1]


def test_the_prompt_asks_only_for_choices():
    p = sbm.prompt_for(SOURCE)
    assert f"SEGMENT {len(SEGMENTS) - 1} | allowed templates: " in p and "41:" in p
    assert "start_word_idx" not in p and "MINIMUM" not in p
    assert "Allah is never depicted" in p and "words are never changed" in p
    assert all(name in p for name in sbm.TEMPLATES)
    assert "- rug:" not in p and "- window:" not in p  # scenery is not choosable


def choices(name: str):
    """every slot filled with every object it accepts, one slot at a time, plus the largest mix"""
    slots = [p for p in sbm.TEMPLATES[name]["places"] if "slot" in p]
    yield {}
    for p in slots:
        for obj in p["accept"]:
            yield {p["slot"]: obj}
    for k in range(8):
        yield {p["slot"]: p["accept"][k % len(p["accept"])] for p in slots}


def test_every_accepted_object_rests_inside_the_safe_zone():
    for name in sbm.TEMPLATES:
        for objects in choices(name):
            for placed in sbm.layout(name, objects):
                assert sbm.unsafe(placed) is None, (name, objects, sbm.unsafe(placed))


def test_no_slot_accepts_an_object_it_would_have_to_shrink_too_much():
    """A detailed object drawn under 70 % of its catalog size is unreadable on a phone: leave it off that slot."""
    for name, meta in sbm.TEMPLATES.items():
        for place in (p for p in meta["places"] if "slot" in p):
            assert place["default"] in place["accept"]
            for obj in place["accept"]:
                q = next(x for x in sbm.layout(name, {place["slot"]: obj}) if x["slot"] == place["slot"])
                assert q["s"] >= 0.7 - 1e-9, (name, place["slot"], obj, q["s"])


@pytest.mark.parametrize("name", ["shelf-collect", "pour", "pile-block"])
def test_objects_chosen_for_neighbouring_slots_never_collide(name):
    """Largest case of every pair of choosable places (a "_side" object is drawn in front of its own item)."""
    slots = [p for p in sbm.TEMPLATES[name]["places"] if "slot" in p]
    for a, b in itertools.combinations(slots, 2):
        if a["slot"].split("_side")[0] == b["slot"].split("_side")[0]:
            continue
        for x, y in itertools.product(a["accept"], b["accept"]):
            placed = {p["slot"]: p for p in sbm.layout(name, {a["slot"]: x, b["slot"]: y}) if p["slot"]}
            boxes = []
            for slot in (a["slot"], b["slot"]):
                q = placed[slot]
                left, right, top, bottom = sbm.box_of(q["obj"], q["crate"])
                boxes.append((q["x"] + left * q["s"], q["x"] + right * q["s"],
                              q["y"] + top * q["s"], q["y"] + bottom * q["s"]))
            (l1, r1, t1, b1), (l2, r2, t2, b2) = boxes
            overlap = min(r1, r2) - max(l1, l2), min(b1, b2) - max(t1, t2)
            assert overlap[0] <= 4 or overlap[1] <= 12, (a["slot"], x, b["slot"], y, overlap)


def test_the_default_model_is_the_pipeline_fallback_chain(monkeypatch):
    import run

    asked = []
    monkeypatch.setattr(run, "_ask_planner", lambda prompt: asked.append(prompt) or json.dumps(good_answer()))
    renderable(sbm.plan_storyboard(SOURCE))
    assert len(asked) == 1 and "SEGMENTS" in asked[0]


def node_runs_typescript() -> bool:
    if not shutil.which("node"):
        return False
    version = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout
    return int(version.lstrip("v").split(".")[0]) >= 24


@pytest.mark.skipif(not node_runs_typescript(), reason="needs Node 24+ (runs TypeScript directly)")
def test_typescript_lays_out_exactly_like_python():
    cases = [(n, o) for n in sbm.TEMPLATES for o in choices(n)]
    script = ('import {layoutOf} from "./src/blueprint/templates/meta.ts";'
              'const c = JSON.parse(process.argv[1]);'
              'console.log(JSON.stringify(c.map(([n, o]) => layoutOf(n, o).map((p) => [p.obj.id, p.x, p.y, p.s]))));')
    out = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cases)],
                         cwd=ROOT / "video", capture_output=True, text=True, check=True).stdout
    for (name, objects), ts in zip(cases, json.loads(out), strict=True):
        py = [[p["obj"], p["x"], p["y"], p["s"]] for p in sbm.layout(name, objects)]
        assert [q[0] for q in py] == [q[0] for q in ts], (name, objects)
        for a, b in zip(py, ts, strict=True):
            assert a[1:] == pytest.approx(b[1:]), (name, objects, a, b)


def test_weigh_and_pour_are_offered_only_for_their_own_topic():
    def offered(text):
        words = [{"text": t, "startMs": i * 600, "endMs": i * 600 + 500} for i, t in enumerate(text.split())]
        segs = sbm.segment(words, len(words) * 0.6)
        return {n for names in sbm.allowed_templates(segs, words, len(words) * 0.6) for n in names}

    plain = "Qalb pok bo'lsa duo ijobat bo'ladi. Pulpa sabr qiling. Alloh sizni ko'radi va eshitadi doimo shunday."
    assert not offered(plain + " " + plain) & {"weigh", "pour"}
    assert "weigh" in offered("Savdogar tarozida o‘lchaganda xaridorni aldamasin. " * 4)
    assert "pour" in offered("Uyingizga mehmon kelsa dasturxon yozib choy quying. " * 4)
    for name in ("reveal-hide", "pile-block", "shelf-collect", "part-reveal", "calm-end"):
        assert not sbm.TEMPLATES[name].get("onlyForWords"), name


def test_every_universal_object_can_be_placed_and_has_a_meaning():
    new = ["open-book", "compass", "heart-vessel", "shield", "hourglass", "stairs", "seed-sprout", "quill-scroll",
           "chest", "coin-stack", "mirror", "chains", "arch-gate", "dark-cloud", "tasbih"]
    accepted = {a for t in sbm.TEMPLATES.values() for p in t["places"] for a in p.get("accept", [])}
    for k in new:
        assert sbm.OBJECTS[k]["tags"] and k in accepted, k
