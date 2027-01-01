"""
Does the real AI pick the right action for everyday wording?

Each phrase takes the app's own path: the built-in rules first, then the AI with Covemind's real
instructions and tools. Tools are only recorded, never run. Uses your own key, so not part of CI.

    set GEMINI_API_KEY=...            (or GROQ_API_KEY with --provider groq)
    venv\\Scripts\\python.exe scripts\\run_ai_eval.py tests\\eval\\human_phrases.json
    ... --backup    what the backup providers (Groq, OpenAI, local AI) are shown: fewer tools, shorter text
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
os.environ.setdefault("JARVIS_DATA_DIR", tempfile.mkdtemp(prefix="covemind-eval-"))  # never the user's own data

logging.disable(logging.WARNING)  # only the results matter here
import httpx  # noqa: E402
from run_eval import EVAL_NOW, route  # noqa: E402
import core.brain  # noqa: E402,F401  (package first: brain.py and tools import each other)
from core.brain.tool_router import no_such_tool  # noqa: E402

GEMINI = ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-flash-latest")
GROQ = ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b")
# After one of these the AI still has to act, so the conversation goes on.
LOOKS_FIRST = {"find_files", "list_directory", "list_open_windows", "get_active_window_context", "get_file_info", "analyze_screen"}


def build(backup: bool) -> tuple[str, list]:
    """The instructions and tools exactly as the app hands them to the AI."""
    from core.brain.brain import Brain
    from google.genai import types

    brain = Brain(memory=None)
    with patch("core.reminder_time.now_local", lambda: EVAL_NOW):
        prompt = brain._get_system_prompt()
    callables = brain._chat_tool_callables()
    if backup:
        engine = brain.reasoning
        keep = [f for f in callables if f.__name__ in engine.FALLBACK_TOOLS]
        return prompt[:2500], [engine._callable_to_openai_schema(f) for f in keep]
    client = brain.reasoning._client or __import__("google.genai").genai.Client(api_key="unused")
    tools = []
    for f in callables:
        d = types.FunctionDeclaration.from_callable(client=client, callable=f).model_dump(exclude_none=True, mode="json")
        tools.append({"type": "function", "function": json.loads(
            json.dumps({k: d[k] for k in ("name", "description", "parameters") if k in d}),
            object_hook=lambda o: {k: v.lower() if k == "type" and isinstance(v, str) else v for k, v in o.items()})})
    return prompt, tools


class Model:
    def __init__(self, provider: tuple, model: str | None, cache: Path | None):
        self.url, key_name, default = provider
        self.key, self.model, self.cache = os.environ.get(key_name, ""), model or default, cache

    def ask(self, messages: list, tools: list) -> dict:
        body = {"model": self.model, "messages": messages, "tools": tools, "temperature": 0.4}
        saved = self.cache and self.cache / (hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest() + ".json")
        if saved and saved.exists():
            return json.loads(saved.read_text(encoding="utf-8"))
        problem = ""
        for wait in (3, 8, 20, 35, 60, 60, 60, 60):  # free plans allow only a few requests a minute
            try:
                r = httpx.post(f"{self.url}/chat/completions", json=body, timeout=60,
                               headers={"Authorization": f"Bearer {self.key}"})
                if r.status_code == 200:
                    message = r.json()["choices"][0]["message"]
                    if saved:
                        saved.write_text(json.dumps(message), encoding="utf-8")
                    return message
                problem = f"{r.status_code} {r.text[:300]}"
                if r.status_code not in (429, 500, 502, 503) or "PerDay" in r.text:  # used up until tomorrow
                    break
            except httpx.HTTPError as e:
                problem = repr(e)
            time.sleep(wait)
        raise RuntimeError(problem)


def pretend(name: str, args: dict) -> str:
    """A believable result without doing anything. Reminder times go through the real time reader."""
    if name == "create_reminder_or_timer":
        from core import reminder_time
        when = args.get("when") or ""
        schedule = reminder_time.read_when(when) if when else reminder_time.Schedule(
            reminder_time.now_local() + timedelta(seconds=args.get("trigger_in_seconds") or 0))
        question = schedule.question or reminder_time.question_if_ai_guessed(schedule, when)
        if question:
            return json.dumps({"success": False, "error": question, "next_step": "Ask the user this now. Don't try another time yourself."})
    if name == "list_and_manage_reminders" and args.get("action", "list") == "list":
        return json.dumps({"success": True, "active_reminders": [{"reminder_id": "rem_1", "title": "Alarm", "when_text": "tomorrow at 7:00 AM"}]})
    if name in ("find_files", "list_directory"):
        return json.dumps({"success": True, "files": ["C:\\Users\\me\\Documents\\chapter 4 notes.pdf", "C:\\Users\\me\\Downloads\\project report.pdf"]})
    return json.dumps({"success": True})


def run_phrase(text: str, model: Model, prompt: str, tools: list, now_line) -> dict:
    ruled = route(text)
    if ruled["kind"] != "chat":
        name = ruled["local"] or (ruled["tools"] or ["ask"])[0]
        return {"by": "rules", "calls": [] if name == "ask" else [(name, ruled.get("args") or {})],
                "say": ruled.get("question", ""), "asked": name == "ask"}
    from core.reminder_time import user_words
    user_words.set(text)
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": now_line(text)}]
    calls, failed = [], False
    for _ in range(4):
        reply = model.ask(messages, tools)
        if not reply.get("tool_calls"):
            return {"by": "ai", "calls": calls, "say": reply.get("content") or "", "asked": failed or "?" in (reply.get("content") or "")}
        messages.append({"role": "assistant", "content": reply.get("content") or "", "tool_calls": reply["tool_calls"]})
        for call in reply["tool_calls"]:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"] or "{}")
            known = [t["function"]["name"] for t in tools]
            result = pretend(name, args) if name in known else json.dumps({"success": False, "error": no_such_tool(name, known)})
            failed = '"success": false' in result
            if not failed:
                calls.append((name, args))
            messages.append({"role": "tool", "tool_call_id": call["id"], "name": name, "content": result})
        if calls and not failed and calls[-1][0] not in LOOKS_FIRST:
            return {"by": "ai", "calls": calls, "say": "", "asked": False}
    return {"by": "ai", "calls": calls, "say": "(kept trying)", "asked": False}


def judge(case: dict, got: dict) -> str:
    """"" when right, otherwise what went wrong."""
    expect = case["expect"]
    acted = [c for c in got["calls"] if c[0] not in LOOKS_FIRST] or [c for c in got["calls"] if c[0] in expect]
    if not acted:
        if "ask" in expect and got["asked"]:
            return ""
        if "none" in expect or "_local_time" in expect:
            return ""
        return "only asked: " + got["say"][:90] if got["asked"] else "did nothing: " + got["say"][:90]
    name, args = acted[0]
    if name == "_open_url_local":
        name = "open_application"
    if name not in expect:
        return f"chose {name} {json.dumps(args, ensure_ascii=False)[:110]}"
    if name == "create_reminder_or_timer" and (case.get("when") or case.get("repeat")):
        from core import reminder_time
        seconds = args.get("trigger_in_seconds") or 0
        s = reminder_time.read_when(args["when"]) if args.get("when") else reminder_time.Schedule(EVAL_NOW + timedelta(seconds=seconds))
        if case.get("when") and (not s.when or abs(s.when - datetime.fromisoformat(case["when"])) > timedelta(seconds=59)):
            return f"WRONG TIME {s.when} from {args}"
        if bool(case.get("repeat")) != bool(s.repeat):
            return f"WRONG REPEAT {s.repeat} from {args}"
        if case.get("at") and s.when.strftime("%H:%M") != case["at"]:
            return f"WRONG TIME {s.when} from {args}"
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phrases", type=Path)
    ap.add_argument("--provider", choices=["gemini", "groq"], default="gemini")
    ap.add_argument("--model")
    ap.add_argument("--backup", action="store_true")
    ap.add_argument("--cache", type=Path, help="folder that remembers answers, so a rerun costs no quota")
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)

    prompt, tools = build(args.backup)
    model = Model(GEMINI if args.provider == "gemini" else GROQ, args.model, args.cache)
    try:
        from core.brain.assistant_orchestrator import with_current_time as now_line
    except ImportError:
        now_line = str
    cases = json.loads(args.phrases.read_text(encoding="utf-8"))

    def one(case):
        try:
            got = run_phrase(case["request"], model, prompt, tools, now_line)
            return case, got, judge(case, got)
        except RuntimeError as e:
            return case, {"by": "-"}, f"NOT TESTED {e}"

    with patch("core.reminder_time.now_local", lambda: EVAL_NOW), ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(one, cases))
    for case, got, wrong in results:
        print(f"{'ok  ' if not wrong else 'FAIL'} {got['by']:<5} {case['group']:<9} {case['request'][:70]:<70} {wrong}")
    good, skipped = sum(not w for *_, w in results), sum(w.startswith("NOT TESTED") for *_, w in results)
    print(f"\n{good}/{len(results) - skipped} right" + (f", {skipped} not tested" if skipped else ""))
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
