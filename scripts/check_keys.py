#!/usr/bin/env python3
"""Fast key diagnostics (workflow smoke=keys): one light request per key / token, all in parallel (~10 s).

    python scripts/check_keys.py [--telegram]

Status per key: OK (model) | OK (2.5-flash; 3.5-flash BUSY) | QUOTA 429 | TIMEOUT | DEAD 400/401/403 | BUSY 5xx | MODEL 404 | ERR <reason> | MISSING | SET (present,
not verifiable cheaply) | OPTIONAL (not set) for keys the pipeline can live without (Anthropic, fal.ai). Every Gemini key (GEMINI_API_KEYS + GEMINI_API_KEY + GEMINI_API_KEY_1..4) is checked on
its own with a 1-token generateContent on the text model. Output: a table on stdout, the GitHub step summary and
(--telegram) a short report to the bot. A key or token value is NEVER printed: only its name and ****last4;
response bodies are only searched for a reason word, never shown.
"""
from __future__ import annotations

import base64
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from keypool import MODEL_FALLBACKS, collect_keys, mask  # noqa: E402

TIMEOUT = 8
KEY_TIMEOUT = 10  # step 1: is the key alive
GEN_TIMEOUT = 20  # step 2: quota probe (a busy model can take a while)
GEMINI_WORKERS = 5


def _cfg(key: str, default: str) -> str:
    try:
        return json.loads((ROOT / "pipeline" / "config.json").read_text()).get(key) or default
    except Exception:  # noqa: BLE001 - vault locked: defaults
        return default


def http(url: str, headers: dict | None = None, body: dict | None = None, timeout: float = TIMEOUT,
         limit: int = 4000) -> tuple[int, str]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "siroat-keycheck/1.0", **(headers or {}),
                                                          **({"Content-Type": "application/json"} if data else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(limit).decode(errors="ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read(4000).decode(errors="ignore")
    except Exception as e:  # noqa: BLE001 - network / timeout
        return 0, type(e).__name__


def verdict(code: int, body: str, dead_words: str = "API_KEY_INVALID|API key not valid|expired|leaked|invalid") -> str:
    if code == 200:
        return "OK"
    if code == 429:
        return "QUOTA 429"
    if code in (401, 403):
        return f"DEAD {code}"
    if code == 400 and re.search(dead_words, body, re.I):
        return "DEAD 400"
    if code == 404:
        return "MODEL 404"
    if code >= 500:
        return f"BUSY {code}"
    if code == 0:
        return f"ERR {body[:24]}"
    return f"ERR {code}"


def _probe(key: str, model: str) -> tuple[int, str]:
    """1-token generateContent without thinking (a model that cannot switch thinking off: retried without it)."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = {"contents": [{"parts": [{"text": "OK"}]}],
           "generationConfig": {"maxOutputTokens": 1, "thinkingConfig": {"thinkingBudget": 0}}}
    code, body = http(url, {"x-goog-api-key": key}, req, timeout=GEN_TIMEOUT)
    if code == 400:  # a model that cannot switch thinking off / wants more output tokens: a plain request
        req["generationConfig"] = {"maxOutputTokens": 16}
        code, body = http(url, {"x-goog-api-key": key}, req, timeout=GEN_TIMEOUT)
    return code, body


def _short(model: str) -> str:
    return model.replace("gemini-", "")


def gemini(key: str, model: str, fallbacks: tuple[str, ...] = tuple(MODEL_FALLBACKS)) -> str:
    """Step 1 - is the KEY alive: GET /v1beta/models?pageSize=1 (10 s, no quota). 400/401/403 -> DEAD.
    Step 2 - its QUOTA: a 1-token generateContent (20 s) on the main model; when that model is busy (503 /
    timeout) the pipeline's fallback models are probed in order and the answer says which one worked,
    e.g. "OK (3.5-flash-lite; 3.5-flash TIMEOUT)"."""
    code, body = http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                      {"x-goog-api-key": key}, timeout=KEY_TIMEOUT)
    if code != 200:
        return "DEAD 400" if code == 400 else verdict(code, body)
    code, body = _probe(key, model)
    if code == 200:
        return f"OK ({_short(model)})"
    if code == 429:
        main = "QUOTA 429"
    elif code in (0, 500, 502, 503, 504):
        main = "BUSY" if code else "TIMEOUT"
    else:
        return verdict(code, body)
    tried = []
    for fb in fallbacks:
        code2, _ = _probe(key, fb)
        if code2 == 200:
            return f"OK ({_short(fb)}; {_short(model)} {main})"
        tried.append(f"{_short(fb)} {code2 or 'TIMEOUT'}")
    return f"{main} ({_short(model)}; " + ", ".join(tried) + ")"


def bearer(url: str, token: str, extra: dict | None = None) -> str:
    code, body = http(url, {"Authorization": f"Bearer {token}", **(extra or {})})
    return verdict(code, body)


OPTIONAL = "OPTIONAL (not set)"


def checks() -> list[tuple[str, str, object]]:
    """(name, shown tail, callable or a fixed status)"""
    env = os.environ
    model = _cfg("gemini_text_model", "gemini-3.5-flash")
    out: list[tuple[str, str, object]] = []
    keys = collect_keys()
    if not keys:
        out.append(("GEMINI (all secrets)", "-", "MISSING"))
    for i, k in enumerate(keys):
        out.append((f"gemini[{i + 1}] {model}", mask(k), lambda k=k: gemini(k, model)))
    g = env.get("GROQ_API_KEY")
    out.append(("GROQ_API_KEY", mask(g) if g else "-",
                (lambda: bearer("https://api.groq.com/openai/v1/models", g)) if g else "MISSING"))
    tg = env.get("TELEGRAM_BOT_TOKEN")
    if tg:
        def tg_check() -> str:
            code, body = http(f"https://api.telegram.org/bot{tg}/getMe")
            return "OK" if code == 200 and '"ok":true' in body.replace(" ", "") else verdict(code, body)
        out.append(("TELEGRAM_BOT_TOKEN getMe", mask(tg), tg_check))
    else:
        out.append(("TELEGRAM_BOT_TOKEN getMe", "-", "MISSING"))
    out.append(("TELEGRAM_CHAT_ID", "set" if env.get("TELEGRAM_CHAT_ID") else "-",
                "SET" if env.get("TELEGRAM_CHAT_ID") else "MISSING"))
    cf_tok = env.get("CF_API_TOKEN")
    out.append(("CF_API_TOKEN (Cloudflare)", mask(cf_tok) if cf_tok else "-",
                (lambda: bearer("https://api.cloudflare.com/client/v4/user/tokens/verify", cf_tok)) if cf_tok
                else "MISSING"))
    out.append(("CF_ACCOUNT_ID", "set" if env.get("CF_ACCOUNT_ID") else "-", "SET" if env.get("CF_ACCOUNT_ID") else "MISSING"))
    hf = env.get("HF_TOKEN")
    out.append(("HF_TOKEN", mask(hf) if hf else "-",
                (lambda: bearer("https://huggingface.co/api/whoami-v2", hf)) if hf else "MISSING"))
    ku, kk, kt = env.get("KAGGLE_USERNAME"), env.get("KAGGLE_KEY"), env.get("KAGGLE_API_TOKEN")
    if (ku and kk) or kt:
        def kaggle() -> str:
            url = "https://www.kaggle.com/api/v1/kernels/list?page=1&pageSize=1"
            tries = []
            if ku and kk:  # legacy username + key (Basic)
                tries.append(("basic", {"Authorization": "Basic " + base64.b64encode(f"{ku}:{kk}".encode()).decode()}))
            for name, tok in (("token", kt), ("key-as-token", kk)):  # new-style API tokens (Bearer)
                if tok:
                    tries.append((name, {"Authorization": f"Bearer {tok}"}))
            last = ""
            for name, h in tries:
                v = verdict(*http(url, h))
                if v == "OK":
                    return f"OK ({name})"
                last = v
            return last
        out.append(("KAGGLE (key / token)", mask(kt or kk or ""), kaggle))
    else:
        out.append(("KAGGLE (key / token)", "-", "MISSING"))
    an = env.get("ANTHROPIC_API_KEY")  # optional: only the "claude" planner uses it
    out.append(("ANTHROPIC_API_KEY", mask(an) if an else "-",
                (lambda: verdict(*http("https://api.anthropic.com/v1/models",
                                       {"x-api-key": an, "anthropic-version": "2023-06-01"}))) if an else OPTIONAL))
    fal = env.get("FAL_KEY")  # optional: fal.ai image-to-video only
    out.append(("FAL_KEY", mask(fal) if fal else "-", "SET" if fal else OPTIONAL))
    vk = bool(env.get("VAULT_KEY")) or env.get("VAULT_KEY_SET") == "true"
    out.append(("VAULT_KEY", "set" if vk else "-", "SET" if vk else "MISSING"))
    out.append(("YT_COOKIES", "set" if env.get("HAS_COOKIES") == "true" else "-",
                "SET" if env.get("HAS_COOKIES") == "true" else "MISSING"))
    return out


def available_models(key: str) -> list[str]:
    """Names of the generateContent models this key can use (flash / pro / lite families), for picking fallbacks."""
    names: list[str] = []
    token = ""
    for _ in range(5):
        code, body = http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
                          + (f"&pageToken={token}" if token else ""), {"x-goog-api-key": key}, timeout=KEY_TIMEOUT,
                          limit=2_000_000)
        if code != 200:
            break
        data = json.loads(body) if body.strip().startswith("{") else {}
        for m in data.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                names.append(m.get("name", "").replace("models/", ""))
        token = data.get("nextPageToken", "")
        if not token:
            break
    return [n for n in names if n.startswith("gemini-")]


def run() -> list[tuple[str, str, str]]:
    """Gemini keys on their own pool (5 workers, each key <= 10 + 2 x 20 s), the other tokens in parallel to it."""
    items = checks()
    is_g = lambda n: n.startswith("gemini[")  # noqa: E731
    with cf.ThreadPoolExecutor(GEMINI_WORKERS) as gx, cf.ThreadPoolExecutor(8) as ox:
        futs = {i: (gx if is_g(n) else ox).submit(c) for i, (n, _, c) in enumerate(items) if callable(c)}
        res = []
        for i, (name, tail, c) in enumerate(items):
            try:
                st = futs[i].result(timeout=KEY_TIMEOUT + 2 * GEN_TIMEOUT + 60) if i in futs else str(c)
            except Exception as e:  # noqa: BLE001
                st = f"ERR {type(e).__name__}"
            res.append((name, tail, st))
    return res


def main() -> int:
    import time

    t0 = time.monotonic()
    res = run()
    took = time.monotonic() - t0
    w = max(len(n) for n, _, _ in res)
    lines = [f"{n:<{w}}  {t:<9}  {s}" for n, t, s in res]
    print("\n".join(lines), flush=True)
    print(f"key check took {took:.1f}s", flush=True)
    keys = collect_keys()
    if keys:
        models = available_models(keys[0])
        print("gemini models for generateContent: " + (", ".join(models) or "-"), flush=True)
        # which fallback candidates answer right now (one key, in parallel)
        cands = [m for m in ("gemini-flash-latest", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
                             "gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite")
                 if m in models or m.endswith("latest")]
        with cf.ThreadPoolExecutor(GEMINI_WORKERS) as ex:
            probes = dict(zip(cands, ex.map(lambda m: _probe(keys[0], m), cands)))

        def why(code: int, body: str) -> str:  # the API's own reason text (it never contains the key)
            m = re.search(r'"message":\s*"([^"]{0,70})', body)
            return f"{code or 'TIMEOUT'}" + (f" ({m.group(1)})" if code == 400 and m else "")
        print("fallback probe: " + ", ".join(f"{m}={why(*r)}" for m, r in probes.items()), flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### Key check\n\n| key | tail | status |\n|---|---|---|\n")
            f.writelines(f"| {n} | `{t}` | {s} |\n" for n, t, s in res)
    if "--telegram" in sys.argv and os.environ.get("TELEGRAM_BOT_TOKEN"):
        icon = lambda s: ("✅" if s.startswith("OK") or s == "SET" else "⚪" if s.startswith("OPTIONAL")  # noqa: E731
                          else "⏳" if s.startswith(("QUOTA", "BUSY", "TIMEOUT")) else "❌")
        text = (f"🔑 Kalitlar holati (smoke=keys, {took:.0f} s)\n"
                + "\n".join(f"{icon(s)} {n} {t}: {s}" for n, t, s in res))
        subprocess.run([sys.executable, str(ROOT / "pipeline" / "tg_send.py"), "--text", text], check=False)
    bad = [n for n, _, s in res if s.startswith(("DEAD", "ERR"))]
    return 1 if bad and "--strict" in sys.argv else 0


if __name__ == "__main__":
    raise SystemExit(main())
