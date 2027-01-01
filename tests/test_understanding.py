"""What the AI needs to understand everyday wording: the right tools, a right clock, and rules that don't jump in."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import core.brain  # noqa: F401  (package first: brain.py and the tools import each other)
from core import reminder_time
from core.brain.assistant_orchestrator import AssistantOrchestrator, with_current_time
from tools import automation_tools, everyday_tools, web_tools


def _plan(text):
    return AssistantOrchestrator(brain=None)._create_plan(text, "chat")


@pytest.mark.parametrize("text", [
    "i finally organized my whole desktop myself today, proud of me", "yesterday i cleaned up my downloads folder",
    "i already muted my volume", "don't empty the recycle bin", "never organize my desktop",
    "write an essay on how weather affects farmers", "write me a short poem about the weather",
    "homework: write 5 lines on why weather changes",
    "create a file called shopping.txt with milk and eggs",  # the AI writes the real contents, not a made-up list
])
def test_stories_and_writing_tasks_start_no_action(text):
    assert [s.tool_name for s in _plan(text)] == [None]


@pytest.mark.parametrize("text,tool", [
    ("organize my desktop", "smart_organize_folder"), ("i want to organize my desktop", "smart_organize_folder"),
    ("i need the weather in surat", "get_weather"), ("empty the recycle bin", "control_windows_setting"),
])
def test_real_commands_still_work(text, tool):
    assert _plan(text)[0].tool_name == tool


@pytest.mark.parametrize("text,wait,clock", [
    ("umm can you remind me at 4, no wait, make it 5 pm to get chotu", None, (17, 0)),
    ("remind me in 10 minutes, sorry, 20 minutes to check rice", 20, None),
    ("remind me at 6, sorry in 20 minutes to call", 20, None),
    ("remind me in 10 min no wait at 6 pm to call", None, (18, 0)),
])
def test_the_corrected_time_counts(text, wait, clock):
    parsed = reminder_time.parse_reminder(text)
    assert not parsed.question
    assert parsed.delta == (timedelta(minutes=wait) if wait else None)
    assert (parsed.clock or (None,) * 2)[:2] == (clock or (None, None))


def test_every_message_carries_the_time_now(monkeypatch):
    """The chat's instructions are written once; the app can stay open for days."""
    sent = []
    orchestrator = AssistantOrchestrator(brain=None)
    orchestrator.brain = SimpleNamespace(reasoning=SimpleNamespace(send_message=lambda text, **kw: sent.append((text, kw)) or "ok"))
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 2, 9, 5))
    orchestrator._converse("what day is it", SimpleNamespace(session_id=None, user_id=None))
    text, kw = sent[0]
    assert text == "[Now: Saturday 02 January 2027, 09:05 AM]\nwhat day is it" == with_current_time("what day is it")
    assert kw["raw_message"] == "what day is it"  # history keeps the user's own words


def test_ai_gets_the_everyday_tools_and_the_instructions():
    from core.brain.brain import Brain
    from core.brain.reasoning_engine import ReasoningEngine
    offered = {"open_application", "get_system_info", "take_screenshot"}
    assert offered <= Brain.CHAT_EXTRA_TOOLS
    assert offered | {"control_windows_setting", "compose_and_launch_message"} <= ReasoningEngine.FALLBACK_TOOLS
    # Backup providers get the first 2500 characters only.
    from core.prompts.composer import PromptComposer
    assert "don't set an alarm" in PromptComposer().compose_for_chat(tool_categories={"web": ["web_search"]})[:2500]
    described = ReasoningEngine(api_key="")._callable_to_openai_schema(everyday_tools.manage_personal_notes_and_todos)
    assert "'complete'" in described["function"]["description"]


# ─── The tools do what the AI picks them for ─────────────────────────────────

def test_websites_open_by_name_and_only_known_ones_without_asking(monkeypatch):
    from core.security import SecurityGuard
    opened = []
    monkeypatch.setattr(automation_tools.webbrowser, "open", lambda url: opened.append(url) or True)
    assert "Opened YouTube" in automation_tools.open_application("YouTube")
    assert opened == ["https://www.youtube.com"]
    assert "youtube" in automation_tools.SAFE_APP_NAMES and "evil.example" not in automation_tools.SAFE_APP_NAMES
    assert SecurityGuard  # the guard asks for every name outside SAFE_APP_NAMES


@pytest.mark.parametrize("value,page", [("Dark Mode", "colors"), ("wi-fi", "network-wifi"), ("brightness", "display"),
                                        (None, ""), ("wifi & calc.exe", ""), ("x\" & del *", "")])
def test_only_fixed_settings_pages_reach_the_command_line(monkeypatch, value, page):
    ran = []
    monkeypatch.setattr(everyday_tools.subprocess, "Popen", lambda cmd, **k: ran.append(cmd))
    assert everyday_tools.control_windows_setting("open_settings", value)["success"]
    assert ran == [["cmd", "/c", "start", f"ms-settings:{page}"]]


def test_whatsapp_opens_a_draft_and_never_claims_it_was_sent(monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda url: opened.append(url) or True)
    res = everyday_tools.compose_and_launch_message("Rahul", body="I'm late & sorry", channel="whatsapp", open_client=True)
    assert opened == ["https://wa.me/?text=I%27m%20late%20%26%20sorry"]
    assert "Not sent yet" in res["message"]
    everyday_tools.compose_and_launch_message("+91 98765 43210", body="hi there", channel="whatsapp", open_client=True)
    assert opened[1] == "https://wa.me/919876543210?text=hi%20there"


def _wttr_day(low, high, rain):
    return {"mintempC": low, "maxtempC": high, "hourly": [{"chanceofrain": "0"}, {"chanceofrain": rain}]}


def test_weather_includes_rain_and_tomorrow(monkeypatch):
    data = {"current_condition": [{"weatherDesc": [{"value": "Sunny "}], "temp_C": "24", "FeelsLikeC": "25"}],
            "nearest_area": [{"areaName": [{"value": "Anand"}]}],
            "weather": [_wttr_day("14", "27", "5"), _wttr_day("15", "28", "70"), _wttr_day("15", "29", "10")]}
    reply = SimpleNamespace(raise_for_status=lambda: None, json=lambda: data, text="Anand: Sunny")
    monkeypatch.setattr(web_tools, "_get_session", lambda: SimpleNamespace(get=lambda url, **k: reply))
    assert web_tools.get_weather("") == (
        "The current weather in Anand: Sunny, 24°C, feels like 25°C\nToday: 14 to 27°C, chance of rain 5%\n"
        "Tomorrow: 15 to 28°C, chance of rain 70%\nDay after tomorrow: 15 to 29°C, chance of rain 10%")
    data.clear()  # unexpected answer: still the weather now
    assert web_tools.get_weather("") == "The current weather in Anand: Sunny"


def test_system_report_has_battery_and_heaviest_apps(monkeypatch):
    monkeypatch.setattr(automation_tools.psutil, "sensors_battery", lambda: SimpleNamespace(percent=41.6, power_plugged=False), raising=False)
    report = automation_tools.get_system_info()
    assert "42% (on battery)" in report and "Most memory:" in report
    monkeypatch.setattr(automation_tools.psutil, "sensors_battery", lambda: None, raising=False)
    assert "no battery found" in automation_tools.get_system_info()


# ─── One Gemini model backs up the other ─────────────────────────────────────

@pytest.mark.parametrize("error,answer", [("503 UNAVAILABLE high demand", "hi from gemini-flash-latest"),
                                          ("401 api key not valid", None)])
def test_busy_gemini_model_is_backed_up_by_the_other(monkeypatch, error, answer):
    from core.brain.reasoning_engine import ReasoningEngine
    asked = {}

    class Chats:
        def create(self, model, config, history=None):
            asked.update(model=model, tools=config.tools, history=history)
            return SimpleNamespace(send_message=lambda text: SimpleNamespace(text=f"hi from {model}"))

    def busy(_):
        raise RuntimeError(error)

    engine = ReasoningEngine(api_key="")
    engine.groq_key = engine.openai_key = engine.ollama_host = None
    engine._model_name = "gemini-flash-lite-latest"
    engine._tools = [everyday_tools.list_and_manage_reminders]
    engine._client = SimpleNamespace(chats=Chats())
    engine._session_chats["default:default"] = SimpleNamespace(send_message=busy)
    engine._session_histories["default:default"] = [{"role": "user", "content": "hey"}, {"role": "assistant", "content": "hello"}]
    reply = engine.send_message("who are you")
    if answer:
        assert reply == answer
        assert asked["tools"] == engine._tools and [c.role for c in asked["history"]] == ["user", "model"]
        assert engine._session_histories["default:default"][-1] == {"role": "assistant", "content": answer}
    else:
        assert not asked and "rejected the API key" in reply


# ─── The AI may never make up a reminder time ────────────────────────────────

@pytest.mark.parametrize("earlier,text,sets", [
    ([], "mummy ko bijli ka bill bharna yaad dilana hai mujhe", False), ([], "remid me to cal nani", False),
    ([], "kaal mane yaad karavjo", False), ([], "बिल भरने का याद दिलाना", False),
    ([], "kal subah saat baje utha dena", True), ([], "kaale savare 7 vage", True), ([], "kl mrng 5 bje", True), ([], "parso 21:00 baje", True), ([], "nudge me in an hour tomorrow morning", True),
    ([], "सुबह आठ बजे याद दिलाना", True), ([], "saat vage sanje", True),
    (["kal 6 baje yaad dilana"], "subah", True), (["hi"], "subah", False),
])
def test_ai_cannot_set_a_time_nobody_said(monkeypatch, earlier, text, sets):
    from core.brain.reasoning_engine import ReasoningEngine
    saved = []
    monkeypatch.setattr(everyday_tools, "_load_reminders", lambda: [])
    monkeypatch.setattr(everyday_tools, "_save_reminders", lambda r: saved.extend(r))
    monkeypatch.setattr(everyday_tools, "_schedule", lambda *a: None)
    results = []
    engine = ReasoningEngine(api_key="")
    engine._client = SimpleNamespace()
    engine._session_histories["default:default"] = [{"role": "user", "content": t} for t in earlier]

    def ai_guesses(_):
        results.append(everyday_tools.create_reminder_or_timer("x", when="tomorrow at 9 am"))
        return SimpleNamespace(text="done")

    engine._session_chats["default:default"] = SimpleNamespace(send_message=ai_guesses)
    engine.send_message("[Now: Friday 01 January 2027, 12:47 PM]\n" + text, raw_message=text)
    assert results[0]["success"] == bool(saved) == sets
    assert sets or results[0]["error"] == reminder_time.ASK_WHEN
    # Afterwards the built-in rules are not affected by what was said to the AI.
    assert everyday_tools.create_reminder_or_timer("x", when="tomorrow at 9 am")["success"]


@pytest.mark.parametrize("error,asked_again", [("429 rate_limit_exceeded: tokens per minute", False), ("400 tool_use_failed", True)])
def test_ai_without_tools_never_pretends_it_acted(monkeypatch, error, asked_again):
    from core.brain.llm_providers import ProviderError
    from core.brain.reasoning_engine import ReasoningEngine
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        if "tools" in kwargs:
            raise ProviderError("groq", error.split()[0], error)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Not done, try again.", tool_calls=None))])

    monkeypatch.setattr("time.sleep", lambda s: None)
    engine = ReasoningEngine(api_key="")
    engine._tools = [everyday_tools.list_and_manage_reminders]
    client = SimpleNamespace(provider="groq", chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    if asked_again:
        assert engine._execute_fallback_with_tools(client, "m", [{"role": "user", "content": "remind me at 6"}]) == "Not done, try again."
        assert "NOT done" in calls[1]["messages"][-1]["content"]
    else:
        with pytest.raises(ProviderError):  # so the caller waits or uses the next provider, with tools
            engine._execute_fallback_with_tools(client, "m", [{"role": "user", "content": "remind me at 6"}])
        assert len(calls) == 1


@pytest.mark.parametrize("said,when,question", [
    ("kal 6 baje fees bharna hai", "tomorrow at 6 pm", "Is that 6:00 in the morning"),
    ("har roz 9 baje dawai", "every day at 9 pm", "Is that 9:00 in the morning"),
    ("kal shaam 6 baje fees", "tomorrow at 6 pm", None), ("aaj 6 baje fees", "today at 6 pm", None),
    ("aadhe ghante baad", "in 30 minutes", None), ("48 ghante baad", "in 48 hours", None), ("har 2 ghante me paani", "every 2 hours", None),
    ("kl 6bje evng ko", "tomorrow at 6 pm", None),
])
def test_ai_cannot_choose_morning_or_evening_for_the_user(monkeypatch, said, when, question):
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 12, 47))
    for name in ("_save_reminders", "_schedule"):
        monkeypatch.setattr(everyday_tools, name, lambda *a: None)
    monkeypatch.setattr(everyday_tools, "_load_reminders", lambda: [])
    token = reminder_time.user_words.set(said)
    try:
        got = everyday_tools.create_reminder_or_timer("x", when=when)
    finally:
        reminder_time.user_words.reset(token)
    assert got.get("error", "").startswith(question) if question else got["success"], got


def test_a_shortened_tool_name_gets_a_hint_and_runs_nothing():
    from core.brain.tool_router import ToolRouter
    router = ToolRouter()
    router.register_callable(everyday_tools.manage_personal_notes_and_todos, category="everyday")
    result = router.execute_tool("manage_personal_todos", {"action": "delete", "content": "x"}, interactive=False)
    assert not result.success and "Did you mean 'manage_personal_notes_and_todos'" in result.error
