"""What the AI needs to understand everyday wording: the right tools, a right clock, and rules that don't jump in."""

from datetime import datetime, timedelta
from pathlib import Path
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
    "pls don't mute the volume", "i told you not to mute the volume", "stop organizing my downloads folder", "should i empty the recycle bin?",
    "can you not organize my downloads folder", "mom organized my documents folder", "my desktop is so untidy", "don't play any music",
    "i dont want you to mute the volume", "no need to mute the volume", "did you mute the volume", 'what does "mute the volume" mean',
    "why does my pc mute the volume by itself", "shall i empty the recycle bin", "i'll empty the recycle bin later", "you must not organize my desktop",
    "write a python script to organize my downloads folder", "i am done with gym mark it as done", "mark is done with his homework",
    "complete this sentence: when all is said and done", "i already muted my volume", "don't empty the recycle bin", "never organize my desktop",
    "write an essay on how weather affects farmers", "write me a short poem about the weather",
    "homework: write 5 lines on why weather changes",
    "mute the volume at 6 pm", "when the movie starts, mute the volume", "i told you not to open settings", "i can't open settings",
    "i told you not to write an email to rahul", "i said don't add a todo", "why can't i add a todo", "delete everything from my todo list",
    "complete my to-do list", "i told you not to list files", "copy this to my clipboard", "copy hello to clipboard and open notepad",
    "weather in new delhi and mumbai", "whats the weather in Surat and in Rajkot", "yesterday the weather in delhi was awful", "weather for my trip to goa",
    "make a todo app in python", "add milk to my list and eggs to my todo", "remove the last item from my todo list", "take time off my todo list",
    "show my todo list and add milk", "copy my phone number to clipboard", "find files named report and open it", "find files larger than 1 gb",
    "list files in my college folder", "organize my photos folder", "organize my downloads but don't touch pdfs", "delete report.txt and notes.txt",
    "delete report.txt if it is empty", "weather in surat, open notepad", "send the weather in surat to rahul", "write an email validation regex",
    "draft an email to rahul and priya", "open notepad at 6 pm", "set a timer for 25 minutes and mute the volume", "remind me to call nani at 7 pm instead",
    "create a file called shopping.txt with milk and eggs",  # the AI writes the real contents, not a made-up list
])
def test_stories_and_writing_tasks_start_no_action(text):
    assert [s.tool_name for s in _plan(text)] == [None]


@pytest.mark.parametrize("text,tool", [
    ("don't worry, just mute the volume", "control_windows_setting"), ("never mind. what's the weather in surat", "get_weather"),
    ("i just finished my homework, show my to-do list", "manage_personal_notes_and_todos"),
    ("can you please mute my volume", "control_windows_setting"), ("open notepad, don't close it", "open_application"),
    ("organize my downloads but don't delete anything", "smart_organize_folder"), ('add "stop writing late" to my todo list', "manage_personal_notes_and_todos"),
    ("organize my desktop", "smart_organize_folder"), ("i want to organize my desktop", "smart_organize_folder"),
    ("i need the weather in surat", "get_weather"), ("empty the recycle bin", "control_windows_setting"),
])
def test_real_commands_still_work(text, tool):
    assert _plan(text)[0].tool_name == tool


@pytest.mark.parametrize("text,city", [
    ("weather", ""), ("nice weather today bro", ""), ("weather in my city", ""), ("weather on sunday", ""), ("aaj ka weather", ""),
    ("surat ka weather batao", "surat"), ("mumbai ka weather kaisa hai", "mumbai"), ("weather forecast in surat", "surat"),
    ("weather in ahmedabad for tomorrow", "ahmedabad"), ("delhi weather tomorrow morning please", "delhi"), ("weather, surat", "surat"),
    ("weather in st. petersburg", "st. petersburg"), ("weather in são paulo", "são paulo"), ("weather in the city of surat", "surat"),
    ("weather in vadodara day after tomorrow", "vadodara"), ("weather in paris, france tomorrow", "paris, france"),
])
def test_the_weather_is_for_the_city_that_was_named(text, city):
    assert _plan(text)[0].input_variables == {"location": city}


@pytest.mark.parametrize("text,city", [
    ("will it rain tomorrow?", ""), ("is it going to rain in surat tomorrow", "surat"), ("do i need an umbrella today", ""),
    ("should i take my umbrella", ""), ("is it raining in new york now", "new york"), ("will it rain in the evening", ""),
])
def test_rain_questions_get_the_forecast(text, city):
    step = _plan(text)[0]
    assert (step.tool_name, step.input_variables) == ("get_weather", {"location": city})


@pytest.mark.parametrize("text", [
    "will it rain money", "will it rain next month", "why is it raining", "will it rain tomorrow and remind me to take an umbrella",
    "should i take an umbrella to college", "will it rain in surat or mumbai", "if it rains tomorrow remind me", "will it rain on my wedding",
])
def test_other_talk_about_rain_is_left_to_the_ai(text):
    assert _plan(text)[0].tool_name != "get_weather"


@pytest.mark.parametrize("text", ["show todo list", "show me the to-do list", "check my todos", "show to do list"])
def test_the_todo_list_opens_without_the_word_my(text):
    step = _plan(text)[0]
    assert (step.tool_name, step.input_variables["action"]) == ("manage_personal_notes_and_todos", "list")


@pytest.mark.parametrize("text,title", [
    ("please add buy milk to my todo list", "buy milk"), ("put buy milk on my todo list", "buy milk"), ("add buy milk to todo", "buy milk"),
    ("make a new todo buy milk", "buy milk"), ("add to my to-do list: buy milk", "buy milk"), ("add a todo to call mom", "call mom"),
    ("add a task to my to do list: call mom", "call mom"), ('new to-do: "buy milk"', "buy milk"),
])
def test_a_todo_gets_its_own_words(text, title):
    step = _plan(text)[0]
    assert (step.input_variables["action"], step.input_variables["title"]) == ("add", title)


@pytest.mark.parametrize("text,tool,args", [
    ("find report.pdf", "find_files", {"directory": "Documents", "pattern": "*report.pdf*"}),
    ("list files in downloads", "list_directory", {"path": str(Path.home() / "Downloads")}),
    ("delete the file notes.txt from desktop", "safe_delete_file", {"path": str(Path.home() / "Desktop" / "notes.txt")}),
])
def test_the_named_file_and_folder_are_used(text, tool, args):
    assert (_plan(text)[0].tool_name, _plan(text)[0].input_variables) == (tool, args)


def test_an_email_that_must_not_open_gmail_stays_on_the_clipboard():
    step = _plan("write an email to rahul, do not open gmail")[0]
    assert step.input_variables["channel"] == "clipboard" and not step.input_variables["open_client"]


def test_times_that_were_dropped_or_taken_back(monkeypatch):
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 10, 0))

    def ask(text):
        return reminder_time.resolve(reminder_time.parse_reminder(text))
    assert ask("remind me to read chapter 5. 10 pm").when == datetime(2027, 1, 1, 22, 0)
    assert ask("remind me at 5 pm and 7 pm to take pills").question
    assert not ask("remind me at 5 pm to call mom, never mind").when
    for text in ("exam on 5 jan, remind me on 4 jan at 8 pm", "remind me to call mom at 5 pm and remind me to buy milk tomorrow",
                 "remind me tomorrow morning 7 to 8 for walk", "remind me from 5 jan to 10 jan at 9 am", "remind me at 9 pm to pay bill due on 10th",
                 "remind me every monday and also on 5 jan at 6 pm", "remind me at 9 am and at night for tablet", "remind me sunday after this one at 8 am",
                 "remind me to check oven in 10 mins and call mom tomorrow", "set 5 min timer for maggi, 10 min timer for egg",
                 "remind me at 6 pm wait no", "remind me at 6 pm, scratch that"):
        assert ask(text).question, text
    for text in ("remind me at 8 pm to study, i have an exam tomorrow", "remind me to study at 7 pm because exam is on monday",
                 "i have a test tomorrow, remind me at 8 pm to study", "remind me to fill the form at 5 pm, last date is 10 jan"):
        parsed = reminder_time.parse_reminder(text)  # the day may be the exam's: asked, and "today" completes it
        assert ask(text).question and reminder_time.resolve(reminder_time.parse_answer(parsed, "today")).when.day == 1, text
    assert ask("remind me every day at 8 pm to study, exam is on monday").when == datetime(2027, 1, 1, 20, 0)
    alarm = reminder_time.parse_reminder("set an alarm for 6")
    assert reminder_time.resolve(reminder_time.parse_answer(alarm, "the morning one")).when == datetime(2027, 1, 2, 6, 0)
    for text, when in (("remind me at 6 pm to pay rent so i don't forget it", (1, 18, 0)), ("remind me on monday at 10 am to call jio and cancel it", (4, 10, 0)),
                       ("remind me 5 tarikh ko 10 am to pay emi", (5, 10, 0)), ("wake me up at 6 am, i have an exam tomorrow", (2, 6, 0)),
                       ("remind me tomorrow at 5 pm because i have a class", (2, 17, 0)), ("remind me at 10 to 6 to call", (1, 17, 50)),
                       ("remind me on 4 jan at 8 pm to pay the fee by 5 jan", (4, 20, 0))):
        assert ask(text).when == datetime(2027, 1, *when), text
    tomorrow = reminder_time.parse_reminder("remind me tomorrow at midnight to call")
    assert reminder_time.resolve(reminder_time.parse_answer(tomorrow, "start of the day")).when == datetime(2027, 1, 2, 0, 0)
    assert reminder_time.parse_answer(tomorrow, "start of sunday") is None  # another day: not ours to guess
    midnight = reminder_time.parse_answer(reminder_time.parse_reminder("remind me to lock the door"), "at midnight")
    assert reminder_time.resolve(midnight).question or reminder_time.resolve(midnight).when == datetime(2027, 1, 2, 0, 0)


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
    everyday_tools.compose_and_launch_message("+44 (0) 7911 123456", body="hi there", channel="whatsapp", open_client=True)
    assert opened[2] == "https://wa.me/447911123456?text=hi%20there"


def _wttr_day(low, high, rain):
    return {"mintempC": low, "maxtempC": high, "hourly": [{"chanceofrain": "0"}, {"chanceofrain": rain}]}


def test_weather_includes_rain_and_tomorrow(monkeypatch):
    data = {"current_condition": [{"weatherDesc": [{"value": "Sunny "}], "temp_C": "24", "FeelsLikeC": "25"}],
            "nearest_area": [{"areaName": [{"value": "Anand"}]}],
            "weather": [_wttr_day("14", "27", "5"), _wttr_day("15", "28", "70"), _wttr_day("15", "29", "10")]}
    reply = SimpleNamespace(raise_for_status=lambda: None, json=lambda: data, text="Anand: Sunny")
    monkeypatch.setattr(web_tools, "_get_session", lambda: SimpleNamespace(get=lambda url, **k: reply))
    monkeypatch.setattr(web_tools, "_saved_city", lambda: "")  # another test may have saved one
    assert web_tools.get_weather("") == (
        "The current weather in Anand: Sunny, 24°C, feels like 25°C\nToday: 14 to 27°C, chance of rain 5%\n"
        "Tomorrow: 15 to 28°C, chance of rain 70%\nDay after tomorrow: 15 to 29°C, chance of rain 10%")
    data.clear()  # unexpected answer: still the weather now
    assert web_tools.get_weather("") == "The current weather in Anand: Sunny"


def test_rain_that_is_over_is_not_announced_and_the_saved_city_counts(monkeypatch, tmp_path):
    from core import paths
    day = {"mintempC": "20", "maxtempC": "30", "hourly": [{"time": "600", "chanceofrain": "90"}, {"time": "1800", "chanceofrain": "10"}]}
    data = {"current_condition": [{"weatherDesc": [{"value": "Clear"}], "temp_C": "24", "FeelsLikeC": "25", "localObsDateTime": "2027-01-01 07:15 PM"}],
            "weather": [day, day, day]}
    prefs = tmp_path / "prefs.json"
    prefs.write_text('{"preferred_city": "Surat"}', encoding="utf-8")
    monkeypatch.setattr(paths, "user_preferences_file", lambda: prefs)
    asked = []
    monkeypatch.setattr(web_tools, "_get_session", lambda: SimpleNamespace(get=lambda url, **k: asked.append(url) or SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: data)))
    lines = web_tools.get_weather("").splitlines()
    assert "wttr.in/Surat?" in asked[0] and lines[0].startswith("The current weather in Surat")
    assert lines[1].endswith("rain 10%") and lines[2].endswith("rain 90%")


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
    ([], "kal subah saat baje utha dena", True), ([], "kaale savare 7 vage", True), ([], "kl mrng 5 bje", True), ([], "parso 21:00 baje", True), ([], "nudge me tomorrow morning", False), ([], "buy 3 apples kal", False),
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


@pytest.mark.parametrize("whens,reply,corrected", [
    (["aaj shaam ko paune 7 baje"], "6:45 PM par yaad dila deta hoon!", True),     # seen from the real AI
    (["aaj shaam ko paune 7 baje", "today at 6:45 pm"], "6:45 PM par yaad dila deta hoon!", False),  # corrected itself
    (["aaj shaam ko paune 7 baje"], "Kitne baje?", False), ([], "Hello!", False),
])
@pytest.mark.parametrize("stream", [False, True])
def test_a_promise_without_a_reminder_is_corrected(monkeypatch, whens, reply, corrected, stream):
    from core.brain.reasoning_engine import ReasoningEngine
    monkeypatch.setattr(everyday_tools, "_load_reminders", lambda: [])
    monkeypatch.setattr(everyday_tools, "_save_reminders", lambda r: None)
    monkeypatch.setattr(everyday_tools, "_schedule", lambda *a: None)
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 12, 47))
    results = []
    engine = ReasoningEngine(api_key="")
    engine._client = SimpleNamespace()

    def ai(_):
        results.extend(everyday_tools.create_reminder_or_timer("doodh", when=w) for w in whens)
        return SimpleNamespace(text=reply)

    engine._session_chats["default:default"] = SimpleNamespace(send_message=ai, send_message_stream=lambda m: [ai(m)])
    text = "aaj shaam ko paune 7 baje doodh lene jana hai yaad dila dena"
    out = "".join(engine.stream_message(text, "")) if stream else engine.send_message(text)
    assert out.startswith(reply) and ("No reminder is set yet" in out) == corrected
    assert "`when`" not in out
    assert not results or results[0]["next_step"] == "Call this tool again with the right time."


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
    ("kal 6:15 baje", "tomorrow at 6:15 am", "Is that 6:15 in the morning"), ("15 march ko 6 baje", "15 march at 6 pm", "Is that 6:00 in the morning"),
    ("i am busy, kal 6 baje", "tomorrow at 6 pm", "Is that 6:00 in the morning"), ("mon 6 baje gym", "monday at 6 pm", "Is that 6:00 in the morning"),
    ("bill 1500 rs, kal 6 baje", "tomorrow at 6 pm", "Is that 6:00 in the morning"), ("kal 6 baje", "", "Put the user's own time words"),
    ("remind me to buy 3 apples", "today at 6 pm", "When should I"), ("remind me 2 call mom", "today at 5 pm", "When should I"),
    ("agle hafte dawai lani hai", "in 7 days at 10 am", "When should I"), ("agle hafte dawai lani hai", "in 7 days", "When should I"),
    ("2 din baad subah 10 baje", "in 2 days at 10 am", None), ("2 hafte baad", "in 2 weeks", None),
    ("kal 09:00 pe meeting", "tomorrow at 9 am", None), ("kal 0700 hrs", "tomorrow at 7 am", None), ("wake me tomorrow at seven", "tomorrow at 7 am", None),
    ("paune saat baje aaj", "today at 6:45 pm", None), ("કાલે સવારે સાત વાગ્યે", "tomorrow at 7 am", None),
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
        got = everyday_tools.create_reminder_or_timer("x", when=when, trigger_in_seconds=0 if when else 62000)
    finally:
        reminder_time.user_words.reset(token)
    assert got.get("error", "").startswith(question) if question else got["success"], got


def test_a_shortened_tool_name_gets_a_hint_and_runs_nothing():
    from core.brain.tool_router import ToolRouter
    router = ToolRouter()
    router.register_callable(everyday_tools.manage_personal_notes_and_todos, category="everyday")
    result = router.execute_tool("manage_personal_todos", {"action": "delete", "content": "x"}, interactive=False)
    assert not result.success and "Did you mean 'manage_personal_notes_and_todos'" in result.error


@pytest.mark.parametrize("text,sets", [
    ("remind me at 18:30 hrs to call mom", ("call mom", 18, 30)), ("remind me at 1:30 pm to eat", ("eat", 13, 30)),
    ("remind me at 5 pm to invite people, actually 3 friends", ("invite people, actually 3 friends", 17, 0)),
    ("remind me at 5 pm to play kal ho na ho", ("play kal ho na ho", 17, 0)), ("don't forget to remind me at 5 pm to call mom", ("call mom", 17, 0)),
    ("remind me to take medicine at 8 in the morning and 8 at night", None), ("remind me at 6 and 7", None), ("set an alarm for 6 and 7 am", None),
    ("remind me every day at 8 in the morning and 8 in the evening", None), ("set a 5 minute timer and a 10 minute timer", None),
    ("remind me in 10 minutes and 20 minutes", None), ("remind me in 1 hour wait 2 hours", None), ("remind me at 5:3 pm", None),
    ("remind me tomorrow at midnight", None), ("remind me at 5;30 pm to eat", ("eat", 17, 30)), ("remind me at 6 make it 7 to eat", ("eat", 19, 0)),
    ("remind me at 5 to buy milk and 6 eggs", ("buy milk and 6 eggs", 17, 0)), ("remind me in 1 hour and 30 minutes to go", ("go", 14, 17)),
    ("remind me at 6 pm to call mom, actually 1 hour earlier", None), ("remind me at 5 pm kal to call nani", None),
    ("kal exam tha, remind me at 5 pm to rest", None),
])
def test_a_time_is_read_whole_or_asked(monkeypatch, text, sets):
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 12, 47))
    parsed = reminder_time.parse_reminder(text)
    schedule = reminder_time.resolve(parsed)
    assert bool(schedule.question) == (sets is None)
    assert sets is None or (parsed.title, schedule.when.hour, schedule.when.minute) == sets


@pytest.mark.parametrize("answer,hour", [("subah", 7), ("shaam ko", 19), ("kal subah 8 baje", 8)])
def test_hinglish_answer_to_the_apps_own_question(monkeypatch, answer, hour):
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 12, 47))
    orchestrator = AssistantOrchestrator(brain=None)
    assert orchestrator._create_plan("remind me to call nani tomorrow at 7", "chat")[0].tool_name is None
    step = orchestrator._create_plan(answer, "chat")[0]
    assert step.input_variables["title"] == "call nani" and f"2027-01-02 {hour:02}:00" in step.input_variables["when"]


def test_an_answer_only_the_ai_can_read_keeps_its_question():
    orchestrator = AssistantOrchestrator(brain=None)
    orchestrator._create_plan("remind me to call nani tomorrow at 7", "chat")
    try:
        sent = orchestrator._with_open_question("subah wala")
        assert "call nani tomorrow at 7" in sent and sent.endswith("subah wala")
        assert reminder_time.earlier_words.get() == "remind me to call nani tomorrow at 7"
        # It stays open for a real answer, but a bare number may belong to what was said in between.
        assert orchestrator._create_plan("6", "chat")[0].tool_name is None
        assert orchestrator._create_plan("at 6 pm", "chat")[0].input_variables["title"] == "call nani"
        reminder_time.count_reminder_set()  # the AI set it
        assert orchestrator._with_open_question("thanks") == "thanks" and not reminder_time.earlier_words.get()
    finally:
        reminder_time.earlier_words.set("")


@pytest.mark.parametrize("way", ["send", "stream", "groq"])
def test_nothing_is_done_twice_when_the_ai_stops_halfway(monkeypatch, way):
    from core.brain.llm_providers import ProviderError
    from core.brain.reasoning_engine import ReasoningEngine
    from core.brain.tool_router import ToolRouter
    saved = []
    monkeypatch.setattr(everyday_tools, "_load_reminders", lambda: [])
    monkeypatch.setattr(everyday_tools, "_save_reminders", lambda r: saved.extend(r))
    monkeypatch.setattr(everyday_tools, "_schedule", lambda *a: None)
    monkeypatch.setattr("time.sleep", lambda s: None)
    router = ToolRouter()
    router.register_callable(everyday_tools.create_reminder_or_timer, category="everyday")
    act = router.get_all_callables()[0]
    engine = ReasoningEngine(api_key="")
    engine.groq_key = engine.openai_key = engine.ollama_host = None
    engine._tools = [act]

    def acts_then_fails(_):
        act(title="call mom", when="tomorrow at 6 pm")
        raise RuntimeError("503 UNAVAILABLE high demand")

    def streams_then_fails(_):
        acts_then_fails(_)
        yield

    if way == "groq":
        call = SimpleNamespace(id="1", function=SimpleNamespace(name="create_reminder_or_timer", arguments='{"title": "call mom", "when": "tomorrow at 6 pm"}'))

        def create(**kwargs):
            if saved:
                raise ProviderError("groq", "400", "400 tool_use_failed")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[call]), finish_reason="tool_calls")])

        engine.groq_key = "x"
        monkeypatch.setattr("core.brain.reasoning_engine.OpenAICompatibleClient", lambda *a, **k: SimpleNamespace(
            provider="groq", chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    else:
        engine._client = SimpleNamespace(chats=SimpleNamespace(create=lambda **k: SimpleNamespace(send_message=acts_then_fails)))
        engine._session_chats["default:default"] = SimpleNamespace(send_message=acts_then_fails, send_message_stream=streams_then_fails)
    said = "remind me to call mom tomorrow at 6 pm"
    reply = "".join(engine.stream_message(said, "sys")) if way == "stream" else engine.send_message(said)
    assert len(saved) == 1 and "call mom: tomorrow at 6:00 PM" in reply


def test_opening_a_website_counts_as_done(monkeypatch):
    from core.brain.tool_router import ToolRouter
    router = ToolRouter()
    router.register_callable(automation_tools.open_application, category="automation")
    monkeypatch.setattr("webbrowser.open", lambda url: True)
    assert router.execute_tool("open_application", {"app_name": "youtube"}, interactive=False).success


def test_ai_planner_leaves_reminders_to_the_chat(monkeypatch):
    """The planner can't ask "when?", so its made-up time must not be saved."""
    plan = '[{"step_id": "step_1", "description": "r", "tool_name": "create_reminder_or_timer", "input_variables": {"title": "x", "when": "tomorrow at 9 am"}}]'
    orchestrator = AssistantOrchestrator(brain=None, reasoning_engine=SimpleNamespace(generate_text=lambda *a, **k: plan))
    assert all(s.tool_name != "create_reminder_or_timer" for s in orchestrator._create_plan("mummy ko call karna yaad dilana, then batana", "task") or [])


def test_ai_is_told_that_a_todo_does_not_ring(monkeypatch):
    monkeypatch.setattr(everyday_tools, "_load_todos", lambda: [])
    monkeypatch.setattr(everyday_tools, "_save_todos", lambda items: None)
    def add():
        return everyday_tools.manage_personal_notes_and_todos("add", content="buy milk")["message"]
    assert "ring" not in add()
    token = reminder_time.user_words.set("milk lana hai yaad dila dena")
    try:
        assert "will NOT ring" in add()
    finally:
        reminder_time.user_words.reset(token)


@pytest.mark.parametrize("text,args", [
    ("i finished the gym, mark gym as done", {"action": "complete", "item_id": "gym"}), ("mark task pay fees complete", {"action": "complete", "item_id": "pay fees"}),
    ("copy hello world to clipboard", {"action": "write", "content": "hello world"}),
    ("whats the weather tomorrow in delhi", {"location": "delhi"}), ("weather in anand, gujarat", {"location": "anand, gujarat"}),
    ("surat ka weather", {"location": "surat"}), ("weather for tomorrow", {"location": ""}),
])
def test_the_right_words_reach_the_tool(text, args):
    assert args.items() <= _plan(text)[0].input_variables.items()


def test_only_the_todo_that_is_meant_is_completed_or_deleted(monkeypatch):
    items = [{"item_id": f"todo_{i}", "title": t, "content": t, "status": "pending", "category": "todo"}
             for i, t in enumerate(["pay electricity bill", "gym", "pay phone bill", "buy 2 pens", "apply for job"])]
    monkeypatch.setattr(everyday_tools, "_load_todos", lambda: items)
    monkeypatch.setattr(everyday_tools, "_save_todos", lambda i: None)
    manage = everyday_tools.manage_personal_notes_and_todos
    assert not manage("complete", item_id="i")["success"]
    assert "Which one" in manage("delete", item_id="bill")["error"] and len(items) == 5
    assert not manage("complete", item_id="2")["success"] and not manage("delete", item_id="app")["success"]
    assert manage("complete", item_id="gym")["success"] and [i["status"] for i in items] == ["pending", "completed", "pending", "pending", "pending"]
    assert manage("delete", item_id="phone bill")["success"] and [i["title"] for i in items] == ["pay electricity bill", "gym", "buy 2 pens", "apply for job"]


def test_an_answer_never_completes_an_older_question():
    orchestrator = AssistantOrchestrator(brain=None)
    orchestrator._create_plan("remind me to call nani", "chat")
    orchestrator._create_plan("remind me every month to pay rent", "chat")
    assert orchestrator._create_plan("9 am", "chat")[0].tool_name is None
    # Two questions in a row: the AI still hears what it is about.
    orchestrator._create_plan("remind me to call nani", "chat")
    orchestrator._create_plan("kal 7 baje", "chat")
    try:
        assert "call nani, kal 7 baje" in orchestrator._with_open_question("subah wala time")
    finally:
        reminder_time.earlier_words.set("")


def test_an_answer_to_the_ais_question_goes_to_the_ai(monkeypatch):
    orchestrator = AssistantOrchestrator(brain=None)
    monkeypatch.setattr(orchestrator, "_ai_ready", lambda: True)
    orchestrator._create_plan("remind me to call nani", "chat")
    orchestrator._with_open_question("book a table for dinner")  # the AI answers: "For what time?"
    assert orchestrator._create_plan("8 pm", "chat")[0].tool_name is None
    reminder_time.earlier_words.set("")


def test_a_new_sentence_can_bring_the_missing_time():
    orchestrator = AssistantOrchestrator(brain=None)
    orchestrator._create_plan("remind me to call nani", "chat")
    assert orchestrator._create_plan("remind me at 6 pm", "chat")[0].input_variables["title"] == "call nani"


@pytest.mark.parametrize("text", ["show me my todo list", "show me my todos", "open my todo list"])
def test_my_todo_list_is_no_file_search(text):
    assert _plan(text)[0].input_variables == {"action": "list", "category": "all"}


def test_half_past_midnight_tonight_and_lunch(monkeypatch):
    monkeypatch.setattr(reminder_time, "now_local", lambda: datetime(2027, 1, 1, 0, 30))
    schedule = reminder_time.resolve(reminder_time.parse_reminder("remind me tonight at 1 am"))
    assert schedule.when == datetime(2027, 1, 1, 1, 0)
    lunch = reminder_time.parse_reminder("remind me tomorrow at 12:30 to have lunch")
    assert "afternoon" in reminder_time.resolve(lunch).question
    assert reminder_time.resolve(reminder_time.parse_answer(lunch, "afternoon")).when == datetime(2027, 1, 2, 12, 30)


def _engine_with_reminders(monkeypatch):
    from core.brain.reasoning_engine import ReasoningEngine
    from core.brain.tool_router import ToolRouter
    saved = []
    monkeypatch.setattr(everyday_tools, "_load_reminders", lambda: [])
    monkeypatch.setattr(everyday_tools, "_save_reminders", lambda r: saved.extend(r))
    monkeypatch.setattr(everyday_tools, "_schedule", lambda *a: None)
    monkeypatch.setattr("time.sleep", lambda s: None)
    router = ToolRouter()
    router.register_callable(everyday_tools.create_reminder_or_timer, category="everyday")
    engine = ReasoningEngine(api_key="")
    engine.groq_key = engine.openai_key = engine.ollama_host = None
    engine._tools = router.get_all_callables()
    return engine, engine._tools[0], saved


@pytest.mark.parametrize("stream", [False, True])
def test_an_ai_that_acts_without_a_word_is_answered_for(monkeypatch, stream):
    engine, act, saved = _engine_with_reminders(monkeypatch)

    def silent(_):
        act(title="wake up", when="tomorrow at 9 am")
        return SimpleNamespace(text="")

    engine._client = SimpleNamespace(chats=None)
    engine._session_chats["default:default"] = SimpleNamespace(send_message=silent, send_message_stream=lambda m: iter([silent(m)]))
    said = "kal subah 9 baje utha dena"
    reply = "".join(engine.stream_message(said, "sys")) if stream else engine.send_message(said)
    assert len(saved) == 1 and reply == "Done: wake up: tomorrow at 9:00 AM."


def test_a_used_time_or_a_greeting_is_no_time_for_the_next_reminder(monkeypatch):
    engine, act, saved = _engine_with_reminders(monkeypatch)
    wanted = []
    engine._client = SimpleNamespace(chats=None)
    engine._session_chats["default:default"] = SimpleNamespace(send_message=lambda _: (act(title="x", when=wanted[-1]), SimpleNamespace(text="ok"))[1])
    for said, when, total in (("kal subah 9 baje utha dena", "tomorrow at 9 am", 1), ("mummy ko call karna bhi yaad dila dena", "tomorrow at 5 pm", 1),
                              ("good morning bro", "tomorrow at 7 pm", 1), ("kal 7 baje fees bharna hai yaad dila dena", "tomorrow at 7 pm", 1),
                              ("shaam ko", "tomorrow at 7 pm", 2)):
        wanted.append(when)
        engine.send_message(said)
        assert len(saved) == total, said


def test_a_refused_tool_is_not_reported_as_done(monkeypatch):
    engine, act, saved = _engine_with_reminders(monkeypatch)

    def refused_then_fails(_):
        act(title="x", when="tomorrow at 9 am")
        raise RuntimeError("503 UNAVAILABLE")

    engine._client = SimpleNamespace(chats=SimpleNamespace(create=lambda **k: SimpleNamespace(send_message=lambda m: SimpleNamespace(text="When?"))))
    engine._session_chats["default:default"] = SimpleNamespace(send_message=refused_then_fails)
    assert engine.send_message("yaad dila dena") == "When?" and not saved


def test_opening_a_folder_counts_as_done(monkeypatch):
    from core.brain.verifier import ResultVerifier
    monkeypatch.setattr("psutil.process_iter", lambda *a, **k: iter([SimpleNamespace(info={"pid": 1, "name": "explorer.exe"})]))
    for name, fine in (("downloads", True), ("file explorer", True), ("spotify", False)):
        assert ResultVerifier.verify_tool_result("open_application", {"app_name": name}, f"Launched '{name}' successfully.").verified == fine


def test_the_todo_list_of_a_new_user_and_finished_todos(tmp_path, monkeypatch):
    from core.brain.verifier import ResultVerifier
    monkeypatch.setattr("core.paths.todos_file", lambda: tmp_path / "todos.json")
    monkeypatch.setattr(everyday_tools, "PERSONAL_TODOS_FILE", tmp_path / "todos.json")
    todos = everyday_tools.manage_personal_notes_and_todos
    empty = todos(action="list")
    assert empty["message"] == "Your to-do list is empty."
    assert ResultVerifier.verify_tool_result("manage_personal_notes_and_todos", {}, empty).verified  # no file yet: still a good answer

    todos(action="add", content="buy milk")
    todos(action="add", content="call the bank")
    todos(action="complete", content="buy milk")
    assert todos(action="list")["message"] == "Your to-dos:\n- call the bank"
