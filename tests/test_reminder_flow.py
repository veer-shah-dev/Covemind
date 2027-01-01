"""Reminders end to end: the conversation, what is stored, and what rings. Only the clock's answers are checked, no AI."""

import asyncio
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from core import reminder_time
from core.brain.assistant_orchestrator import AssistantOrchestrator
from core.brain.task_model import AssistantTask, ExecutionContext, TaskStatus, current_execution_context
from core.brain.tool_router import ToolRouter
from tools import everyday_tools as et


@pytest.fixture
def rang(tmp_path, monkeypatch):
    """Isolated reminder store; returns the notifications shown."""
    shown = []
    monkeypatch.setattr(et, "REMINDERS_FILE", tmp_path / "reminders.json")
    monkeypatch.setattr("core.os_adapter.show_notification", lambda title, message, **kw: shown.append((title, message)))
    yield shown
    with et._reminders_lock:
        for timer in et._active_timer_threads.values():
            timer.cancel()
        et._active_timer_threads.clear()


@pytest.fixture
def assistant(rang):
    router = ToolRouter()
    router.register_callable(et.create_reminder_or_timer, category="everyday")
    router.register_callable(et.list_and_manage_reminders, category="everyday")
    return AssistantOrchestrator(tool_router=router)


def _stream(assistant, text, session):
    async def collect():
        return "".join([c async for c in assistant.process_stream(text, context=ExecutionContext(session_id=session))])
    return asyncio.run(collect())


def _say(assistant, text, session="s1", streamed=False):
    return _stream(assistant, text, session) if streamed else assistant.process(text, ExecutionContext(session_id=session))


def _local(record):
    return datetime.fromtimestamp(record["trigger_epoch"])


def _wait_for(condition, seconds=3.0):
    end = time.time() + seconds
    while time.time() < end and not condition():
        time.sleep(0.02)
    assert condition()


@pytest.mark.parametrize("streamed", [False, True])
def test_question_then_short_answers_set_the_right_time(assistant, streamed):
    def say(text):
        return _say(assistant, text, streamed=streamed)

    assert "When should I remind you" in say("remind me to call Mom")
    assert et._load_reminders() == []
    assert "morning or" in say("tomorrow at 7")
    assert say("in the morning") == "Okay, I'll remind you tomorrow at 7:00 AM: call Mom."
    [record] = et._load_reminders()
    tomorrow = datetime.now().date() + timedelta(days=1)
    assert _local(record) == datetime.combine(tomorrow, datetime.min.time()).replace(hour=7)
    assert assistant._pending_reminders == {}


@pytest.mark.parametrize("streamed", [False, True])
def test_question_can_be_called_off(assistant, streamed):
    _say(assistant, "remind me to call mom", streamed=streamed)
    assert _say(assistant, "never mind", streamed=streamed) == "Okay, I won't set that reminder."
    assert assistant._pending_reminders == {} and et._load_reminders() == []


def test_an_answer_only_counts_in_its_own_chat_and_while_fresh(assistant, monkeypatch):
    _say(assistant, "remind me to call mom", session="a")
    _say(assistant, "at 9 pm tomorrow", session="b")
    assert et._load_reminders() == []
    monkeypatch.setattr(assistant, "PENDING_REMINDER_SECONDS", -1)
    _say(assistant, "remind me to call mom", session="a")
    _say(assistant, "at 9 pm tomorrow", session="a")
    assert et._load_reminders() == []


def test_repeating_reminder_is_set_listed_and_described(assistant):
    reply = _say(assistant, "remind me to take my medicine every day at 9 pm")
    assert reply.startswith("Okay, I'll remind you every day at 9:00 PM, starting ") and reply.endswith(": take my medicine.")
    [record] = et._load_reminders()
    assert record["repeat"] == {"days": [0, 1, 2, 3, 4, 5, 6]} and _local(record).hour == 21
    assert "take my medicine: every day at 9:00 PM, next " in _say(assistant, "show my reminders")


def test_remembering_to_delete_a_file_does_not_delete_it(assistant):
    [step] = assistant._create_plan("remind me to delete report.txt in 2 hours", "chat")
    assert step.tool_name == "create_reminder_or_timer" and step.input_variables["title"] == "delete report.txt"


def test_second_job_is_never_dropped_silently(assistant):
    [step] = assistant._create_plan("check the weather and remind me at 6 pm to take an umbrella", "chat")
    assert step.tool_name is None  # the AI plans both


@pytest.mark.parametrize("request_, path", [
    ("Delete test_notes.txt safely.", "test_notes.txt"),
    ("delete the file named budget 2024.xlsx", "budget 2024.xlsx"),
    ("delete C:\\Users\\me\\my notes.txt", "C:\\Users\\me\\my notes.txt"),
    ("kindly delete report.txt", "report.txt"),
    ("delete the file named budget", None),  # without the ending it could be a whole folder
    ('delete "my old notes.txt"', "my old notes.txt"),
    ("delete all files in downloads", None),
    ("delete C:\\Users\\me\\v1.2 files", None),
    ("delete my notes", None),
    ("delete the second paragraph from essay.docx", None),
])
def test_delete_needs_an_exact_file_name(assistant, request_, path):
    [step] = assistant._create_plan(request_, "chat")
    if path:
        assert (step.tool_name, step.input_variables) == ("safe_delete_file", {"path": path})
    else:
        assert step.capability == "clarify" and "Which file" in step.description


def test_tool_asks_instead_of_guessing():
    for args in ({}, {"when": "every day at nine"}, {"when": "someday"}, {"when": "2001-01-01 10:00"}, {"trigger_in_seconds": -5}):
        result = et.create_reminder_or_timer(title="x", **args)
        assert result["success"] is False and result["error"].endswith("?") or "For example" in result["error"], args


def test_stop_reaches_a_running_task_even_while_a_question_is_open(assistant):
    _say(assistant, "remind me to call mom")
    ctx = ExecutionContext(session_id="s1")
    task = AssistantTask(task_id="t1", user_request="long job", session_id="s1")
    token = current_execution_context.set(ctx)
    try:
        assistant.active_task = task
        task.transition_to(TaskStatus.EXECUTING)
    finally:
        current_execution_context.reset(token)
    assert _say(assistant, "stop") == "Okay, I've stopped the active task."
    assert task.status == TaskStatus.CANCELLED
    assert assistant._pending_reminders == {}  # a later "9 pm" must not set it after all


def test_every_night_at_12_starts_tonight(rang):
    result = et.create_reminder_or_timer(title="door", when="every day at 12 at night")
    assert 0 < result["trigger_in_seconds"] <= 86400
    step = AssistantOrchestrator()._plan_reminder("remind me every night at 12 to lock the door")
    result = et.create_reminder_or_timer(**step.input_variables)
    assert 0 < result["trigger_in_seconds"] <= 86400


def test_alarm_reply_is_honest_about_sleep(assistant):
    assert "can't ring" in _say(assistant, "set an alarm for 6 am tomorrow")


def test_repeat_keeps_its_clock_time_after_changing_time_zone(rang):
    """Set at 9 PM in India, next rung in London: still 9 PM, not 3:30 PM."""
    india_9pm_seen_in_london = datetime.now().replace(hour=15, minute=30, second=0, microsecond=0) - timedelta(days=1)
    et._save_reminders([{"reminder_id": "rem_x", "title": "pills", "message": "pills", "status": "pending", "at": [21, 0],
                         "repeat": {"days": list(range(7))}, "trigger_epoch": india_9pm_seen_in_london.timestamp()}])
    et._trigger_reminder_action("rem_x", "pills", "pills")
    due = _local(et._load_reminders()[0])
    assert (due.hour, due.minute) == (21, 0) and due > datetime.now()


def test_damaged_reminder_file_is_kept_not_overwritten(rang):
    et.REMINDERS_FILE.write_text('[{"title": "exam"', encoding="utf-8")
    et.create_reminder_or_timer(title="tea", trigger_in_seconds=600)
    assert [r["title"] for r in et._load_reminders()] == ["tea"]
    assert "exam" in next(et.REMINDERS_FILE.parent.glob("*.corrupt-*")).read_text(encoding="utf-8")


def _locked(*args, **kwargs):
    raise PermissionError("held by antivirus")


def test_locked_file_never_loses_reminders(rang, monkeypatch):
    et.create_reminder_or_timer(title="exam", trigger_in_seconds=600)
    monkeypatch.setattr(et.time, "sleep", lambda s: None)
    with monkeypatch.context() as m:
        m.setattr(Path, "read_text", _locked)
        result = et.create_reminder_or_timer(title="tea", trigger_in_seconds=600)
    assert result["success"] is False and "couldn't save" in result["error"]
    assert [r["title"] for r in et._load_reminders()] == ["exam"] and len(et._active_timer_threads) == 1


@pytest.mark.parametrize("broken", ["_save_reminders", "_load_reminders"])
def test_reminder_rings_even_if_the_file_cannot_be_used(rang, monkeypatch, broken):
    rid = et.create_reminder_or_timer(title="tea", trigger_in_seconds=600)["reminder_id"]
    with monkeypatch.context() as m:
        m.setattr(et, broken, _locked)
        et._trigger_reminder_action(rid, "tea", "tea")
    assert rang == [("tea", "tea")]


def test_a_repeat_goes_on_after_its_file_was_locked(rang, monkeypatch):
    _store(repeat={"days": list(range(7))})
    with monkeypatch.context() as m:
        m.setattr(et, "_MAX_WAIT_SECONDS", 0.1)
        m.setattr(et, "_save_reminders", _locked)
        et._trigger_reminder_action("rem_x", "pills", "pills")
    _wait_for(lambda: "rem_x" in et._active_timer_threads)
    assert len(rang) == 1 and et._load_reminders()[0]["trigger_epoch"] > time.time()


def test_reminders_come_back_when_the_file_was_locked_at_startup(rang, monkeypatch):
    _store(late=-600)
    with monkeypatch.context() as m:
        m.setattr(et, "_MAX_WAIT_SECONDS", 0.1)
        m.setattr(et, "_load_reminders", _locked)
        et.restore_pending_reminders_until_done()
    _wait_for(lambda: "rem_x" in et._active_timer_threads)
    assert "rem_x" in et._active_timer_threads


def test_a_failed_cancel_keeps_the_reminder_ringing(rang, monkeypatch):
    rid = et.create_reminder_or_timer(title="tea", trigger_in_seconds=600)["reminder_id"]
    with monkeypatch.context() as m:
        m.setattr(et, "_save_reminders", _locked)
        with pytest.raises(OSError):
            et.list_and_manage_reminders("cancel", rid)
    assert rid in et._active_timer_threads


def test_one_time_reminder_rings_once(rang):
    et.create_reminder_or_timer(title="tea", trigger_in_seconds=1)
    _wait_for(lambda: rang)
    assert rang == [("tea", "tea")]
    assert et._load_reminders()[0]["status"] == "triggered" and not et._active_timer_threads


def test_window_is_told_when_a_reminder_rings(rang, monkeypatch):
    from api.ws_manager import ws_manager
    sent = []
    monkeypatch.setattr(ws_manager, "safe_broadcast", sent.append)
    et.create_reminder_or_timer(title="tea", trigger_in_seconds=1)
    _wait_for(lambda: sent)
    assert sent[0]["type"] == "reminder_triggered" and sent[0]["title"] == "tea"


def _store(**changes):
    due = time.time() - changes.pop("late", 0)
    record = {"reminder_id": "rem_x", "title": "pills", "message": "pills", "status": "pending", "trigger_epoch": due, **changes}
    et._save_reminders([record])


def test_missed_repeat_rings_once_after_restart_and_continues(rang):
    _store(late=3 * 86400 + 60, repeat={"days": list(range(7))})
    assert et.restore_pending_reminders_on_startup()["triggered_overdue_count"] == 1
    _wait_for(lambda: rang, 4)
    assert len(rang) == 1 and rang[0][1].startswith("pills (was due ")
    [record] = et._load_reminders()
    assert record["status"] == "pending" and 0 < record["trigger_epoch"] - time.time() <= 86400
    assert "rem_x" in et._active_timer_threads


def test_reminder_rings_on_time_after_the_laptop_slept(rang, monkeypatch):
    """A plain timer pauses during sleep; the real clock must decide."""
    monkeypatch.setattr(et, "_MAX_WAIT_SECONDS", 0.05)
    et.create_reminder_or_timer(title="tea", trigger_in_seconds=3600)
    time.sleep(0.15)
    assert rang == []
    real = time.time
    monkeypatch.setattr(et.time, "time", lambda: real() + 3601)
    _wait_for(lambda: rang)


def test_cancelled_reminder_never_rings(rang, monkeypatch):
    monkeypatch.setattr(et, "_MAX_WAIT_SECONDS", 0.02)
    rid = et.create_reminder_or_timer(title="tea", trigger_in_seconds=1)["reminder_id"]
    time.sleep(0.1)
    et.list_and_manage_reminders("cancel", rid)
    et._trigger_reminder_action(rid, "tea", "tea")  # a timer that fired at the very same moment
    time.sleep(1.2)
    assert rang == [] and not et._active_timer_threads


def test_ai_wording_goes_through_the_same_rules():
    result = et.create_reminder_or_timer(title="gym", when="tomorrow at 6 am")
    assert result["when_text"] == "tomorrow at 6:00 AM"
    assert result["when_text"] == reminder_time.describe(datetime.fromisoformat(result["trigger_at"]).astimezone().replace(tzinfo=None))


def test_reminder_tool_loads_on_its_own():
    """Importing it before the brain must not become a circular import."""
    subprocess.run([sys.executable, "-c", "import tools.everyday_tools"], check=True, cwd=Path(__file__).parent.parent)
