#!/usr/bin/env python3
"""gflow o'rnini bosuvchi soxta dastur (v0.101.0 javob shakli): t2i -> JSON + .jpg; upscale -> *_2k.jpg."""
import json, os, pathlib, sys
a = sys.argv[1:]
prof = os.environ["GFLOW_CLI_PROFILE"]; limit = int(os.environ.get("FAKE_LIMIT", "3"))
d = pathlib.Path(os.environ["FAKE_DIR"]); d.mkdir(exist_ok=True); f = d / prof
if prof == os.environ.get("FAKE_AUTHFAIL"): print("auth", file=sys.stderr); sys.exit(3)
if prof == os.environ.get("FAKE_NOSESSION"):  # haqiqiy v0.101.0 xatti-harakati
    print(f"No session for profile '{prof}'. Run gflow auth login first.", file=sys.stderr); sys.exit(2)
if a[1] == "upscale":
    n = d / "up_fail"
    k = int(n.read_text()) if n.exists() else 0
    if k < int(os.environ.get("FAKE_UPFAIL", "0")):  # birinchi N urinish exit 23
        n.write_text(str(k + 1)); print("UiSelectorDriftError", file=sys.stderr); sys.exit(23)
    out = pathlib.Path(a[a.index("--out") + 1]) / "images" / "2026-11-17"; out.mkdir(parents=True, exist_ok=True)
    (out / f"{a[2]}_2k.jpg").write_bytes(b"2k"); sys.exit(0)
if "--model" in a and a[a.index("--model") + 1] in os.environ.get("FAKE_MODEL_QUOTA", "").split(","):  # model-level quota
    print("RESOURCE_EXHAUSTED: quota exceeded", file=sys.stderr); sys.exit(1)
n = int(f.read_text()) if f.exists() else 0
if n >= limit: print("RESOURCE_EXHAUSTED: quota exceeded", file=sys.stderr); sys.exit(1)
f.write_text(str(n + 1))
of = pathlib.Path(a[a.index("--out-file") + 1]).with_suffix(".jpg"); of.write_bytes(b"1k")
print(json.dumps({"status": "ok", "project_id": "proj-1", "images": [{"media_name": f"media-{prof}-{n}", "local_path": str(of)}]}))
