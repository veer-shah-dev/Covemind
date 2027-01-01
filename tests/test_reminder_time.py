"""Reminder times in everyday wording: the right moment, or a question. Never a guess."""

from datetime import datetime

import pytest

from core import reminder_time as rt

NOW = datetime(2027, 1, 1, 12, 47)  # a Friday, just after lunch


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    monkeypatch.setattr(rt, "now_local", lambda: NOW)


EVERY_DAY = {"days": [0, 1, 2, 3, 4, 5, 6]}

UNDERSTOOD = [
    # the confirmed bugs
    ("remind me to call mom at 6", "call mom", "2027-01-01 18:00", None),
    ("remind me tomorrow at 7am to study", "study", "2027-01-02 07:00", None),
    ("remind me to take my medicine every day at 9 am", "take my medicine", "2027-01-02 09:00", EVERY_DAY),
    ("set a timer for five minutes please", "Timer", "2027-01-01 12:52", None),
    ("um hey covemind could you uh remind me in twenty minutes to check the oven", "check the oven", "2027-01-01 13:07", None),
    # relative
    ("Remind me in 10 minutes to stretch", "stretch", "2027-01-01 12:57", None),
    ("timer 10 mins", "Timer", "2027-01-01 12:57", None),
    ("10 minute timer", "Timer", "2027-01-01 12:57", None),
    ("set a 10 minute timer for pasta", "pasta", "2027-01-01 12:57", None),
    ("Set timer for 90 seconds", "Timer", "2027-01-01 12:48:30", None),
    ("remind me in an hour to call Rahul", "call Rahul", "2027-01-01 13:47", None),
    ("remind me in half an hour to leave", "leave", "2027-01-01 13:17", None),
    ("remind me in an hour and a half to leave", "leave", "2027-01-01 14:17", None),
    ("remind me in 2 and a half hours to leave", "leave", "2027-01-01 15:17", None),
    ("remind me in 1 hour 30 minutes to leave", "leave", "2027-01-01 14:17", None),
    ("remind me to drink water 20 minutes from now", "drink water", "2027-01-01 13:07", None),
    ("remind me in twenty five minutes to check the rice", "check the rice", "2027-01-01 13:12", None),
    ("remind me in 2 days to pay rent", "pay rent", "2027-01-03 12:47", None),
    ("remind me in 2 days at 5pm to pay rent", "pay rent", "2027-01-03 17:00", None),
    # clock times
    ("remind me at half past six to go", "go", "2027-01-01 18:30", None),
    ("Remind me at 5:30PM to pick up Asha from school", "pick up Asha from school", "2027-01-01 17:30", None),
    ("remind me to attend class at 915 am tomorrow", "attend class", "2027-01-02 09:15", None),
    ("remind me around 6 to leave", "leave", "2027-01-01 18:00", None),
    ("start a 25 minute study timer", "Timer", "2027-01-01 13:12", None),
    ("remind me at quarter to seven to go", "go", "2027-01-01 18:45", None),
    ("remind me at five thirty to go", "go", "2027-01-01 17:30", None),
    ("remind me at 9:30 p.m. to sleep", "sleep", "2027-01-01 21:30", None),
    ("remind me at 9.30 pm to sleep", "sleep", "2027-01-01 21:30", None),
    ("remind me at 18:30 to eat", "eat", "2027-01-01 18:30", None),
    ("remind me at 6 o'clock to eat", "eat", "2027-01-01 18:00", None),
    ("remind me at 9 in the morning to run", "run", "2027-01-02 09:00", None),
    ("remind me tonight at 9 to lock the door", "lock the door", "2027-01-01 21:00", None),
    ("remind me at 1 am tonight to check the server", "check the server", "2027-01-02 01:00", None),
    ("remind me at midnight to wish Priya", "wish Priya", "2027-01-02 00:00", None),
    ("remind me at noon tomorrow to eat", "eat", "2027-01-02 12:00", None),
    ("remind me at 9am to run", "run", "2027-01-02 09:00", None),
    # days and dates
    ("dont let me forget the meeting at 4pm", "the meeting", "2027-01-01 16:00", None),
    ("can you wake me up at 7 tomorrow", "Wake up", "2027-01-02 07:00", None),
    ("remind me tomorrow evening at 7 to call dad", "call dad", "2027-01-02 19:00", None),
    ("remind me day after tomorrow at 10 am to submit the form", "submit the form", "2027-01-03 10:00", None),
    ("remind me on monday at 5pm to call the bank", "call the bank", "2027-01-04 17:00", None),
    ("remind me on friday at 11 am to go", "go", "2027-01-08 11:00", None),
    ("remind me on 15 march at 5 pm to file taxes", "file taxes", "2027-03-15 17:00", None),
    ("remind me on March 15th at 5 pm to file taxes", "file taxes", "2027-03-15 17:00", None),
    ("remind me on the 20th at 8 am to pay fees", "pay fees", "2027-01-20 08:00", None),
    ("i need to pay the electricity bill on friday at 6 pm, remind me", "pay the electricity bill", "2027-01-01 18:00", None),
    # a time inside the task is not the reminder time
    ("remind me at 5pm to join the 6pm call", "join the 6pm call", "2027-01-01 17:00", None),
    ("remind me to read chapter 5 at 6 pm", "read chapter 5", "2027-01-01 18:00", None),
    ("remind me to buy 3 tickets for 5 people at 6pm", "buy 3 tickets for 5 people", "2027-01-01 18:00", None),
    ("remind me to send my daily report at 5pm", "send my daily report", "2027-01-01 17:00", None),
    # repeats
    ("remind me every morning at 8 to take vitamins", "take vitamins", "2027-01-02 08:00", EVERY_DAY),
    ("remind me to sleep every night at 11", "sleep", "2027-01-01 23:00", EVERY_DAY),
    ("set a daily reminder at 9pm to journal", "journal", "2027-01-01 21:00", EVERY_DAY),
    ("remind me every weekday at 8:30 am to leave", "leave", "2027-01-04 08:30", {"days": [0, 1, 2, 3, 4]}),
    ("remind me every monday and thursday at 6 pm to go to the gym", "go to the gym", "2027-01-04 18:00", {"days": [0, 3]}),
    ("remind me on sundays at 10 am to call grandma", "call grandma", "2027-01-03 10:00", {"days": [6]}),
    ("remind me every week on friday at 5 pm to back up my files", "back up my files", "2027-01-01 17:00", {"days": [4]}),
    ("remind me every 30 minutes to stand up", "stand up", "2027-01-01 13:17", {"seconds": 1800}),
    ("remind me every hour to drink water", "drink water", "2027-01-01 13:47", {"seconds": 3600}),
    ("remind me every half an hour to blink", "blink", "2027-01-01 13:17", {"seconds": 1800}),
    ("remind me every day at 9 am starting monday to exercise", "exercise", "2027-01-04 09:00", EVERY_DAY),
]


@pytest.mark.parametrize("text,title,when,repeat", UNDERSTOOD, ids=[c[0] for c in UNDERSTOOD])
def test_understood(text, title, when, repeat):
    parsed = rt.parse_reminder(text)
    assert parsed, "not recognised as a reminder"
    got = rt.resolve(parsed)
    assert got.question is None
    assert got.when == datetime.fromisoformat(when)
    assert got.repeat == repeat
    assert parsed.title == title
    # The tool's `when` text must mean exactly the same thing.
    again = rt.read_when(rt.to_when_text(got))
    assert again.repeat == got.repeat
    if got.when.second == 0:
        assert again.when == got.when


ASKS = [
    ("set an alarm for half past six", "6:30 in the morning or 6:30 in the evening"),
    ("wake me up at 6", "6:00 in the morning or 6:00 in the evening"),
    ("reminder: submit assignment by friday 5pm", "When should I remind you"),
    ("remind me later to call", "When should I remind you"),
    ("remind me by 6pm to leave", "When should I remind you"),
    ("remind me in 99999999999 days to rest", "When should I remind you"),
    ("remind me to take my medicine every day at nine", "9:00 in the morning or 9:00 at night"),
    ("remind me tomorrow at 7 to study", "in the morning or"),
    ("remind me at 12 to eat", "12 noon or 12 midnight"),
    ("remind me to buy milk", "When should I remind you"),
    ("remind me tomorrow to buy milk", "What time"),
    ("remind me tomorrow morning to buy milk", "What time in the morning"),
    ("i need to pay the electricity bill on friday, remind me", "What time on Friday 1 January"),
    ("remind me to submit the form by 5pm", "When should I remind you"),
    ("remind me 10 minutes before the meeting", "When should I remind you"),
    ("remind me at 9am and 9pm to take medicine", "one time per reminder"),
    ("remind me next monday at 5 pm to call", "Monday 4 January or Monday 11 January"),
    ("remind me next week to call", "Which day"),
    ("remind me on 5/3 at 6 pm to call", "month's name"),
    ("remind me on 31 february at 6 pm to call", "doesn't exist"),
    ("remind me today at 9 am to call", "already passed"),
    ("remind me every month to pay rent", "haven't set anything"),
    ("remind me every 2 days at 9 am to water plants", "haven't set anything"),
    ("remind me every day at 9 am for 5 days to take antibiotics", "end date"),
    ("remind me every 2 hours from 9 am to drink water", "haven't set anything"),
    ("remind me every week at 9 am to clean", "Which day of the week"),
    ("set a timer", "How long"),
    ("set an alarm", "When should I remind you"),
]


@pytest.mark.parametrize("text,question", ASKS, ids=[c[0] for c in ASKS])
def test_asks_instead_of_guessing(text, question):
    got = rt.resolve(rt.parse_reminder(text))
    assert got.when is None
    assert question in (got.question or "")


@pytest.mark.parametrize("text", [
    "remind me why we use recursion", "Remind me what we talked about yesterday", "remind me what we said at 5pm",
    "how do i set a reminder at 5pm", "explain how to set a timer in javascript", "what is a timer",
    "why didn't you remind me at 6", "don't remind me at 6", "stop reminding me every day", "cancel my 6pm reminder",
    "show my reminders", "list my timers", "write a poem about the rain", "write code for a timer in python",
    "remind me about our last chat", "start a story about an alarm clock", "call mom at 6",
])
def test_not_a_new_reminder(text):
    assert rt.parse_reminder(text) is None


@pytest.mark.parametrize("request_text,answers,when,repeat", [
    ("remind me to take my medicine every day at nine", ["morning"], "2027-01-02 09:00", EVERY_DAY),
    ("remind me to take my medicine every day at nine", ["in the morning please"], "2027-01-02 09:00", EVERY_DAY),
    ("remind me to take my medicine every day at nine", ["at night"], "2027-01-01 21:00", EVERY_DAY),
    ("remind me to take my medicine every day at nine", ["9 pm"], "2027-01-01 21:00", EVERY_DAY),
    ("remind me to buy milk", ["6"], "2027-01-01 18:00", None),
    ("remind me to buy milk", ["in 20 minutes"], "2027-01-01 13:07", None),
    ("remind me to buy milk", ["tomorrow", "7", "morning"], "2027-01-02 07:00", None),
    ("remind me tomorrow morning to buy milk", ["nine"], "2027-01-02 09:00", None),
    ("remind me next monday at 5 pm to call", ["11 january"], "2027-01-11 17:00", None),
    ("remind me at 12 to eat", ["midnight"], "2027-01-02 00:00", None),
    ("set a timer", ["10 minutes"], "2027-01-01 12:57", None),
    ("remind me at 9am and 9pm to take medicine", ["9pm"], "2027-01-01 21:00", None),
])
def test_short_answers_complete_the_reminder(request_text, answers, when, repeat):
    parsed = rt.parse_reminder(request_text)
    for answer in answers:
        assert rt.resolve(parsed).question
        parsed = rt.parse_answer(parsed, answer)
        assert parsed, f"{answer!r} was not accepted"
    got = rt.resolve(parsed)
    assert (got.question, got.when, got.repeat) == (None, datetime.fromisoformat(when), repeat)


@pytest.mark.parametrize("text", ["what's the weather", "open notepad", "tell me a joke about the morning", "thanks"])
def test_other_messages_are_not_answers(text):
    assert rt.parse_answer(rt.parse_reminder("remind me to buy milk"), text) is None


def test_next_repeat_skips_what_was_missed():
    last = datetime(2026, 12, 28, 9, 0)  # PC was off since Monday
    assert rt.next_repeat({"days": [0, 1, 2, 3, 4, 5, 6]}, last, NOW) == datetime(2027, 1, 2, 9, 0)
    assert rt.next_repeat({"days": [0]}, last, NOW) == datetime(2027, 1, 4, 9, 0)
    assert rt.next_repeat({"seconds": 3600}, datetime(2027, 1, 1, 9, 0), NOW) == datetime(2027, 1, 1, 13, 0)


def test_read_when_rejects_the_past_and_nonsense():
    assert "already passed" in rt.read_when("2026-12-31T18:00").question
    assert rt.read_when("after sunset").question
    assert rt.read_when("").question


def test_describe():
    assert rt.describe(datetime(2027, 1, 1, 18, 0)) == "today at 6:00 PM"
    assert rt.describe(datetime(2027, 1, 2, 9, 0), EVERY_DAY) == "every day at 9:00 AM, starting tomorrow"
    assert rt.describe(datetime(2027, 1, 4, 17, 0)) == "on Monday 4 January at 5:00 PM"
