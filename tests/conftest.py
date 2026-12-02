"""pytest: the pipeline modules import from pipeline/ (run.py needs the unlocked vault: scripts/vault.sh unlock)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "mac"), str(ROOT / "hybrid_25d")]

import run  # noqa: E402

# several tests replace run._ask_planner with a stub; the real one stays reachable here
ORIG_ASK_PLANNER = run._ask_planner

import pytest  # noqa: E402

ORIG_MODEL_ALIVE = run._model_alive


@pytest.fixture(autouse=True)
def _no_network_probe(monkeypatch):
    """The main model's 10 s health probe would reach Google: tests decide its answer themselves."""
    monkeypatch.setattr(run, "_model_alive", lambda model, ttl=600.0: True)


ORIG_SPELL_ANSWER = run._spell_answer


@pytest.fixture(autouse=True)
def _spelling_through_the_stubbed_planner(monkeypatch):
    """The spelling stage calls Gemini / Groq directly (20 s main try, lite + audit): the older tests stub
    run._ask_planner, so here the stage goes through it; test_phase1.py tests the real routing."""
    monkeypatch.setattr(run, "_spell_answer",
                        lambda prompt: (run._loads_lenient(run._ask_planner(prompt, strong=True)), "planner"))
