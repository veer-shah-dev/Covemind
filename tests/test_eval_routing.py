"""Routing evaluation gate: every realistic request must take the expected path (no AI calls)."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_eval():
    spec = importlib.util.spec_from_file_location("run_eval", ROOT / "scripts" / "run_eval.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_routing_eval_passes():
    report = _load_eval().run_eval()
    failures = [f"{r['id']}: {r['request']!r} -> {r['got']}" for r in report["results"] if not r["passed"]]
    assert not failures, "Routing regressions:\n" + "\n".join(failures)
    assert report["total"] >= 30


# Everyday wording: casual, spoken, misspelt and Hinglish, plus traps that only look like commands.
# Written by the developers, not collected from real users. "needs_ai" marks the ones the keyword
# rules can't understand; strict, so the mark must be removed as soon as one starts to work.
_PHRASES = json.loads((ROOT / "tests" / "eval" / "natural_phrases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", [
    pytest.param(c, id=c["request"], marks=[pytest.mark.xfail(strict=True, reason="needs the AI: see scripts/run_ai_eval.py")] if c.get("needs_ai") else [])
    for c in _PHRASES])
def test_everyday_phrases(case):
    ev = _load_eval()
    got = ev.route(case["request"])
    assert ev.check(case, got), got


def test_phrases_that_need_the_ai_reach_the_ai():
    """Not understood is fine for now; doing the wrong thing is not."""
    ev = _load_eval()
    wrong = {c["request"]: got for c in _PHRASES if c.get("needs_ai") and (got := ev.route(c["request"]))["kind"] != "chat"}
    assert not wrong
