"""Regressions for problems found by testing JARVIS live with real providers (Nov 2026)."""

from unittest.mock import patch


def test_delete_request_uses_the_real_path_not_filler_words():
    from core.brain.assistant_orchestrator import AssistantOrchestrator
    plan = AssistantOrchestrator()._create_plan(r"Delete the file C:\temp\old_report.txt", "chat")
    assert plan[0].tool_name == "safe_delete_file"
    assert plan[0].input_variables["path"] == r"C:\temp\old_report.txt"


def test_british_spelling_and_personal_facts_are_remembered():
    from core.brain.memory_policy import MemoryPolicy, MemoryTier
    for text in ("My favourite colour is teal.", "My name is Sam", "I'm allergic to peanuts", "I live in Pune"):
        tier, _ = MemoryPolicy.classify_interaction(text)
        assert tier in (MemoryTier.USER_PREFERENCE, MemoryTier.LONG_TERM_KNOWLEDGE), text


def test_web_search_falls_back_and_never_invites_guessing():
    from tools import web_tools

    class NoResults:
        def text(self, *a, **k):
            raise Exception("No results found.")

        def news(self, *a, **k):
            return []

    with patch.object(web_tools, "DDGS", NoResults):
        out = web_tools.web_search("anything")
    assert "unavailable" in out and "do not answer from memory" in out

    class NewsOnly(NoResults):
        def news(self, *a, **k):
            return [{"title": "Headline", "url": "https://example.com/a", "body": "Story"}]

    with patch.object(web_tools, "DDGS", NewsOnly):
        out = web_tools.web_search("ai news")
    assert "Headline" in out


def test_provider_failure_message_names_the_real_cause():
    from core.brain.reasoning_engine import ReasoningEngine
    engine = ReasoningEngine(api_key="")
    engine.groq_key = engine.openai_key = engine.ollama_host = None
    said = engine._fallback_generate("hi")
    assert "is not set up" in said and "Nothing was changed" in said

    engine.groq_key = "g"
    engine._breakers["groq"].record_failure("rate_limit")
    assert "busy" in engine._fallback_generate("hi")


def test_reminder_reports_local_clock_time():
    from tools.everyday_tools import create_reminder_or_timer, list_and_manage_reminders
    res = create_reminder_or_timer(title="stretch", trigger_in_seconds=600)
    try:
        assert res["trigger_time_local"].endswith(("AM", "PM"))
    finally:
        list_and_manage_reminders(action="cancel", reminder_id=res["reminder_id"])
