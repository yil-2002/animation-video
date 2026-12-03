"""Keep the lecture span every published reel was cut from: lossless FLAC + cut map, sealed with VAULT_KEY into
the public release 'lecture-clips' (the stocked lecture itself is deleted once processed). Run after a successful
production run:

    python pipeline/keep.py              # seal and upload (needs VAULT_KEY and gh / GH_TOKEN)
    python pipeline/keep.py --no-upload  # seal only (work/keep/)

The source is the downloaded original (work/<id>/source.*); YouTube audio is already lossy - FLAC only avoids a
further loss. Nothing here is ever uploaded unsealed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
CLIPS = ROOT / "video" / "public" / "clips"
VAULT_SH = ROOT / "scripts" / "vault.sh"
RELEASE = "lecture-clips"


def source_audio(d: Path) -> Path | None:
    originals = sorted(p for p in d.glob("source*") if p.suffix not in (".json", ".part"))
    for p in [*originals, d / "audio.mp3"]:
        if p.is_file():
            return p
    return None


def seal(cut_file: Path, work: Path = WORK) -> Path | None:
    """cut.json -> work/keep/<random>.sealed (FLAC of the span + the cut map); None without a source. The release
    is public, so the asset name says nothing about the lecture."""
    cut = json.loads(cut_file.read_text())
    src = source_audio(work / cut["vid"])
    if src is None:
        print(f"keep: {cut['clip_id']}: source audio not found", flush=True)
        return None
    lo = min(a for a, _ in cut["pieces"])
    hi = max(b for _, b in cut["pieces"])
    keep = work / "keep"
    keep.mkdir(parents=True, exist_ok=True)
    flac, meta, tar = (keep / f"{cut['clip_id']}{ext}" for ext in (".flac", ".json", ".tar"))
    sealed = keep / f"{uuid.uuid4().hex}.sealed"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ss", f"{lo:.3f}", "-to", f"{hi:.3f}",
                        "-vn", "-c:a", "flac", str(flac)], check=True)
        meta.write_text(json.dumps({**cut, "offsetS": lo, "source": src.name}, ensure_ascii=False))
        with tarfile.open(tar, "w") as t:
            t.add(flac, arcname="clip.flac")
            t.add(meta, arcname="cut.json")
        subprocess.run(["bash", str(VAULT_SH), "seal", str(tar), str(sealed)], check=True)
    finally:
        for p in (flac, meta, tar):
            p.unlink(missing_ok=True)
    return sealed


def upload(sealed: Path) -> None:
    def gh(*args: str, check: bool = True) -> int:
        return subprocess.run(["gh", *args], check=check, capture_output=True, text=True).returncode

    if gh("release", "view", RELEASE, check=False):
        gh("release", "create", RELEASE, "--prerelease", "--title", "Lecture clips (sealed)",
           "--notes", "Encrypted source audio of published reels (VAULT_KEY).")
    gh("release", "upload", RELEASE, str(sealed))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-upload", action="store_true")
    args = ap.parse_args(argv)
    kept = failed = 0
    for cut_file in sorted(CLIPS.glob("*/cut.json")):
        try:
            sealed = seal(cut_file, WORK)
            if sealed is None:
                failed += 1
                continue
            if not args.no_upload:
                upload(sealed)
                sealed.unlink()
                cut_file.unlink()
            kept += 1
        except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as e:
            failed += 1
            print(f"::warning::keep: {cut_file.parent.name}: {type(e).__name__}", flush=True)
    print(f"keep: {kept} clip(s) sealed{'' if args.no_upload else ' and uploaded'}, {failed} failed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
