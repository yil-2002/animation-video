"""Gemini API key rotation for the whole pipeline (planner, spelling, QA vision, pictures).

Keys come from GEMINI_API_KEYS (comma / semicolon / newline separated), GEMINI_API_KEY and GEMINI_API_KEY_1..4,
joined into one list without duplicates. Every call takes the next healthy key (round robin):
  429 / RESOURCE_EXHAUSTED            -> that key cools down for this model, the next key is tried at once
  400 API_KEY_INVALID, 401, 403,
  "leaked" / "expired" / PERMISSION   -> the key is DEAD until the end of the run (never tried again)
  503 / 500 / UNAVAILABLE / overload  -> a short wait, then the next key
  anything else (safety block, bad request about the prompt ...) is not the key's fault: raised to the caller.
When no key is left the pool raises NoHealthyKey - run.py then falls back to Groq.

SECURITY: a key never reaches a log, an error text or a commit. Only "gemini[2] (****9x2Q)" is shown, and every
message that leaves the pool goes through sanitize() (any key, or anything that looks like a Google API key, is
replaced by its masked form).
"""
from __future__ import annotations

import os
import re
import time
from typing import Callable, TypeVar

T = TypeVar("T")
_GOOGLE_KEY = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")
ENV_NAMES = ["GEMINI_API_KEYS", "GEMINI_API_KEY"] + [f"GEMINI_API_KEY_{i}" for i in range(1, 5)]


class NoHealthyKey(RuntimeError):
    """Every Gemini key is dead, cooling down after a 429, or busy."""


def collect_keys(env: dict | None = None) -> list[str]:
    env = os.environ if env is None else env
    out: list[str] = []
    for name in ENV_NAMES:
        for k in re.split(r"[,;\s]+", env.get(name) or ""):
            k = k.strip().strip("'\"")
            if k and k not in out:
                out.append(k)
    return out


def mask(key: str) -> str:
    return "****" + key[-4:] if key else "****"


def classify(err: BaseException | str) -> str:
    """quota | dead | busy | other - from the status code / reason in the error text."""
    t = str(err)
    if re.search(r"\b429\b|RESOURCE_EXHAUSTED|quota|rate limit", t, re.I):
        return "quota"
    if re.search(r"API_KEY_INVALID|API key not valid|API key expired|leaked|\b401\b|\b403\b|PERMISSION_DENIED|"
                 r"UNAUTHENTICATED|SERVICE_DISABLED|API_KEY_SERVICE_BLOCKED", t, re.I):
        return "dead"
    if re.search(r"\b503\b|\b500\b|\b502\b|\b504\b|UNAVAILABLE|overloaded|INTERNAL|DEADLINE_EXCEEDED|timed out", t, re.I):
        return "busy"
    if re.search(r"\b400\b", t) and re.search(r"key", t, re.I):
        return "dead"
    return "other"


class GeminiKeyPool:
    def __init__(self, keys: list[str], cooldown_s: float = 90.0, busy_wait_s: float = 4.0,
                 log: Callable[[str], None] | None = None, sleep: Callable[[float], None] = time.sleep):
        self.keys = list(keys)
        self.cooldown_s = cooldown_s
        self.busy_wait_s = busy_wait_s
        self.dead: set[int] = set()
        self.cool: dict[tuple[int, str], float] = {}  # (key index, model) -> usable again at
        self.cursor = 0
        self._log = log or (lambda m: print(m, flush=True))
        self._sleep = sleep

    def __len__(self) -> int:
        return len(self.keys)

    def __bool__(self) -> bool:
        return bool(self.keys)

    def __iter__(self):  # old code iterated over the key list
        return iter(self.keys)

    def label(self, i: int) -> str:
        return f"gemini[{i + 1}] ({mask(self.keys[i])})"

    def sanitize(self, text: object) -> str:
        t = str(text)
        for k in self.keys:
            if k:
                t = t.replace(k, mask(k))
        return _GOOGLE_KEY.sub(lambda m: mask(m.group(0)), t)

    def log(self, msg: str) -> None:
        self._log(self.sanitize(msg))

    def healthy(self, model: str = "") -> list[int]:
        now = time.monotonic()
        return [i for i in range(len(self.keys)) if i not in self.dead and self.cool.get((i, model), 0) <= now]

    def status(self) -> dict[str, str]:
        now = time.monotonic()
        return {self.label(i): "DEAD" if i in self.dead else
                ("COOLDOWN" if any(v > now for (j, _), v in self.cool.items() if j == i) else "OK")
                for i in range(len(self.keys))}

    def call(self, fn: Callable[[str], T], model: str = "", what: str = "gemini", rounds: int = 2) -> T:
        """fn(key) with the next healthy key; rotates on 429 / dead / busy (see module doc)."""
        if not self.keys:
            raise NoHealthyKey("no Gemini key configured")
        last: BaseException | None = None
        for rnd in range(rounds):
            busy_seen = False
            order = [(self.cursor + k) % len(self.keys) for k in range(len(self.keys))]
            for i in order:
                if i not in self.healthy(model):
                    continue
                try:
                    out = fn(self.keys[i])
                    self.cursor = (i + 1) % len(self.keys)  # round robin: the next call starts after this key
                    return out
                except Exception as e:  # noqa: BLE001 - sorted below, never leaks the key
                    last = e
                    kind = classify(e)
                    code = _code(e)
                    if kind == "quota":
                        self.cool[(i, model)] = time.monotonic() + self.cooldown_s
                        self.log(f"{self.label(i)}: QUOTA {code} on {model or what} - next key")
                    elif kind == "dead":
                        self.dead.add(i)
                        self.log(f"{self.label(i)}: DEAD {code} - skipping for the rest of the run")
                    elif kind == "busy":
                        busy_seen = True
                        self.log(f"{self.label(i)}: BUSY {code} on {model or what} - short wait, next key")
                        self._sleep(self.busy_wait_s)
                    else:
                        raise _Sanitized(self.sanitize(f"{what}: {str(e)[:300]}")) from None
            if not busy_seen:
                break
            self._sleep(self.busy_wait_s * 4)  # every live key was busy: one more round after a pause
        raise NoHealthyKey(self.sanitize(f"{what}: no healthy Gemini key ({len(self.dead)} dead, "
                                         f"{len(self.keys)} total); last: {str(last)[:200]}"))


class _Sanitized(RuntimeError):
    """A non-key error from Gemini, with every key masked."""


def _code(e: BaseException) -> str:
    m = re.search(r"\b(4\d\d|5\d\d)\b", str(e))
    return m.group(1) if m else type(e).__name__


POOL = GeminiKeyPool(collect_keys())
