"""Planner and validator of Motion Engine v2 storyboards (video/src/blueprint/).

Code cuts the speech into scenes from the word times and offers each the templates that fit its length. The model only
CHOOSES a template, catalog objects and key words per scene; a choice still wrong after one repair is replaced by the
first clean one, so a bad answer never stops a reel. Seconds, frames, the Blueprint -> Action -> Solid moments and
the captions are computed by code, and the speaker's words are copied from the transcript. Templates, slots, durations, objects and the safe zone come from
video/src/blueprint/manifest.json, the same file the Remotion side reads.

    python pipeline/storyboard.py words.json --out work/storyboard/x.storyboard.json
    python pipeline/storyboard.py words.json --print-prompt            # no model call
    python pipeline/storyboard.py words.json --answer plan.json --out x  # validate and build a ready answer

words.json: {"id", "channel", "voice", "durationS", "words": [{"text", "startMs", "endMs"}]}
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "video" / "src" / "blueprint" / "manifest.json").read_text())
FPS: int = MANIFEST["fps"]
SAFE: dict = MANIFEST["safe"]
OBJECTS: dict = MANIFEST["objects"]
TEMPLATES: dict = MANIFEST["templates"]
REPAIRS = 1  # wrong choices are sent back with their errors once, then replaced by code
MIN_SCENE_S, GOOD_SCENE_S, LONG_SCENE_S = 3.0, 4.8, 6.0
ITEM_WINDOW, ITEM_GAP = (0.18, 0.88), 0.08  # where the five list items may light, as parts of the scene


class PlanError(ValueError):
    """The model's plan is still wrong after the repairs."""

    def __init__(self, errors: list[str]):
        super().__init__("storyboard plan rejected:\n- " + "\n- ".join(errors))
        self.errors = errors


# ------------------------------------------------------------------ frames
def _round(x: float) -> int:
    return math.floor(x + 0.5)  # JavaScript Math.round


def total_frames(duration_s: float) -> int:
    return math.ceil(duration_s * FPS) + 1


def word_frame(words: list[dict], i: int) -> int:
    return _round(words[i]["startMs"] / 1000 * FPS)


def scene_span(scenes: list[dict], words: list[dict], duration_s: float, k: int) -> tuple[int, int]:
    """(first frame, length) of scene k: it starts on its first word (the first scene at 0)."""
    start = lambda n: 0 if n == 0 else word_frame(words, scenes[n]["start_word_idx"])
    end = start(k + 1) if k + 1 < len(scenes) else total_frames(duration_s)
    return start(k), end - start(k)


# ------------------------------------------------------------------ layout and safe zone (templates/meta.ts)
def box_of(obj: str, crate: list[float] | None = None) -> tuple[float, float, float, float]:
    if obj == "crate":
        return (-crate[0] / 2, crate[0] / 2, -crate[1], 0)
    return tuple(OBJECTS[obj]["box"])


def layout(template: str, objects: dict | None = None) -> list[dict]:
    objects = objects or {}
    places = TEMPLATES[template]["places"]
    for slot in objects:
        if not any(p.get("slot") == slot for p in places):
            raise ValueError(f'unknown slot "{slot}"')
    out = []
    for p in places:
        obj = objects.get(p.get("slot"), p.get("default")) if "slot" in p else p["obj"]
        if obj not in OBJECTS:
            raise ValueError(f'unknown object "{obj}"')
        if "slot" in p and obj not in p["accept"]:
            raise ValueError(f'"{obj}" does not fit slot "{p["slot"]}" ({", ".join(p["accept"])})')
        crate = p.get("crate") if obj == "crate" else None
        s = p["s"]
        if "fit" in p:  # a larger object shrinks to the room of its slot, never grows
            left, right, top, bottom = box_of(obj, crate)
            s = min(s, p["fit"][0] / (right - left), p["fit"][1] / (bottom - top))
        out.append({"obj": obj, "crate": crate, "x": p["x"], "y": p["y"], "s": s, "slot": p.get("slot")})
    return out


def unsafe(placed: dict) -> str | None:
    left, right, top, bottom = box_of(placed["obj"], placed.get("crate"))
    s = placed["s"]
    l, r = placed["x"] + left * s, placed["x"] + right * s
    t, b = placed["y"] + top * s, placed["y"] + bottom * s
    if t >= SAFE["top"] and b <= SAFE["bottom"] and l >= SAFE["left"] and r <= SAFE["right"]:
        return None
    return f"{placed['obj']} leaves the safe zone: x {l:.0f}..{r:.0f}, y {t:.0f}..{b:.0f}"


# ------------------------------------------------------------------ validation
def _int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate_storyboard(plan: object, words: list[dict], duration_s: float) -> list[str]:
    """Every problem of a model's plan; [] means it can be built. Never raises, whatever the model sent."""
    n = len(words)
    if not n:
        return ["the transcript has no words"]
    scenes = plan.get("scenes") if isinstance(plan, dict) else None
    if not isinstance(scenes, list) or not scenes or not all(isinstance(s, dict) for s in scenes):
        return ['the answer must be {"scenes": [ {...}, ... ]} with at least one scene']

    errors: list[str] = []
    ranges_ok = True
    expected = 0
    for k, s in enumerate(scenes):
        where = f"scene {k + 1}"
        a, b = s.get("start_word_idx"), s.get("end_word_idx")
        if not (_int(a) and _int(b)):
            errors.append(f"{where}: start_word_idx and end_word_idx must be integers")
            ranges_ok = False
            continue
        if not (0 <= a <= b < n):
            errors.append(f"{where}: words {a}..{b} are not inside 0..{n - 1} (start <= end)")
            ranges_ok = False
        elif a != expected:
            errors.append(f"{where}: must start at word {expected} (no gap, no overlap), starts at {a}")
            ranges_ok = False
        expected = b + 1 if _int(b) else expected
    if ranges_ok and expected != n:
        errors.append(f"the last scene must end at word {n - 1}, it ends at {expected - 1}")
        ranges_ok = False

    for k, s in enumerate(scenes):
        name = s.get("template")
        where = f"scene {k + 1} ({name})"
        if not isinstance(name, str) or name not in TEMPLATES:
            errors.append(f"{where}: unknown template; use one of {', '.join(TEMPLATES)}")
            continue
        meta = TEMPLATES[name]
        if k and scenes[k - 1].get("template") == name:
            errors.append(f"{where}: the same template twice in a row")
        if meta.get("lastOnly") and k != len(scenes) - 1:
            errors.append(f"{where}: only allowed as the last scene")
        objects = s.get("objects", {})
        if not isinstance(objects, dict) or not all(isinstance(v, str) for v in objects.values()):
            errors.append(f'{where}: "objects" must map a slot name to an object id')
        else:
            try:
                errors += [f"{where}: {u}" for u in map(unsafe, layout(name, objects)) if u]
            except ValueError as e:
                errors.append(f"{where}: {e}")
        if not ranges_ok:
            continue
        a, b = s["start_word_idx"], s["end_word_idx"]
        _, frames = scene_span(scenes, words, duration_s, k)
        lo, hi = meta["seconds"]
        if frames / FPS < lo or (frames / FPS > hi and not s.get("hold")):  # "hold" is set by segment(), not a model
            errors.append(f"{where}: words {a}..{b} last {frames / FPS:.2f} s, this template takes {lo}-{hi} s")
        inside = lambda i: _int(i) and a <= i <= b
        if not inside(s.get("action_word_idx")):
            errors.append(f"{where}: action_word_idx must be a word index inside {a}..{b}")
        keys = s.get("keyword_idx", [])
        if not isinstance(keys, list) or len(keys) > 3 or not all(inside(i) for i in keys):
            errors.append(f"{where}: keyword_idx must be at most 3 word indices inside {a}..{b}")
        items = s.get("item_word_idx")
        if items is not None and any("item" in r for r in meta["anchors"]):
            if not (isinstance(items, list) and len(items) == 5 and all(inside(i) for i in items)
                    and all(x < y for x, y in zip(items, items[1:]))):
                errors.append(f"{where}: item_word_idx must be 5 increasing word indices inside {a}..{b}")
    return errors


# ------------------------------------------------------------------ building (all timing is decided here)
def _item_parts(scene: dict, words: list[dict], first: int, frames: int) -> list[float]:
    items = scene.get("item_word_idx")
    if not items:  # five moments spread from the action word to the end of the scene
        a, b = scene["action_word_idx"], scene["end_word_idx"]
        items = [a + round(k * (b - a) / 4) for k in range(5)]
    lo, hi = ITEM_WINDOW
    parts = [min(hi, max(lo, (word_frame(words, i) - first) / frames)) for i in items]
    for k in range(1, 5):
        parts[k] = max(parts[k], parts[k - 1] + ITEM_GAP)
    for k in range(4, -1, -1):
        parts[k] = min(parts[k], hi - (4 - k) * ITEM_GAP)
    return parts


def anchor_frames(scene: dict, words: list[dict], first: int, frames: int) -> dict[str, int]:
    """Local frame of every moment of a scene: the action word, kept inside the window its template was drawn for,
    and fixed parts of the scene for the rest."""
    parts: dict[str, float] = {}
    items = None
    for rule in TEMPLATES[scene["template"]]["anchors"]:
        if "action" in rule:
            lo, hi = rule["action"]
            part = min(hi, max(lo, (word_frame(words, scene["action_word_idx"]) - first) / frames))
        elif "after" in rule:
            part = parts[rule["after"]] + rule["plus"]
        elif "item" in rule:
            items = items or _item_parts(scene, words, first, frames)
            part = items[rule["item"]]
        else:
            part = rule["at"]
        parts[rule["name"]] = part
    return {k: _round(v * frames) for k, v in parts.items()}


def build_storyboard(plan: dict, source: dict) -> dict:
    """The renderable storyboard.json of a validated plan; words come from the source, never from the model."""
    words, duration = source["words"], source_duration(source)
    errors = validate_storyboard(plan, words, duration)
    if errors:
        raise PlanError(errors)
    scenes = plan["scenes"]
    keys = {i for s in scenes for i in s.get("keyword_idx", [])}
    out = []
    for k, s in enumerate(scenes):
        first, frames = scene_span(scenes, words, duration, k)
        played = min(frames, _round(TEMPLATES[s["template"]]["seconds"][1] * FPS))  # a longer scene holds its end
        scene = {
            "template": s["template"],
            "start": 0 if k == 0 else {"word": s["start_word_idx"]},
            "anchors": {name: round((first + f) / FPS, 4)
                        for name, f in anchor_frames(s, words, first, played).items()},
        }
        if played < frames:
            scene["hold"] = True
        if s.get("objects"):
            scene["objects"] = dict(s["objects"])
        out.append(scene)
    return {
        "id": source.get("id", "storyboard"),
        "durationS": duration,
        "channel": source.get("channel", ""),
        "voice": source.get("voice", ""),
        "words": [{"text": w["text"], "startMs": w["startMs"], "endMs": w["endMs"], "highlight": i in keys}
                  for i, w in enumerate(words)],
        "scenes": out,
    }


def source_duration(source: dict) -> float:
    return source.get("durationS") or round(source["words"][-1]["endMs"] / 1000 + 0.4, 3)


# ------------------------------------------------------------------ scenes (cut by code, never by a model)
def _break_cost(words: list[dict], b: int) -> float:
    """How bad it is to change the scene after word b."""
    if b + 1 >= len(words) or words[b]["text"].rstrip("\"'»”)").endswith((".", "?", "!", "…", "؟")):
        return 0.0
    if words[b]["text"].endswith((",", ";", ":", "—")) or words[b + 1]["startMs"] - words[b]["endMs"] >= 350:
        return 1.0
    return 3.0


def _length_cost(seconds: float) -> float:
    over = max(0.0, seconds - LONG_SCENE_S)
    longest = max(t["seconds"][1] for t in TEMPLATES.values())
    return 0.4 * (seconds - GOOD_SCENE_S) ** 2 + 4 * over ** 2 + (30 if seconds > longest else 0)


def segment(words: list[dict], duration_s: float) -> list[tuple[int, int]]:
    """(first word, last word) of every scene: at least MIN_SCENE_S each, preferably about GOOD_SCENE_S long and
    ending with a sentence or a pause. A word or silence too long to split simply makes one longer scene."""
    n, total = len(words), total_frames(duration_s)
    start = [0] + [word_frame(words, i) for i in range(1, n)] + [total]
    best: list[tuple[float, int]] = [(0.0, -1)] + [(math.inf, -1)] * n  # best[e]: cost of words[:e], start of its last
    for e in range(1, n + 1):
        for a in range(e):
            seconds = (start[e] - start[a]) / FPS
            if seconds < MIN_SCENE_S:
                continue
            cost = best[a][0] + _length_cost(seconds) + _break_cost(words, e - 1)
            if cost < best[e][0]:
                best[e] = (cost, a)
    if best[n][1] < 0:
        return [(0, n - 1)]
    out, e = [], n
    while e:
        out.append((best[e][1], e - 1))
        e = best[e][1]
    return out[::-1]


def _on_topic(template: str, text: str) -> bool:
    """A themed template ("onlyForWords": word starts, "x$" = the whole word) needs its theme in the speech."""
    starts = TEMPLATES[template].get("onlyForWords")
    if not starts:
        return True
    said = re.findall(r"[a-z']+", re.sub("[ʻʼ‘’`]", "'", text.lower()))
    return any(w == s[:-1] if s.endswith("$") else w.startswith(s) for w in said for s in starts)


def allowed_templates(segments: list[tuple[int, int]], words: list[dict], duration_s: float) -> list[list[str]]:
    """Per scene the templates that fit its length; a scene longer than every template may use any and holds."""
    scenes = [{"start_word_idx": a} for a, _ in segments]
    longest = max(t["seconds"][1] for t in TEMPLATES.values())
    out = []
    for k in range(len(segments)):
        sec = scene_span(scenes, words, duration_s, k)[1] / FPS
        last = k == len(segments) - 1
        spoken = " ".join(w["text"] for w in words[segments[k][0]: segments[k][1] + 1])
        names = [n for n, t in TEMPLATES.items() if (last or not t.get("lastOnly")) and _on_topic(n, spoken)
                 and t["seconds"][0] <= sec and (sec <= t["seconds"][1] or sec > longest)]
        names = names or [min((n for n, t in TEMPLATES.items() if not t.get("lastOnly") and not t.get("onlyForWords")),
                              key=lambda n: TEMPLATES[n]["seconds"][0])]
        out.append(sorted(names, key=lambda n: not TEMPLATES[n].get("lastOnly")))  # a quiet ending first, if it fits
    return out


# ------------------------------------------------------------------ the model's choices
def _choices(answer: object) -> dict[int, dict]:
    scenes = answer.get("scenes") if isinstance(answer, dict) else None
    out: dict[int, dict] = {}
    for pos, s in enumerate(scenes if isinstance(scenes, list) else []):
        if isinstance(s, dict):
            out.setdefault(s["segment"] if _int(s.get("segment")) else pos, s)
    return out


def _objects_error(template: str, objects: object) -> str | None:
    if not isinstance(objects, dict) or not all(isinstance(v, str) for v in objects.values()):
        return '"objects" must map a slot name to an object id'
    try:
        return next((u for u in map(unsafe, layout(template, objects)) if u), None)
    except ValueError as e:
        return str(e)


def check_choices(answer: object, segments: list[tuple[int, int]], allowed: list[list[str]]) -> tuple[list[dict], list[str]]:
    """(clean choice per scene, problems). Whatever the model sent, every clean choice can be built: a wrong template
    becomes the first allowed one, wrong objects the template's defaults, wrong key words are dropped."""
    choices = _choices(answer)
    clean: list[dict] = []
    errors: list[str] = []
    for k, (a, b) in enumerate(segments):
        where, c = f"segment {k}", choices.get(k, {})
        previous = clean[-1]["template"] if clean else None
        following = choices.get(k + 1, {}).get("template")
        name, objects, keys = c.get("template"), c.get("objects") or {}, c.get("keyword_idx") or []
        if not isinstance(name, str) or name not in allowed[k] or name == previous:
            fallback = next((n for n in allowed[k] if n not in (previous, following)),
                            next((n for n in allowed[k] if n != previous), allowed[k][0]))
            why = "the same as the segment before" if name == previous else f"not in {', '.join(allowed[k])}"
            errors.append(f"{where}: template {str(name)[:40]!r} is {why}; used {fallback}")
            name, objects = fallback, {}
        elif problem := _objects_error(name, objects):
            errors.append(f"{where} ({name}): {problem[:120]}; used the default objects")
            objects = {}
        if not (isinstance(keys, list) and len(keys) <= 3 and all(_int(i) and a <= i <= b for i in keys)):
            errors.append(f"{where}: keyword_idx must be at most 3 word indices inside {a}..{b}; no key word used")
            keys = []
        clean.append({"template": name, "objects": objects, "keyword_idx": keys})
    return clean, errors


def _full_plan(clean: list[dict], segments: list[tuple[int, int]], words: list[dict], duration_s: float) -> dict:
    """The choices plus everything code decides: word ranges, the action word, the list words, holding."""
    scenes = []
    for c, (a, b) in zip(clean, segments, strict=True):
        scene = dict(c, start_word_idx=a, end_word_idx=b,
                     action_word_idx=c["keyword_idx"][0] if c["keyword_idx"] else (a + b) // 2)
        if any("item" in r for r in TEMPLATES[c["template"]]["anchors"]):
            listed = [i for i in range(a, b + 1) if words[i]["text"].endswith((",", ".", "?"))]
            scene["item_word_idx"] = listed[:5] if len(listed) >= 5 else None
            if len(listed) < 5:  # spread over the whole scene
                scene["action_word_idx"], scene["item_word_idx"] = a, None
        scenes.append(scene)
    for k, scene in enumerate(scenes):
        if scene_span(scenes, words, duration_s, k)[1] / FPS > TEMPLATES[scene["template"]]["seconds"][1]:
            scene["hold"] = True
    return {"scenes": scenes}


# ------------------------------------------------------------------ prompt and model
def prompt_for(source: dict) -> str:
    words, duration = source["words"], source_duration(source)
    segments = segment(words, duration)
    allowed = allowed_templates(segments, words, duration)
    templates = []
    for name, t in TEMPLATES.items():
        slots = "; ".join(f"{p['slot']} (default {p['default']}) <- {'|'.join(p['accept'])}"
                          for p in t["places"] if "slot" in p) or "no choices"
        templates.append(f"- {name}: {t['description']}. Meanings: {', '.join(t['tags'])}. Slots: {slots}")
    catalog = "\n".join(f"- {k}: {v['label']}" + (f" (meanings: {', '.join(v['tags'])})" if v.get("tags") else "")
                        for k, v in OBJECTS.items() if v["kind"] == "prop")
    parts = "\n".join(f"SEGMENT {k} | allowed templates: {', '.join(allowed[k])}\n  "
                      + " ".join(f"{i}:{words[i]['text']}" for i in range(a, b + 1))
                      for k, (a, b) in enumerate(segments))
    return f"""You are the storyboard director of a calm flat-vector Islamic reminder Reel (Uzbek speech).
The speech is already cut into {len(segments)} segments. For EVERY segment choose one visual metaphor from the library.

STRICT RULES
- Allah is never depicted in any way; no Prophets, angels, companions, people or faces. Only light and symbolic
  objects from the catalog.
- The speaker's words are never changed. You do not write any text.
- Exactly one entry per segment, in order. The template must be one of that segment's allowed templates.
- Never the same template in two neighbouring segments.
- Choose objects whose meaning fits what that segment says; fill every slot you can, and do not repeat an object
  in neighbouring segments. teapot, piala, cushion, ball and kite only when the speech really mentions such things.
- "weigh" and "pour" appear in a segment's list only when its words are about trade / measuring or hosting. Never
  force them: the universal templates (reveal-hide, pile-block, shelf-collect, part-reveal, calm-end) carry any theme.

TEMPLATES
{chr(10).join(templates)}

OBJECTS
{catalog}

Answer with JSON only:
{{"scenes": [{{"segment": 0, "template": "...", "objects": {{"slot": "object"}}, "keyword_idx": [3]}}]}}
- objects: only the slots you want to differ from the default; may be {{}}.
- keyword_idx: 0-2 word numbers of that segment to highlight in the captions.

SEGMENTS (word number:word)
{parts}
"""


def parse_answer(text: str) -> object:
    a, b = text.find("{"), text.rfind("}")
    return json.loads(text[a: b + 1] if a >= 0 else text)


def default_ask(prompt: str) -> str:
    """The pipeline's planner chain: Gemini key pool with model fallbacks, then Groq (needs the unlocked vault)."""
    import run

    return run._ask_planner(prompt)


def _warn(message: str) -> None:
    print(f"::warning::{message}", flush=True)


def plan_storyboard(source: dict, ask: Callable[[str], str] | None = None, log: Callable[[str], None] = print,
                    warn: Callable[[str], None] = _warn) -> dict:
    """Cut the scenes, ask for the choices, send wrong ones back once, replace what is still wrong, build."""
    ask = ask or default_ask
    words, duration = source["words"], source_duration(source)
    segments = segment(words, duration)
    allowed = allowed_templates(segments, words, duration)
    base = prompt = prompt_for(source)
    clean: list[dict] | None = None
    errors: list[str] = []
    for attempt in range(1 + REPAIRS):
        try:
            answer = ask(prompt)
        except Exception:  # noqa: BLE001 - without any first answer there is no plan to repair
            if clean is None:
                raise
            warn("storyboard: the repair call failed - keeping the first answer")
            break
        try:
            parsed = parse_answer(answer)
        except (json.JSONDecodeError, TypeError) as e:
            clean, errors = check_choices(None, segments, allowed)
            errors = [f"the answer is not valid JSON: {str(e)[:120]}", *errors]
        else:
            clean, errors = check_choices(parsed, segments, allowed)
        if not errors:
            break
        log(f"storyboard: attempt {attempt + 1} has {len(errors)} problems: {errors[0]}")
        prompt = (f"{base}\nYOUR PREVIOUS ANSWER:\n{str(answer)[:6000]}\n\nIT HAD THESE PROBLEMS:\n- "
                  + "\n- ".join(errors[:20]) + "\nReturn the whole corrected JSON.")
    for error in errors:
        warn(f"storyboard: replaced by code - {error}")
    log(f"storyboard: {len(segments)} scenes, {len(errors)} choices replaced by code")
    return build_storyboard(_full_plan(clean, segments, words, duration), source)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path, help="words.json (or an existing storyboard.json)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--answer", type=Path, help="use this model answer instead of calling a model")
    ap.add_argument("--print-prompt", action="store_true")
    args = ap.parse_args()
    source = json.loads(args.source.read_text())
    if args.print_prompt:
        print(prompt_for(source))
        return
    if not args.out:
        ap.error("--out is required")
    try:
        if args.answer:
            sb = plan_storyboard(source, ask=lambda prompt: args.answer.read_text())
        else:
            sb = plan_storyboard(source)
    except PlanError as e:
        raise SystemExit(str(e))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(sb, ensure_ascii=False, indent=1) + "\n")
    print(f"storyboard: {len(sb['scenes'])} scenes -> {args.out}: "
          + " ".join(s["template"] for s in sb["scenes"]))


if __name__ == "__main__":
    main()
