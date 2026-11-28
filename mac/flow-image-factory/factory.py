#!/usr/bin/env python3
"""flow-image-factory: gflow-cli ustida ko'p akkauntli rasm generatsiya navbati.

Faqat standart kutubxona. Buyruqlar: run, status, calibrate, reset.
"""
import argparse, datetime as dt, json, os, pathlib, re, subprocess, sys, time

ROOT = pathlib.Path(os.environ.get("FACTORY_HOME", pathlib.Path(__file__).parent))
CFG_PATH = ROOT / "config.json"
STATE_PATH = ROOT / "state.json"
LOG_PATH = ROOT / "results.jsonl"

LOGIN_RE = re.compile(r"no session for profile|run gflow auth login|session (expired|is dead)", re.I)
# narrow on purpose: a bare "limit"/"credits" in a normal message used to mark a healthy account as exhausted
QUOTA_RE = re.compile(r"quota (reached|exceeded)|daily .{0,30}quota|resource.?exhausted|rate.?limit|\b429\b|"
                      r"too many requests|insufficient credits", re.I)
QUOTA_RC = {21, 37, 40}  # gflow (GFLOW_CLI_EXIT_CODES=2): daily quota, insufficient credits, rate limit


def load_cfg():
    """config.json (in git) + optional config.local.json (this Mac only, not in git) on top of it."""
    cfg = json.loads(CFG_PATH.read_text())
    local = ROOT / "config.local.json"
    if local.exists():
        cfg.update(json.loads(local.read_text()))
    return cfg


def today():
    return dt.date.today().isoformat()


def load_state(cfg):
    st = json.loads(STATE_PATH.read_text()) if STATE_PATH.exists() else {}
    if st.get("date") != today():  # yangi kun: sanagichlar nolga
        old = st.get("accounts", {})
        st = {"date": today(), "accounts": {}, "observed": st.get("observed", {})}
        for p, a in old.items():  # login holati saqlanadi
            st["accounts"][p] = {"used": 0, "exhausted": False, "needs_login": a.get("needs_login", False)}
    for acc in cfg["accounts"]:
        st["accounts"].setdefault(acc["profile"], {"used": 0, "exhausted": False, "needs_login": False})
    return st


def save_state(st):
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2))
    tmp.replace(STATE_PATH)


def limit_of(cfg, acc):
    return acc.get("daily_limit", cfg["default_daily_limit"])


def available(cfg, st, skip=()):
    """Eng kam ishlatilgan, imkoniyati bor akkaunt."""
    best = None
    for acc in cfg["accounts"]:
        s = st["accounts"][acc["profile"]]
        if acc["profile"] in skip or s["exhausted"] or s["needs_login"]:
            continue
        if s["used"] >= limit_of(cfg, acc):
            continue
        if best is None or s["used"] < st["accounts"][best["profile"]]["used"]:
            best = acc
    return best


def run_cmd(cfg, acc, cmd):
    env = dict(os.environ, GFLOW_CLI_PROFILE=acc["profile"], GFLOW_CLI_EXIT_CODES="2")
    if cfg.get("gflow_home"):
        env["GFLOW_CLI_HOME"] = cfg["gflow_home"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=cfg.get("timeout_sec", 300))
        return p.returncode, p.stdout, (p.stdout + p.stderr)[-2000:]
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def models_of(cfg):
    """Quality order: the main model, then the fallbacks (Nano Banana Pro -> Nano Banana 2 -> 2 Lite)."""
    return [cfg["model"], *cfg.get("fallback_models", [])]


def model_for(cfg, st, prof):
    """First model whose quota is not used up on this account today (None when all are)."""
    gone = st["accounts"][prof].get("models_gone", [])
    return next((m for m in models_of(cfg) if m not in gone), None)


def run_gflow(cfg, acc, prompt, out_file, model=None):
    """t2i: (rc, parsed_json_or_None, tail_text)."""
    cmd = [cfg["gflow_bin"], "image", "t2i", prompt,
           "--aspect", cfg["aspect"], "--model", model or cfg["model"],
           "--count", "1", "--out-file", str(out_file), "-o", "json"]
    if acc.get("project"):  # ixtiyoriy: bo'lmasa gflow har safar vaqtinchalik loyiha ochadi
        cmd += ["--project", acc["project"]]
    rc, stdout, tail = run_cmd(cfg, acc, cmd)
    return rc, parse_json(stdout), tail


def parse_json(text):
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < a:
        return None
    try:
        return json.loads(text[a:b + 1])
    except ValueError:
        return None


def upscale(cfg, acc, media, project):
    """gflow image upscale; vaqtinchalik UI xatosida (exit 23) qayta uriniladi. Fayl yoki None."""
    tmp = ROOT / "_upscale_tmp"; tmp.mkdir(exist_ok=True)
    for _ in range(cfg.get("upscale_retries", 3)):
        cmd = [cfg["gflow_bin"], "image", "upscale", media, "--scale", cfg["upscale"],
               "--project", project, "--out", str(tmp)]
        rc, _o, tail = run_cmd(cfg, acc, cmd)
        hits = sorted(tmp.rglob(media + "*"))
        if rc == 0 and hits:
            return hits[0]
        log({"status": "upscale_retry", "profile": acc["profile"], "rc": rc, "msg": tail[-200:]})
        time.sleep(cfg.get("retry_sleep_sec", 5))
    return None


def finish_image(cfg, acc, info, out_file):
    """t2i natijasini (kerak bo'lsa 2K qilib) out_file nomi ostiga joylaydi. Yakuniy fayl yo'li."""
    img = (info or {}).get("images", [{}])[0]
    src = pathlib.Path(img.get("local_path", "")) if img.get("local_path") else find_output(out_file)
    if not src or not src.exists():
        return None, "no_file"
    if cfg.get("upscale") and img.get("media_name"):
        big = upscale(cfg, acc, img["media_name"], info.get("project_id") or acc.get("project", ""))
        if big:
            keep = out_file.parent / "_1k"; keep.mkdir(exist_ok=True)
            src.replace(keep / src.name)  # asl 1K nusxa saqlanadi, o'chirilmaydi
            final = out_file.with_suffix(big.suffix)
            big.replace(final)
            return final, "2k"
        log({"status": "upscale_failed", "profile": acc["profile"], "media": img["media_name"]})
        final = out_file.with_suffix(src.suffix)
        if src != final: src.replace(final)
        return final, "1k_upscale_failed"
    final = out_file.with_suffix(src.suffix)
    if src != final: src.replace(final)
    return final, "1k"


def find_output(out_file):
    """gflow kengaytmani o'zi tanlashi mumkin (.jpg); shu nomli faylni topamiz."""
    hits = sorted(out_file.parent.glob(out_file.stem + ".*"))
    return hits[0] if hits else None


def log(entry):
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(dict(entry, ts=dt.datetime.now().isoformat(timespec="seconds")), ensure_ascii=False) + "\n")


def generate_one(cfg, st, prompt, out_file):
    """True/False. Akkauntlar orasida o'zi almashadi; holatni yangilaydi."""
    skip = set()
    errors = 0
    while True:
        acc = available(cfg, st, skip)
        if acc is None:
            return False, "no_account_available"
        prof = acc["profile"]
        s = st["accounts"][prof]
        model = model_for(cfg, st, prof)
        if model is None:
            s["exhausted"] = True; skip.add(prof); save_state(st); continue
        rc, info, out = run_gflow(cfg, acc, prompt, out_file, model)
        got, quality = finish_image(cfg, acc, info, out_file) if rc == 0 else (None, "")
        if got:
            s["used"] += 1
            save_state(st)
            log({"status": "ok", "quality": quality, "profile": prof, "model": model, "file": str(got), "prompt": prompt})
            return True, f"{prof} {model} {quality}"
        if rc == 3 or LOGIN_RE.search(out):  # v0.101.0: sessiya yo'q -> rc=2 + "No session ... auth login"
            s["needs_login"] = True
            skip.add(prof); log({"status": "needs_login", "profile": prof})
        elif rc == 11:  # profil band, boshqasini sinaymiz
            skip.add(prof)
        elif rc in QUOTA_RC or QUOTA_RE.search(out):
            s.setdefault("models_gone", []).append(model)  # this model is out: the next one is tried at once
            st["observed"].setdefault(prof, []).append({"date": today(), "model": model, "reached_after": s["used"]})
            log({"status": "quota", "profile": prof, "model": model, "used": s["used"], "msg": out[-300:]})
            if model_for(cfg, st, prof) is None:
                s["exhausted"] = True
                skip.add(prof)
        else:
            errors += 1
            log({"status": "error", "profile": prof, "rc": rc, "msg": out[-300:]})
            if errors > cfg.get("retries", 2):
                return False, f"error rc={rc}"
            time.sleep(cfg.get("retry_sleep_sec", 5))
        save_state(st)


def slug(i, prompt):
    return f"{i:04d}_" + re.sub(r"[^a-z0-9]+", "-", prompt.lower())[:40].strip("-")


def cmd_run(args):
    cfg = load_cfg(); st = load_state(cfg)
    for s in st["accounts"].values():  # login keyin qilingan bo'lishi mumkin: qayta sinaymiz (observed tegilmaydi)
        s["needs_login"] = False
    save_state(st)
    outdir = ROOT / cfg["output_dir"]; outdir.mkdir(exist_ok=True)
    prompts = [l.strip() for l in pathlib.Path(args.prompts).read_text().splitlines() if l.strip() and not l.startswith("#")]
    done = failed = skipped = 0
    for i, pr in enumerate(prompts, 1):
        out_file = outdir / (slug(i, pr) + ".png")
        if find_output(out_file):
            skipped += 1; continue
        ok, info = generate_one(cfg, st, pr, out_file)
        if ok:
            done += 1; print(f"[{i}/{len(prompts)}] ok  {info}  {out_file.name}")
        else:
            print(f"[{i}/{len(prompts)}] STOP {info}")
            if info == "no_account_available":
                break  # xato emas: faqat imkoniyat tugadi
            failed += 1
        time.sleep(cfg.get("delay_sec", 2))
    print(f"\nTayyor: {done}  o'tkazib yuborildi: {skipped}  xato: {failed}  qolgan: {len(prompts) - done - skipped - failed}")
    print("Yangi kunda yoki akkauntlar tiklangach shu buyruqni qayta ishga tushiring: davom etadi.")


def cmd_status(_):
    cfg = load_cfg(); st = load_state(cfg); save_state(st)
    print(f"Sana: {st['date']}")
    for acc in cfg["accounts"]:
        s = st["accounts"][acc["profile"]]
        flag = "LOGIN KERAK" if s["needs_login"] else ("LIMIT" if s["exhausted"] else "faol")
        print(f"  {acc['profile']:10} {s['used']:3}/{limit_of(cfg, acc):<3} {flag}")
    for p, obs in st.get("observed", {}).items():
        print(f"  kuzatilgan limit {p}: {[o['reached_after'] for o in obs]}")


def cmd_calibrate(args):
    """Bitta akkauntda limitga yetguncha rasm chiqaradi va haqiqiy kunlik limitni yozadi."""
    cfg = load_cfg(); st = load_state(cfg)
    acc = next(a for a in cfg["accounts"] if a["profile"] == args.profile)
    outdir = ROOT / "out" / "_calibrate"; outdir.mkdir(parents=True, exist_ok=True)
    n = 0
    while n < args.max:
        n += 1
        rc, _i, out = run_gflow(cfg, acc, f"calibration test image {n}, simple red circle", outdir / f"{n:03d}.png")
        if rc != 0:
            print(f"To'xtadi: {n-1} ta muvaffaqiyatli, rc={rc}\n{out[-300:]}")
            st["observed"].setdefault(args.profile, []).append({"date": today(), "reached_after": n - 1, "calibrated": True})
            save_state(st); return
        print(f"  {n} ok")
        time.sleep(cfg.get("delay_sec", 2))
    print(f"{args.max} tagacha limit topilmadi.")


def cmd_reset(_):
    STATE_PATH.unlink(missing_ok=True); print("holat tozalandi")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    r = sub.add_parser("run"); r.add_argument("prompts"); r.set_defaults(f=cmd_run)
    sub.add_parser("status").set_defaults(f=cmd_status)
    c = sub.add_parser("calibrate"); c.add_argument("profile"); c.add_argument("--max", type=int, default=60); c.set_defaults(f=cmd_calibrate)
    sub.add_parser("reset").set_defaults(f=cmd_reset)
    a = ap.parse_args(); a.f(a)
