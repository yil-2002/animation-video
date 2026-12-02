"""pytest: the pipeline modules import from pipeline/ (run.py needs the unlocked vault: scripts/vault.sh unlock)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "mac"), str(ROOT / "hybrid_25d")]

import run  # noqa: E402

# several tests replace run._ask_planner with a stub; the real one stays reachable here
ORIG_ASK_PLANNER = run._ask_planner
