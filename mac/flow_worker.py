#!/usr/bin/env python3
"""Mac side of the reels <-> Google Flow bridge (uses ~/flow-image-factory, does not modify it).

Loop (kept alive by launchd, see mac/SETUP.md):
  * pull the `flow-jobs` branch of the reels repo; heartbeat every few minutes,
  * draw ONLY on the user's order (mac/GO.json – the "flow" input of the Reel workflow): every missing
    picture of every queued job, all Google accounts at the same time (one lane per account,
    factory.py run with that account only: Nano Banana Pro, 2K upscale),
  * copy each picture back as results/<job>/b0042.jpg (1080 px), push progress every 5 pictures,
  * clear the order when the queue is done or every account is out of quota, then idle again.
Only standard library + git + macOS `sips`.
"""
from __future__ import annotations  # `str | None` hints on macOS's stock Python 3.9

import json
import os
import shutil
import subprocess
import queue
import threading
import time
import urllib.parse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = os.environ.get("FLOW_REPO", "https://github.com/yil-2002/animation-video.git")
BASE = Path(os.environ.get("FLOW_WORKER_HOME", Path.home() / "siroat-flow"))
CLONE = BASE / "flow-jobs"
_HOME_FACTORY = Path.home() / "flow-image-factory"
_REPO_FACTORY = Path(__file__).resolve().parent / "flow-image-factory"
FACTORY = Path(os.environ.get("FACTORY_DIR") or (_HOME_FACTORY if _HOME_FACTORY.exists() else _REPO_FACTORY))
BRANCH = "flow-jobs"
POLL_S, BEAT_S = 60, 900
AGENT = Path(__file__).resolve().parent / "flow_agent.py"
AGENT_MODELS = ["pro", "2", "lite"]  # Nano Banana Pro first; when its quota is gone: Nano Banana 2, then 2 Lite
ENGINE = os.environ.get("FLOW_ENGINE", "agent")  # "agent" (Flow Agent first, factory for gaps) | "factory"
# hard limits: a hung Flow tab must not hold the order – the reel side then uses Kaggle/Cloudflare
AGENT_TIMEOUT = int(os.environ.get("FLOW_AGENT_TIMEOUT", 15 * 60))  # one reel on one account
PICTURE_TIMEOUT = int(os.environ.get("FLOW_PICTURE_TIMEOUT", 10 * 60))  # one factory picture
PUSH_TRIES = 5  # backoff 2, 4, 8, 16, 32 s; what still fails stays as local commits (the offline queue)
TG_ENV = BASE / "telegram.env"  # TELEGRAM_BOT_TOKEN=... / TELEGRAM_CHAT_ID=... (or the same env vars)
_alerted: dict[str, float] = {}
_push_fails = 0


def log(*a):
    print(time.strftime("%F %T"), *a, flush=True)


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=CLONE, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[-300:]}")
    return r.stdout


def ensure_clone():
    BASE.mkdir(parents=True, exist_ok=True)
    if (CLONE / ".git").exists():
        return
    r = subprocess.run(["git", "clone", "-q", "-b", BRANCH, REPO, str(CLONE)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("flow-jobs branch yo'q: GitHub'da 'prepare' ishini bir marta ishga tushiring.\n" + r.stderr)


TOKEN_NAMES = ("TELEGRAM_BOT_TOKEN", "TG_BOT_TOKEN", "TELEGRAM_TOKEN", "BOT_TOKEN", "TG_TOKEN")  # same as reel.yml
CHAT_NAMES = ("TELEGRAM_CHAT_ID", "TG_CHAT_ID", "CHAT_ID")
ENV_FILES = [Path(__file__).resolve().parent.parent / ".env", BASE / ".env", TG_ENV]


def _env_file(path: Path) -> dict:
    out = {}
    for ln in path.read_text().splitlines() if path.exists() else []:
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            out[k.strip().removeprefix("export ").strip()] = v.strip().strip('"').strip("'")
    return out


def _tg_creds() -> tuple[str, str]:
    """The project's existing bot settings: process env, then the repo/.env files (any of the names reel.yml uses)."""
    sources = [dict(os.environ)] + [_env_file(f) for f in ENV_FILES]
    pick = lambda names: next((src[n] for src in sources for n in names if src.get(n)), "")  # noqa: E731
    return pick(TOKEN_NAMES), pick(CHAT_NAMES)


def alert(key: str, text: str, every: float = 3600) -> None:
    """Log always; at most once per `every` s per kind of problem: straight to Telegram when the Mac has the
    bot token, otherwise via GitHub – the alert is committed to mac/alerts/ and the Reel workflow forwards it
    with the repo's TELEGRAM secrets (offline: it waits in the local commit queue like everything else)."""
    log("ALERT:", text)
    if time.time() - _alerted.get(key, 0) < every:
        return
    _alerted[key] = time.time()  # also on failure: offline, a 20 s timeout every loop would stall the worker
    tok, chat = _tg_creds()
    if tok and chat:
        try:
            data = urllib.parse.urlencode({"chat_id": chat, "text": f"Mac Flow worker: {text}"}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, timeout=20)
            return
        except Exception as e:  # noqa: BLE001
            log("telegram failed:", type(e).__name__)
    try:
        d = CLONE / "mac" / "alerts"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{time.strftime('%Y%m%d-%H%M%S')}-{key}.txt").write_text(f"{time.strftime('%F %T')} {text}\n")
    except OSError as e:
        log("alert file failed:", e)


def pull():
    # --autostash: a dirty tree never blocks the pull; -X theirs: on a clash our (the Mac's) commit wins –
    # the Mac is the only writer of results/ and mac/, so a stuck local commit can't block the queue forever
    if subprocess.run(["git", "pull", "-q", "--rebase", "--autostash", "-X", "theirs", "origin", BRANCH], cwd=CLONE,
                      capture_output=True).returncode:
        git("rebase", "--abort", check=False)  # never leave the clone stuck mid-rebase


def unpushed() -> int:
    r = subprocess.run(["git", "rev-list", "--count", f"origin/{BRANCH}..HEAD"], cwd=CLONE,
                       capture_output=True, text=True)
    return int(r.stdout.strip() or 0) if r.returncode == 0 else 1


def push(msg="mac update", tries=PUSH_TRIES) -> bool:
    """Commit locally first: local commits are the offline queue (no network = they wait and go with the
    next successful push). Then push with exponential backoff."""
    global _push_fails
    git("add", "-A")
    if git("status", "--porcelain"):
        git("commit", "-qm", msg)
    if not unpushed():
        return True
    delay = 2
    for k in range(tries):
        if subprocess.run(["git", "push", "-q", "origin", BRANCH], cwd=CLONE, capture_output=True).returncode == 0:
            if _push_fails:
                log(f"push ok again after {_push_fails} failed rounds")
            _push_fails = 0
            return True
        pull()
        if k < tries - 1:
            time.sleep(delay)
            delay = min(delay * 2, 60)
    _push_fails += 1
    log(f"push failed, {unpushed()} commits wait locally")
    if _push_fails >= 3:
        alert("push", f"GitHub'ga push {_push_fails} marta o'tmadi (tarmoq?). {unpushed()} commit lokal navbatda.")
    return False


def heartbeat(note=""):
    (CLONE / "mac").mkdir(exist_ok=True)
    (CLONE / "mac" / "heartbeat.json").write_text(json.dumps({"ts": time.time(), "note": note}))
    push("mac heartbeat")


def factory_cfg() -> dict:
    cfg = json.loads((FACTORY / "config.json").read_text())
    local = FACTORY / "config.local.json"
    if local.exists():
        cfg.update(json.loads(local.read_text()))
    return cfg


def lane_home(profile: str) -> Path:
    """Each Google account gets its own factory home (config with only that account + its own state.json),
    so several accounts can draw at the same time without touching the factory or each other's counters."""
    home = BASE / "lanes" / profile
    home.mkdir(parents=True, exist_ok=True)
    cfg = factory_cfg()
    acc = [a for a in cfg["accounts"] if a["profile"] == profile]
    cfg["accounts"] = acc
    (home / "config.json").write_text(json.dumps(cfg, indent=2))
    return home


AUTH_RETRY_S = 6 * 3600  # an account whose Google sign-in expired is skipped this long (re-login clears it at once)


def auth_dead_file(profile: str) -> Path:
    return BASE / "lanes" / profile / "auth_dead"


def mark_auth(profile: str, dead: bool, why: str = "") -> None:
    f = auth_dead_file(profile)
    if dead:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"{time.strftime('%F %T')} {why}\n")
        alert(f"auth-{profile}", f"{profile}: Google Flow sessiyasi eskirgan – shu akkaunt bilan qayta login qiling "
                                  f"(gflow). {AUTH_RETRY_S // 3600} soat davomida chetlab o'tiladi.", every=6 * 3600)
    elif f.exists():
        f.unlink()
        log(f"{profile}: sign-in works again")


def lane_usable(profile: str) -> bool:
    f = auth_dead_file(profile)
    if f.exists() and time.time() - f.stat().st_mtime < AUTH_RETRY_S:
        return False
    st = BASE / "lanes" / profile / "state.json"
    if not st.exists():
        return True
    s = json.loads(st.read_text())
    a = s.get("accounts", {}).get(profile, {})
    return not (s.get("date") == time.strftime("%Y-%m-%d") and a.get("exhausted"))


def draw_one(profile: str, prompt: str, work: Path) -> Path | None:
    """One picture on one account (factory with that account only). The file, or None."""
    home = lane_home(profile)
    work.mkdir(parents=True, exist_ok=True)
    pf = work / "prompt.txt"
    pf.write_text(prompt.replace("\n", " ").strip() + "\n")
    cfg = json.loads((home / "config.json").read_text())
    cfg["output_dir"] = str(work / "out")
    (home / "config.json").write_text(json.dumps(cfg, indent=2))
    env = dict(os.environ, FACTORY_HOME=str(home))
    try:
        subprocess.run(["python3", str(FACTORY / "factory.py"), "run", str(pf)], cwd=FACTORY, env=env,
                       capture_output=True, text=True, timeout=PICTURE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    hits = [h for h in sorted((work / "out").glob("0001_*.*")) if h.is_file()]
    return hits[0] if hits else None


def _gflow_python() -> str | None:
    """The interpreter of the gflow-cli tool (flow_agent.py imports gflow_cli)."""
    exe = shutil.which("gflow")
    if not exe:
        return None
    first = Path(exe).read_text(errors="ignore").splitlines()[0]
    return first[2:].strip() if first.startswith("#!") else None


def to_repo(src: Path, dest: Path, lock) -> bool:
    """1080 px wide JPEG copy into the queue clone, moved in whole (never a half file in a commit)."""
    tmp = src.parent / f"{src.stem}.repo.jpg"
    subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88", "--resampleWidth", "1080",
                    str(src), "--out", str(tmp)], capture_output=True)
    if not tmp.exists():
        return False
    with lock:
        shutil.move(str(tmp), str(dest))
    return True


def run_lanes(profiles: list[str], lane) -> None:
    threads = [threading.Thread(target=lane, args=(p,), daemon=True) for p in profiles]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def agent_stage(jobs: list[Path], profiles: list[str], lock) -> int:
    """Flow Agent (mac/flow_agent.py): a whole reel in a few chat messages (~1 min, many pictures at once).
    Every account takes a different reel, so several reels are drawn at the same time."""
    py = _gflow_python()
    if ENGINE != "agent" or not py or not AGENT.exists():
        return 0
    q: queue.Queue = queue.Queue()
    for j in jobs:
        q.put(j)
    made = [0]
    busy = [0]
    block = threading.Lock()

    def lane(prof: str):
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                with block:
                    if not busy[0]:
                        return
                time.sleep(3)  # another account may still hand a job back (expired sign-in): stay available
                continue
            with block:
                busy[0] += 1
            try:
                if not agent_job(prof, j):  # this account cannot sign in: give the job to another one
                    q.put(j)
                    return
            finally:
                with block:
                    busy[0] -= 1

    def agent_job(prof: str, j: Path) -> bool:
        """False = the account's sign-in expired (job untouched, hand it on)."""
        job = json.loads(j.read_text())
        jid, res = job["id"], CLONE / "results" / job["id"]
        res.mkdir(parents=True, exist_ok=True)
        left = [b for b in job["beats"] if not (res / f"b{int(b['i']):04d}.jpg").exists()]
        if not left:
            return True
        n = 0
        for model in AGENT_MODELS:
            left = [b for b in job["beats"] if not (res / f"b{int(b['i']):04d}.jpg").exists()]
            if not left:
                break
            out = BASE / "work" / jid / f"agent_{prof}_{model}"
            out.mkdir(parents=True, exist_ok=True)
            sub = out / "job.json"
            sub.write_text(json.dumps({"id": jid, "beats": left}))
            log(f"{jid}: agent on {prof} ({model}) for {len(left)} pictures")
            text = ""
            try:
                r = subprocess.run([py, str(AGENT), str(sub), str(out), prof], capture_output=True, text=True,
                                   timeout=AGENT_TIMEOUT, env=dict(os.environ, FLOW_AGENT_MODEL=model))
                text = r.stdout + r.stderr
                for line in text.splitlines():
                    if "[agent]" in line:
                        log(f"{prof}:", line.split("[agent]", 1)[1].strip())
            except subprocess.TimeoutExpired:
                alert(f"agent-{prof}", f"{jid}: Flow Agent ({prof}, {model}) {AGENT_TIMEOUT // 60} daqiqada javob "
                                       "bermadi -> keyingi model / factory / Kaggle")
            got = 0
            for b in left:
                hits = sorted(h for h in out.glob(f"b{int(b['i']):04d}.*") if ".repo." not in h.name)
                if hits and to_repo(hits[0], res / f"b{int(b['i']):04d}.jpg", lock):
                    got += 1
            n += got
            if got:
                mark_auth(prof, False)
            if not got and ("AuthExpired" in text or "accounts.google.com" in text):
                # a cheaper model will not fix a dead sign-in: stop the step-down, hand the job on
                mark_auth(prof, True, "AuthExpiredError")
                if n:
                    with lock:
                        made[0] += n
                        push(f"flow {jid}: +{n} (agent {prof})")
                return False
            if got < len(left):
                log(f"{jid}: {len(left) - got} pictures missing with {model} -> stepping down")
        with lock:
            made[0] += n
            push(f"flow {jid}: +{n} (agent {prof})")
        log(f"{jid}: agent +{n}")
        return True

    run_lanes(profiles, lane)
    return made[0]


def factory_stage(jobs: list[Path], profiles: list[str], lock) -> int:
    """Whatever the Agent left: one picture at a time per account (gflow is serial per account),
    all accounts at once."""
    tasks: queue.Queue = queue.Queue()
    for j in jobs:
        job = json.loads(j.read_text())
        res = CLONE / "results" / job["id"]
        res.mkdir(parents=True, exist_ok=True)
        for b in job["beats"]:
            if not (res / f"b{int(b['i']):04d}.jpg").exists():
                tasks.put((job["id"], b))
    total = tasks.qsize()
    if not total:
        return 0
    log(f"factory: {total} pictures on {len(profiles)} accounts in parallel: {', '.join(profiles)}")
    made = [0]

    def lane(profile: str):
        fails = 0
        while fails < 3:
            try:
                jid, b = tasks.get_nowait()
            except queue.Empty:
                return
            src = draw_one(profile, b["prompt"], BASE / "work" / jid / f"b{int(b['i']):04d}")
            if not src:
                tasks.put((jid, b))  # another account may manage it
                fails += 1
                if not lane_usable(profile):
                    log(f"{profile}: out of quota for today")
                    return
                continue
            fails = 0
            if not to_repo(src, CLONE / "results" / jid / f"b{int(b['i']):04d}.jpg", lock):
                continue
            with lock:
                made[0] += 1
                if made[0] % 5 == 0:  # publish progress every 5 pictures
                    push(f"flow: +{made[0]}/{total}")

    run_lanes(profiles, lane)
    return made[0]


def draw_all(jobs: list[Path]) -> int:
    """Every missing picture of every ordered job: Flow Agent first, the plain factory for the gaps.
    All Google accounts work at the same time. The Mac is kept awake only while this runs."""
    lock = threading.Lock()
    profiles = [a["profile"] for a in factory_cfg()["accounts"] if lane_usable(a["profile"])]
    awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())]) if shutil.which("caffeinate") else None
    try:
        made = agent_stage(jobs, profiles, lock)
        # accounts whose sign-in expired during the agent stage are left out of the slow factory too
        made += factory_stage(jobs, [p for p in profiles if lane_usable(p)], lock)
    finally:
        if awake:
            awake.terminate()
    total = 0
    for j in jobs:
        res = CLONE / "results" / j.stem
        n = len(json.loads(j.read_text())["beats"])
        have = n - missing(j)
        total += n
        (res / "done.json").write_text(json.dumps({"ok": have, "total": n, "ts": time.time()}))
        if have >= n:
            shutil.rmtree(BASE / "work" / j.stem, ignore_errors=True)
    with lock:
        push(f"flow: +{made}")
    log(f"done: +{made} pictures")
    return made


def missing(j: Path) -> int:
    """Pictures of the job that are not drawn yet, beat by beat: a results folder can hold more files than the
    job lists (a redraw order re-uses a clip whose old pictures are still there), so never compare counts."""
    res = CLONE / "results" / j.stem
    return sum(not (res / f"b{int(b['i']):04d}.jpg").exists() for b in json.loads(j.read_text())["beats"])


def pending_jobs() -> list[Path]:
    jobs = sorted((CLONE / "jobs").glob("*.json"), key=lambda p: json.loads(p.read_text()).get("created", 0)) \
        if (CLONE / "jobs").exists() else []
    return [j for j in jobs if missing(j)]


SELF = Path(__file__).resolve()


def self_update() -> None:
    """Pull the main clone this worker runs from; if the worker or the factory changed, exit –
    launchd (KeepAlive) starts the new version a few seconds later. Never while drawing."""
    repo = SELF.parent.parent
    if not (repo / ".git").exists():
        return
    before = subprocess.run(["git", "rev-parse", "HEAD:mac"], cwd=repo, capture_output=True, text=True).stdout
    subprocess.run(["git", "pull", "-q", "--ff-only"], cwd=repo, capture_output=True)
    after = subprocess.run(["git", "rev-parse", "HEAD:mac"], cwd=repo, capture_output=True, text=True).stdout
    if before and after and before != after:
        log("worker updated from GitHub – restarting")
        raise SystemExit(0)


def main():
    """Draws ONLY when the user orders it (mac/GO.json, written by the 'flow' GitHub run).
    No order = idle heartbeats only. When the ordered queue is finished (or every account is out of
    quota), the order is cleared and the Mac goes back to idle. No Claude involved – plain script."""
    ensure_clone()
    last_beat = 0.0
    while True:
        try:
            pull()
            if unpushed():
                push(tries=1)  # offline queue: flush as soon as GitHub is reachable again
            go = CLONE / "mac" / "GO.json"
            paused = (CLONE / "mac" / "PAUSE").exists()
            if time.time() - last_beat > BEAT_S:
                self_update()
                heartbeat("paused" if paused else "drawing" if go.exists() else "idle: waiting for an order")
                last_beat = time.time()
            # Veo clips ordered by a reel run (vjobs/): made at once, no GO order needed (each costs Flow credits,
            # so only a reel run that wants them writes such a job)
            if not paused:
                import veo_worker

                vj = veo_worker.pending(CLONE)
                if vj:
                    heartbeat("veo")
                    last_beat = time.time()
                    profiles = veo_worker.profiles()
                    with_lock = threading.Lock()

                    def vpush(msg: str) -> None:
                        with with_lock:
                            push(msg)
                    veo_worker.run_jobs(CLONE, profiles, vpush, log)
            if go.exists() and not paused:
                # a reel run waiting right now orders only its own clip ("only"): the backlog is not drawn
                only = set(json.loads(go.read_text() or "{}").get("only") or [])
                pick = (lambda js: [j for j in js if j.stem in only]) if only else (lambda js: js)
                jobs = pick(pending_jobs())
                if only:
                    log(f"urgent order from a reel run: {', '.join(sorted(only))}")
                if jobs:  # fresh heartbeat: a waiting reel run keeps trusting the Mac while it draws
                    heartbeat("drawing")
                    last_beat = time.time()
                made = draw_all(jobs) if jobs else 0
                left = pick(pending_jobs())
                if not left or made == 0:
                    go.unlink(missing_ok=True)
                    (CLONE / "mac" / "last_order.json").write_text(json.dumps(
                        {"ts": time.time(), "left_pictures": sum(missing(j) for j in left),
                         "note": "finished" if not left else "accounts out of quota – order again tomorrow"}))
                    push("flow order finished")
                    heartbeat("idle: order finished")
                    last_beat = time.time()
        except Exception as e:  # noqa: BLE001 - the worker must survive anything
            alert("error", f"xato: {str(e)[:300]}")
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()
