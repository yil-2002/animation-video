"""Mac side of the Veo clips: Google Flow image-to-video (Frames to Video) with gflow-cli, Veo 3.1 Lite by default.

Queue on the `flow-jobs` branch (written by pipeline/flow_queue.py on GitHub Actions):
  vjobs/<clip_id>.json             {"id", "created", "model": "veo-lite", "items": [{"i", "image", "prompt", "tag"}]}
  vjobs/<clip_id>/b0042.jpg        the start frame (a ready 9:16 Nano Banana Pro picture of the reel)
  vresults/<clip_id>/v0042.mp4     written here: the clip, 9:16, audio stripped (ffmpeg -an)
  vresults/<clip_id>/report.json   written here: per item profile, seconds, credits before/after, error

Accounts rotate (acc1 -> acc2 -> acc3 ... from the factory config): out of credits (exit 37), rate limit (4), no
Flow access (39), signed out (3 / 8), Flow app error (31) or a selector / model-picker change -> the next account
at once. A prompt Flow refuses (content policy, 5) is not retried. Nothing here ever stops the reel: an item that
fails on every account is reported and the reel uses its still picture (Nano Banana Pro + Remotion 2.5D).
Only standard library + gflow + ffmpeg.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

VIDEO_MODEL = os.environ.get("VEO_MODEL", "veo-lite")  # gflow alias of Veo 3.1 Lite (the cheapest Veo)
VIDEO_TIMEOUT = int(os.environ.get("VEO_TIMEOUT", 12 * 60))
NEXT_ACCOUNT = {37: "no credits", 4: "rate limit", 39: "no Flow access", 3: "signed out", 8: "signed out",
                31: "Flow app error", 23: "UI changed", 18: "model picker", 11: "profile busy / config", 9: "timeout",
                7: "wire format", 6: "network", 1: "error"}
STOP = {5: "content policy"}


GFLOW_HOME = Path(os.environ.get("GFLOW_CLI_HOME", Path.home() / "Library/Application Support/gflow-cli"))


def profiles() -> list[str]:
    """The Pro accounts to rotate: VEO_PROFILES (comma list) or every gflow profile on this Mac (acc1, acc2, acc3)."""
    env = [p.strip() for p in os.environ.get("VEO_PROFILES", "").split(",") if p.strip()]
    found = sorted(d.name.removeprefix("profile_") for d in GFLOW_HOME.glob("profile_*") if d.is_dir())
    return env or found


def _gflow() -> str | None:
    return shutil.which("gflow") or (str(Path.home() / ".local/bin/gflow")
                                     if (Path.home() / ".local/bin/gflow").exists() else None)


def credits(profile: str) -> int | None:
    """The account's Flow credit balance (gflow reads it without spending anything)."""
    exe = _gflow()
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "credits", "user", "--profile", profile, "--json"], capture_output=True, text=True,
                           timeout=180, env={**os.environ, "GFLOW_CLI_UPDATE_CHECK": "0"})
        return int(json.loads(r.stdout).get("credits"))
    except Exception:  # noqa: BLE001 - unknown balance never blocks a clip
        return None


def strip_audio(src: Path, dest: Path) -> None:
    """The reel carries only the lecturer's voice: the clip's own sound is removed (video stream copied)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an", "-c:v", "copy", str(dest)],
                   check=True)


def make_clip(image: Path, prompt: str, dest: Path, profiles: list[str], log=print) -> dict:
    """One Veo clip from a start frame, rotating accounts; returns the report row (ok / profile / credits ...)."""
    exe = _gflow()
    rep: dict = {"ok": False, "model": VIDEO_MODEL, "tries": []}
    if not exe:
        rep["error"] = "gflow not installed"
        return rep
    for prof in profiles:
        t0 = time.time()
        before = credits(prof)
        raw = dest.with_suffix(".raw.mp4")
        cmd = [exe, "video", "i2v", "--initial-frame", str(image), "--model", VIDEO_MODEL, "--aspect", "9:16",
               "--profile", prof, "--out-file", str(raw), "--json", prompt]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=VIDEO_TIMEOUT,
                               env={**os.environ, "GFLOW_CLI_UPDATE_CHECK": "0"})
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = 9
        took = round(time.time() - t0)
        if code == 0 and raw.exists() and raw.stat().st_size > 10_000:
            strip_audio(raw, dest)
            raw.unlink(missing_ok=True)
            after = credits(prof)
            rep.update(ok=True, profile=prof, seconds=took, credits_before=before, credits_after=after,
                       credits_used=(before - after) if before is not None and after is not None else None)
            rep["tries"].append({"profile": prof, "exit": 0, "seconds": took})
            log(f"veo: {dest.name} on {prof} in {took}s, credits {before} -> {after}")
            return rep
        why = STOP.get(code) or NEXT_ACCOUNT.get(code, f"exit {code}")
        rep["tries"].append({"profile": prof, "exit": code, "seconds": took, "why": why})
        log(f"veo: {dest.name} on {prof} failed: exit {code} ({why})")
        raw.unlink(missing_ok=True)
        if code in STOP:
            break
    rep["error"] = "; ".join(f"{t['profile']}: {t.get('why', t['exit'])}" for t in rep["tries"]) or "no account"
    return rep


def pending(clone: Path) -> list[Path]:
    jobs = sorted((clone / "vjobs").glob("*.json"), key=lambda p: json.loads(p.read_text()).get("created", 0)) \
        if (clone / "vjobs").exists() else []
    return [j for j in jobs if not (clone / "vresults" / j.stem / "report.json").exists()]


def run_jobs(clone: Path, profiles: list[str], push, log=print) -> int:
    """Every pending video job, item by item; results + report pushed after each job."""
    made = 0
    for j in pending(clone):
        job = json.loads(j.read_text())
        out = clone / "vresults" / j.stem
        out.mkdir(parents=True, exist_ok=True)
        report = {"id": job["id"], "model": VIDEO_MODEL, "items": {}, "started": time.time()}
        for it in job.get("items", []):
            i = int(it["i"])
            dest = out / f"v{i:04d}.mp4"
            if dest.exists():
                continue
            img = clone / it["image"]
            if not img.exists():
                report["items"][str(i)] = {"ok": False, "error": "start frame missing"}
                continue
            rep = make_clip(img, it["prompt"], dest, profiles, log)
            report["items"][str(i)] = rep
            made += rep["ok"]
            # order: the most recently successful account first next time (it still has credits)
            if rep.get("profile") in profiles:
                profiles.remove(rep["profile"])
                profiles.insert(0, rep["profile"])
        report["finished"] = time.time()
        (out / "report.json").write_text(json.dumps(report, indent=1))
        push(f"veo: {j.stem} ({sum(1 for r in report['items'].values() if r.get('ok'))} clips)")
    return made
