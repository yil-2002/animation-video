"""Picture buffer drawn on the user's Mac with Google Flow (flow-image-factory, Nano Banana Pro, 2K).

Branch `flow-jobs` is the queue between GitHub and the Mac:
  jobs/<clip_id>.json          – written here: the clip's plan + one prompt per beat
  results/<clip_id>/b0042.jpg  – written by the Mac worker (mac/flow_worker.py)
  results/<clip_id>/done.json  – Mac: how many pictures are finished
  mac/heartbeat.json           – Mac: "I'm awake" (every few minutes while it runs)
  used/<clip_id>               – here: the reel was published, the Mac may delete its copies

The daily reel never waits for the Mac: it takes whatever pictures are already there and Kaggle fills the rest.
"""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from style_dna import STYLE_V

BRANCH = "flow-jobs"
_DIR: Path | None = None


def _url() -> str | None:
    tok, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    return f"https://x-access-token:{tok}@github.com/{repo}.git" if tok and repo else None


def _git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=_DIR, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {args[0]}: {r.stderr.strip()[-300:]}")
    return r.stdout


def checkout() -> Path | None:
    """Clone (or create) the queue branch once per run. None when not on GitHub Actions."""
    global _DIR
    if _DIR:
        _git("pull", "-q", "--rebase", "origin", BRANCH, check=False)
        return _DIR
    url = _url()
    if not url:
        return None
    _DIR = Path(tempfile.mkdtemp(prefix="flow-jobs-"))
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", BRANCH, url, str(_DIR)], capture_output=True)
    if r.returncode:  # first use: create an empty orphan branch
        subprocess.run(["git", "init", "-q", "-b", BRANCH, str(_DIR)], check=True)
        _git("remote", "add", "origin", url)
        (_DIR / "README.md").write_text("Queue between the reels pipeline and the Mac Flow worker. See pipeline/flow_queue.py\n")
    _git("config", "user.name", "reel-bot")
    _git("config", "user.email", "reel-bot@users.noreply.github.com")
    return _DIR


def _push(msg: str) -> None:
    _git("add", "-A")
    if not _git("status", "--porcelain"):
        return
    _git("commit", "-qm", msg)
    for _ in range(5):
        if subprocess.run(["git", "push", "-q", "origin", BRANCH], cwd=_DIR).returncode == 0:
            return
        _git("pull", "-q", "--rebase", "origin", BRANCH, check=False)
        time.sleep(3)
    print("flow-queue: push failed", flush=True)


def _fresh(job: Path) -> bool:
    """Queued in the current look (STYLE_V): older jobs and their pictures are never used for a reel."""
    try:
        return json.loads(job.read_text()).get("style_v", 1) >= STYLE_V
    except (OSError, ValueError):
        return False


def purge_old_style() -> int:
    """Remove jobs (and their pictures) queued in an older look, so the Mac stops drawing them and no reel
    mixes them in. They stay in the branch history."""
    d = checkout()
    if not d or not (d / "jobs").exists():
        return 0
    old = [j for j in (d / "jobs").glob("*.json") if not j.stem.startswith("brand-") and not _fresh(j)]
    for j in old:
        for f in (d / "results" / j.stem).glob("*") if (d / "results" / j.stem).exists() else []:
            f.unlink()
        j.unlink()
    if old:
        _push(f"drop {len(old)} jobs of an older style (style_v < {STYLE_V})")
        print(f"flow: {len(old)} old-style jobs removed from the queue", flush=True)
    return len(old)


def queued_ids() -> set[str]:
    d = checkout()
    return {p.stem for p in (d / "jobs").glob("*.json")} if d and (d / "jobs").exists() else set()


def enqueue(clip_id: str, lecture_plan: dict, prompts: dict[int, str], hooks: dict[int, str] | None = None) -> None:
    """hooks: beat -> the contrasting style its prompt starts with (the opening hook frame); the Mac's
    Flow Agent sends that scene with its own style instead of the shared pale one."""
    d = checkout()
    if not d:
        return
    hooks = hooks or {}
    (d / "jobs").mkdir(exist_ok=True)
    (d / "jobs" / f"{clip_id}.json").write_text(json.dumps(
        {"id": clip_id, "created": time.time(), "style_v": STYLE_V, "plan": lecture_plan,
         "beats": [{"i": i, "prompt": p, **({"hook": True, "style": hooks[i]} if i in hooks else {})}
                   for i, p in sorted(prompts.items())]}, ensure_ascii=False, indent=1))
    _push(f"job {clip_id} ({len(prompts)} pictures)")


def plan_for(lecture_id: str) -> dict | None:
    """The plan that was used to queue a lecture – the reel must use the same one."""
    d = checkout()
    for p in sorted((d / "jobs").glob(f"{lecture_id}_*.json")) if d and (d / "jobs").exists() else []:
        if _fresh(p):
            return json.loads(p.read_text()).get("plan")
    return None


def _restore(clip_id: str) -> None:
    """A re-render of a published reel: its Flow pictures were removed from the branch tip, take them from history."""
    _git("fetch", "-q", "--unshallow", "origin", BRANCH, check=False)
    sha = _git("log", "--diff-filter=D", "--format=%H", "-1", "--", f"results/{clip_id}", check=False).strip()
    if sha:
        _git("checkout", f"{sha}^", "--", f"results/{clip_id}", check=False)
        print(f"flow: restored pictures of {clip_id} from history", flush=True)


def results(clip_id: str) -> dict[int, Path]:
    d = checkout()
    res = d / "results" / clip_id if d else None
    job = d / "jobs" / f"{clip_id}.json" if d else None
    if job and job.exists() and not _fresh(job):  # drawn in an older look
        return {}
    if res and not res.exists():
        _restore(clip_id)
    if not res or not res.exists():
        return {}
    return {int(p.stem[1:]): p for p in res.iterdir() if p.stem.startswith("b") and p.suffix in (".jpg", ".png")}


def ready_lectures(min_share: float = 0.6) -> list[str]:
    """Lecture ids whose first clip has at least min_share of its pictures drawn on the Mac."""
    d = checkout()
    out = []
    for job in sorted((d / "jobs").glob("*.json")) if d and (d / "jobs").exists() else []:
        if job.stem.startswith("brand-"):  # avatar / logo drafts, not a lecture
            continue
        if not _fresh(job):
            continue
        n = len(json.loads(job.read_text())["beats"])
        if n and len(results(job.stem)) >= min_share * n:
            out.append(job.stem.rsplit("_", 1)[0])
    return out


def mark_used(clip_id: str) -> None:
    d = checkout()
    if not d:
        return
    (d / "used").mkdir(exist_ok=True)
    (d / "used" / clip_id).write_text(str(time.time()))
    for p in [d / "jobs" / f"{clip_id}.json", *(d / "results" / clip_id).glob("*")]:
        p.unlink(missing_ok=True)
    _push(f"used {clip_id}")


def mac_age_min() -> float | None:
    d = checkout()
    hb = d / "mac" / "heartbeat.json" if d else None
    if not hb or not hb.exists():
        return None
    return (time.time() - json.loads(hb.read_text()).get("ts", 0)) / 60


def drawing(clip_id: str) -> bool:
    """The Mac is working on this clip right now: it is queued, ordered (GO) and the Mac is alive."""
    d = checkout()
    if not d or not (d / "jobs" / f"{clip_id}.json").exists() or not (d / "mac" / "GO.json").exists():
        return False
    age = mac_age_min()
    return age is not None and age < 30


def order_now(clip_id: str, prompts: dict[int, str], hooks: dict[int, str] | None = None,
              alive_min: float = 25) -> bool:
    """A reel run needs these pictures NOW: when the Mac is online (fresh heartbeat), queue the clip ahead of the
    backlog (created=0) and order only this clip (GO "only"). False = Mac offline -> Kaggle/Cloudflare at once."""
    d = checkout()
    if not d:
        return False
    age = mac_age_min()
    if age is None or age > alive_min:
        print(f"flow: Mac offline (heartbeat {'never' if age is None else f'{age:.0f} min ago'}) -> Kaggle/Cloudflare",
              flush=True)
        return False
    hooks = hooks or {}
    job = d / "jobs" / f"{clip_id}.json"
    old = json.loads(job.read_text()) if job.exists() and _fresh(job) else {}
    if job.exists() and not old:  # an older-style job: its pictures must be drawn again
        for f in (d / "results" / clip_id).glob("*") if (d / "results" / clip_id).exists() else []:
            f.unlink()
    beats = {int(b["i"]): b for b in old.get("beats", [])}
    for i, pr in prompts.items():
        beats.setdefault(i, {"i": i, "prompt": pr, **({"hook": True, "style": hooks[i]} if i in hooks else {})})
    (d / "jobs").mkdir(exist_ok=True)
    job.write_text(json.dumps({**old, "id": clip_id, "created": 0, "style_v": STYLE_V, "plan": old.get("plan", {}),
                               "beats": [beats[i] for i in sorted(beats)]}, ensure_ascii=False, indent=1))
    (d / "mac").mkdir(exist_ok=True)
    (d / "mac" / "PAUSE").unlink(missing_ok=True)
    g = d / "mac" / "GO.json"
    cur = json.loads(g.read_text()) if g.exists() else None
    if cur is None or cur.get("only"):  # a full user order already running covers this clip too (drawn first)
        only = sorted(set((cur or {}).get("only") or []) | {clip_id})
        g.write_text(json.dumps({"ts": time.time(), "reels": len(only), "only": only}))
    _push(f"urgent: {clip_id} ({len(prompts)} pictures) for a reel run")
    print(f"flow: Mac online (heartbeat {age:.0f} min ago) – {clip_id} ordered, {len(prompts)} pictures", flush=True)
    return True


def wait_for(clip_id: str, n: int, minutes: float) -> None:
    """Wait at most `minutes` for the Mac to finish this clip; afterwards the caller falls back to Kaggle/Cloudflare.
    The Mac pushes a reel's pictures when its Flow Agent finishes it, so the first ones may take a few minutes;
    once pictures arrive, 5 min without a new one means the rest is not coming."""
    end = time.time() + 60 * minutes
    seen, moved = -1, time.time()
    while minutes > 0 and drawing(clip_id) and (have := len(results(clip_id))) < n:
        if have != seen:
            seen, moved = have, time.time()
        if have and time.time() - moved > 300:  # no new picture for 5 min: the rest is not coming
            print(f"flow: Mac 5 min yangi rasm bermadi ({have}/{n}) -> Kaggle/Cloudflare", flush=True)
            return
        if time.time() >= end:
            print(f"flow: Mac {minutes:.0f} min ichida tugatmadi ({len(results(clip_id))}/{n}) -> "
                  "Kaggle/Cloudflare", flush=True)
            return
        time.sleep(60)


def go(reels: int) -> None:
    """The user's order: put paused jobs back in the queue, lift any pause and tell the Mac to draw now.
    The Mac removes mac/GO.json itself once every queued picture is drawn (it then idles again)."""
    d = checkout()
    if not d:
        return
    (d / "jobs").mkdir(exist_ok=True)
    for p in (d / "paused").glob("*.json") if (d / "paused").exists() else []:
        p.replace(d / "jobs" / p.name)
    (d / "mac").mkdir(exist_ok=True)
    (d / "mac" / "PAUSE").unlink(missing_ok=True)
    (d / "mac" / "GO.json").write_text(json.dumps({"ts": time.time(), "reels": reels}))
    _push(f"GO: draw {reels} reels now")


def pending_pictures() -> int:
    d = checkout()
    n = 0
    for job in (d / "jobs").glob("*.json") if d and (d / "jobs").exists() else []:
        n += max(0, len(json.loads(job.read_text())["beats"]) - len(results(job.stem)))
    return n


def forward_alerts() -> int:
    """mac/alerts/*.txt (written by the Mac worker when it has no bot token) -> Telegram, then removed."""
    d = checkout()
    files = sorted((d / "mac" / "alerts").glob("*.txt")) if d and (d / "mac" / "alerts").exists() else []
    if not files:
        return 0
    import sys

    sys.path.insert(0, str(Path(__file__).parent))
    from policy import notify

    text = "\n".join(f.read_text().strip() for f in files[-20:])
    notify(f"Mac Flow worker ({len(files)} ta ogohlantirish):\n{text}"[:3900])
    for f in files:
        f.unlink()
    _push(f"alerts forwarded ({len(files)})")
    return len(files)


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["alerts"]:
        print("mac alerts forwarded:", forward_alerts())


# ------------------------------------------------------------------ Veo clips (mac/veo_worker.py)
def order_video(clip_id: str, items: list[dict], model: str = "veo-lite", alive_min: float = 25) -> bool:
    """Ask the Mac for Veo clips: items = [{"i", "image": local start frame, "prompt", "tag"}]. The frames travel in
    the queue branch (vjobs/<clip_id>/). False = Mac offline (the reel keeps its still pictures)."""
    import shutil

    d = checkout()
    if not d:
        return False
    age = mac_age_min()
    if age is None or age > alive_min:
        print(f"veo: Mac offline (heartbeat {'never' if age is None else f'{age:.0f} min ago'}) – stills only", flush=True)
        return False
    folder = d / "vjobs" / clip_id
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for it in items:
        name = f"b{int(it['i']):04d}{Path(it['image']).suffix}"
        shutil.copy(it["image"], folder / name)
        rows.append({"i": int(it["i"]), "image": f"vjobs/{clip_id}/{name}", "prompt": it["prompt"],
                     "tag": it.get("tag", "")})
    (d / "vjobs" / f"{clip_id}.json").write_text(json.dumps(
        {"id": clip_id, "created": time.time(), "model": model, "items": rows}, ensure_ascii=False, indent=1))
    # a re-order of the same clip: the old report would make the Mac skip it
    for f in (d / "vresults" / clip_id).glob("report.json") if (d / "vresults" / clip_id).exists() else []:
        f.unlink()
    _push(f"veo: {clip_id} ({len(rows)} clips) for a reel run")
    print(f"veo: Mac online (heartbeat {age:.0f} min ago) – {clip_id} ordered, {len(rows)} clips", flush=True)
    return True


def video_report(clip_id: str) -> dict | None:
    d = checkout()
    rep = d / "vresults" / clip_id / "report.json" if d else None
    return json.loads(rep.read_text()) if rep and rep.exists() else None


def video_results(clip_id: str) -> dict[int, Path]:
    d = checkout()
    res = d / "vresults" / clip_id if d else None
    if not res or not res.exists():
        return {}
    return {int(p.stem[1:]): p for p in res.glob("v*.mp4")}


def wait_video(clip_id: str, minutes: float) -> dict | None:
    """Wait until the Mac wrote the job's report (every item done or failed), at most `minutes`."""
    end = time.time() + 60 * minutes
    while time.time() < end:
        if (rep := video_report(clip_id)) is not None:
            return rep
        time.sleep(30)
    print(f"veo: Mac {minutes:.0f} min ichida klip bermadi – stills", flush=True)
    return None
