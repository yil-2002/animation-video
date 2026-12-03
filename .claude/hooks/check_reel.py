#!/usr/bin/env python3
"""PostToolUse: after an edit of a studio scene, type-check and check its SVG paths. Exit 2 shows the problems to
Claude. Only reads; the file path is passed as an argument, never through a shell."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    try:
        path = Path(json.load(sys.stdin)["tool_input"]["file_path"]).resolve()
        rel = path.relative_to(ROOT / "video").as_posix()
    except (ValueError, KeyError, TypeError):
        return 0
    if not re.fullmatch(r"src/reels/.+\.tsx", rel) or not path.is_file():
        return 0
    video, problems = ROOT / "video", []
    tsc = video / "node_modules" / ".bin" / "tsc"
    if tsc.exists():
        out = subprocess.run([str(tsc), "--noEmit", "--pretty", "false"], cwd=video, capture_output=True, text=True,
                             timeout=90).stdout
        # only this file: sibling scenes may be half written by other agents right now
        problems += [line for line in out.splitlines() if line.startswith(rel)]
        svg = subprocess.run(["node", "scripts/check_svg_bounds.mjs", rel], cwd=video, capture_output=True,
                             text=True, timeout=30)
        if svg.returncode:
            problems += svg.stderr.splitlines()
    if not problems:
        return 0
    print("\n".join(problems[:20]), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
