"""Reminder times in everyday wording: the right moment, or a question. Never a guess."""

import itertools
import time
from datetime import datetime, timedelta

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


WEEKDAYS = {"days": [0, 1, 2, 3, 4]}

# Found by an independent review of the first version, which set each of these at a wrong time.
UNDERSTOOD += [
    ("remind me every monday to friday at 7 am to go to gym", "go to gym", "2027-01-04 07:00", WEEKDAYS),
    ("remind me every monday-friday at 7 am to go to gym", "go to gym", "2027-01-04 07:00", WEEKDAYS),
    ("remind me daily monday to friday at 9 am to stand up", "stand up", "2027-01-04 09:00", WEEKDAYS),
    ("remind me every mon wed fri at 7 am gym", "gym", "2027-01-04 07:00", {"days": [0, 2, 4]}),
    ("remind me every day except sunday at 7 am to run", "run", "2027-01-02 07:00", {"days": [0, 1, 2, 3, 4, 5]}),
    ("remind me every day except weekends at 9 am to run", "run", "2027-01-04 09:00", WEEKDAYS),
    ("remind me every working day at 9 am to log in", "log in", "2027-01-04 09:00", WEEKDAYS),
    ("remind me once a day at 9 am to walk", "walk", "2027-01-02 09:00", EVERY_DAY),
    ("remind me every hour and a half to stretch", "stretch", "2027-01-01 14:17", {"seconds": 5400}),
    ("remind me at 7 in morning to walk", "walk", "2027-01-02 07:00", None),
    ("remind me at 7 morning to walk", "walk", "2027-01-02 07:00", None),
    ("remind me 7:30 morning to walk", "walk", "2027-01-02 07:30", None),
    ("remind me morning 7 o clock to walk", "walk", "2027-01-02 07:00", None),
    ("remind me at 7 in the early morning to walk", "walk", "2027-01-02 07:00", None),
    ("remind me at 1 in night to lock up", "lock up", "2027-01-02 01:00", None),
    ("remind me on 5th at 10 am to pay rent", "pay rent", "2027-01-05 10:00", None),
    ("remind me to pay fees on 15th at 11 am", "pay fees", "2027-01-15 11:00", None),
    ("remind me to meet sir at 2nd floor at 3 pm", "meet sir at 2nd floor", "2027-01-01 15:00", None),
    ("remind me sat at 5 pm to call", "call", "2027-01-02 17:00", None),
    ("remind me on monday 11 january at 9 am to call", "call", "2027-01-11 09:00", None),
    ("remind me tomarrow at 5 pm to call", "call", "2027-01-02 17:00", None),
    ("remind me day after tommorow at 5 pm to call", "call", "2027-01-03 17:00", None),
    ("remind me at 8 pm to check tomorrow's weather", "check tomorrow's weather", "2027-01-01 20:00", None),
    ("remind me in 1 hour and 15 to check", "check", "2027-01-01 14:02", None),
    ("remind me to study from 5 to 7 pm at 4:30 pm", "study from 5 to 7 pm", "2027-01-01 16:30", None),
    ("set an alarm for 6 tomorrow", "Alarm", "2027-01-02 06:00", None),
    ("alarm for tomorrow 6", "Alarm", "2027-01-02 06:00", None),
    ("set a reminder for 7 in the evening", "Reminder", "2027-01-01 19:00", None),
    ("set a timer of 10 minutes", "Timer", "2027-01-01 12:57", None),
    ("set a pomodoro timer for 25 minutes", "Timer", "2027-01-01 13:12", None),
    ("remind me to check in at 6 pm", "check in", "2027-01-01 18:00", None),
    ("remind me to turn the geyser on at 6 pm", "turn the geyser on", "2027-01-01 18:00", None),
    ("remind me of mom's birthday tomorrow at 9 am", "mom's birthday", "2027-01-02 09:00", None),
    ("remind me again in 10 minutes", "Reminder", "2027-01-01 12:57", None),
    ("remind me at 6 pm IST to join", "join", "2027-01-01 18:00", None),
    ("remind me every night at 12 to lock the door", "lock the door", "2027-01-02 00:00", EVERY_DAY),
]


# Second review round
UNDERSTOOD += [
    ("hey covemind, set a timer for 10 minutes", "Timer", "2027-01-01 12:57", None),
    ("ok covemind, set a reminder for 6 pm to call mom", "call mom", "2027-01-01 18:00", None),
    ("i have to give medicine to dadi at 9 pm remind me", "give medicine to dadi", "2027-01-01 21:00", None),
    ("i need to send the report at 5 pm, remind me", "send the report", "2027-01-01 17:00", None),
    ("remind me to get haircut thu 11 am", "get haircut", "2027-01-07 11:00", None),
    ("set an alarm for thu 6 am", "Alarm", "2027-01-07 06:00", None),
    ("remind me to take tablet daily at 9 pm from tomorrow", "take tablet", "2027-01-02 21:00", EVERY_DAY),
    ("remind me daily at 9 pm from 20 january to take tablet", "take tablet", "2027-01-20 21:00", EVERY_DAY),
    ("remind me on 20th of this month at 9 am to pay", "pay", "2027-01-20 09:00", None),
    ("remind me on 20 th at 9 am to pay", "pay", "2027-01-20 09:00", None),
    ("remind me in 1 hour and half to eat", "eat", "2027-01-01 14:17", None),
    ("remind me after 1 and half hour to eat", "eat", "2027-01-01 14:17", None),
    ("remind me in 1:30 hours to eat", "eat", "2027-01-01 14:17", None),
    ("remind me in an hour and fifteen to eat", "eat", "2027-01-01 14:02", None),
    ("remind me in about 20 minutes to eat", "eat", "2027-01-01 13:07", None),
    ("remind me within 20 minutes to eat", "eat", "2027-01-01 13:07", None),
    ("remind me in thirty-five minutes to eat", "eat", "2027-01-01 13:22", None),
    ("remind me in couple of hours to eat", "eat", "2027-01-01 14:47", None),
    ("remind me 3 days from today at 5 pm to call", "call", "2027-01-04 17:00", None),
    ("remind me dialy at 9 pm to take tablet", "take tablet", "2027-01-01 21:00", EVERY_DAY),
    ("remind me evry day at 9 pm to take tablet", "take tablet", "2027-01-01 21:00", EVERY_DAY),
    ("remind me tomorrow evening before dinner at 7 pm to take medicine", "before dinner to take medicine", "2027-01-02 19:00", None),
    ("remind me daily at night before sleeping at 10 pm to read", "before sleeping to read", "2027-01-01 22:00", EVERY_DAY),
    ("remind me evrey day at 9 pm to take tablet", "take tablet", "2027-01-01 21:00", EVERY_DAY),
    ("remind me every single day at 9 pm to take tablet", "take tablet", "2027-01-01 21:00", EVERY_DAY),
    ("remind me evry sunday 10am to call nani", "call nani", "2027-01-03 10:00", {"days": [6]}),
    ("remind me evey 2 hours to drink water", "drink water", "2027-01-01 14:47", {"seconds": 7200}),
    ("remind me to call Evey at 9 pm", "call Evey", "2027-01-01 21:00", None),
    ("remind me every weekday and saturday at 9 am to go", "go", "2027-01-02 09:00", {"days": [0, 1, 2, 3, 4, 5]}),
    ("remind me daily at 6 am not on sunday to run", "run", "2027-01-02 06:00", {"days": [0, 1, 2, 3, 4, 5]}),
    ("remind me today evening 5 to call plumber", "call plumber", "2027-01-01 17:00", None),
    ("remind me night 10 to switch off the motor", "switch off the motor", "2027-01-01 22:00", None),
    ("remind me every evening 5 30 to water plants", "water plants", "2027-01-01 17:30", EVERY_DAY),
    ("remind me daily 8 in morning to walk", "walk", "2027-01-02 08:00", EVERY_DAY),
    ("remind me at 7 mrng to walk", "walk", "2027-01-02 07:00", None),
    ("remind me at 1900 to eat", "eat", "2027-01-01 19:00", None),
    ("remind me at 25 past 8 pm to eat", "eat", "2027-01-01 20:25", None),
    ("remind me to watch sunday's match at 5 pm", "watch sunday's match", "2027-01-01 17:00", None),
    ("remind me to finish today's work at 5 pm", "finish today's work", "2027-01-01 17:00", None),
    ("set a laundry timer for 40 minutes", "Timer", "2027-01-01 13:27", None),
    ("set a second timer for 5 minutes", "Timer", "2027-01-01 12:52", None),
    ("remind me to call mom tomorrow about the fees at 6 pm", "call mom about the fees", "2027-01-02 18:00", None),
    ("remind me to read for 20 minutes every day at 9 pm", "read for 20 minutes", "2027-01-01 21:00", EVERY_DAY),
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
    ("remind me on the 20th and 25th at 9 am to pay", ""),
    ("remind me to submit form by 20th at 9 am", ""),
    ("remind me on fifth january at 9 am to pay", ""),
    ("remind me on january the 5th at 9 am to pay", ""),
    ("remind me on 30.4 at 9 am to pay", "month's name"),
    ("remind me on 31.01.2027 at 9 am to pay", "month's name"),
    ("remind me after 2 months at 9 am to pay", "Which day"),
    ("remind me on diwali at 9 am to call", "Which day"),
    ("remind me on my birthday at 9 am to party", "Which day"),
    ("remind me alternate fridays at 9 am to clean", "haven't set anything"),
    ("remind me every morning and evening at 7 to pray", "once for each time"),
    ("remind me every 45 mins for the next 3 hours to drink", "end date"),
    ("remind me every quarter at 9 am to file tax", "haven't set anything"),
    ("remind me to submit tomorrow homework at 8 pm", "today, or on another day"),
    ("remind me to pay monday bill at 8 pm", "today, or on another day"),
    ("remind me to watch sunday match at 5 pm", "today, or on another day"),
    ("remind me from monday to friday at 7 am to run", "every monday to friday"),
    ("remind me every other monday at 7 am to run", "haven't set anything"),
    ("remind me once a week at 7 am to run", "haven't set anything"),
    ("remind me every fortnight at 7 am to run", "haven't set anything"),
    ("remind me to take medicine 3 times a day", "once for each time"),
    ("remind me thrice a day at 9 am to take medicine", "once for each time"),
    ("remind me to take antibiotic for 5 days at 9 am", "once, or every day"),
    ("remind me every 5th at 10 am to pay rent", "haven't set anything"),
    ("remind me on 2nd saturday at 10 am to go to bank", "Which day"),
    ("remind me end of month at 10 am to pay", "Which day"),
    ("remind me next day at 5 pm to call", "Which day"),
    ("remind me on wednesdy at 5 pm to call", "not sure about the day"),
    ("remind me at 6 pm to prepare for monday meeting", "today, or on another day"),
    ("remind me at 5 pm to apply leave for 10 january", "today, or on another day"),
    ("remind me in 5 to 10 minutes to check rice", "When should I remind you"),
    ("remind me to study from 5 to 7 pm", "When should I remind you"),
    ("remind me to attend class 5-7 pm", "When should I remind you"),
    ("set a timer for 10", "10 minutes, 10 seconds or 10 hours"),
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
    ("remind me 10 minutes before the meeting", "day and time itself"),
    ("my flight is on monday at 6 am, remind me the night before at 9", "day and time itself"),
    ("train is at 8 am tomorrow, remind me an hour earlier", "day and time itself"),
    ("exam on monday, remind me a day earlier at 6 pm", "day and time itself"),
    ("remind me to pack the night before my flight on monday at 9 pm", "day and time itself"),
    ("remind me at 6 pm the day after my exam on monday", "day and time itself"),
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
    "you forgot to remind me at 6", "pause timer", "remind me about our last chat", "remind me of what we discussed", "create a simple timer app in python",
    "add to my todo list: remind me to call mom at 6 pm", "add milk to my todo list, remind me at 6 pm",
    "check the weather and set an alarm for 6 am", "check weather, remind me at 6 pm", "translate remind me at 6 pm to hindi", "start a story about an alarm clock", "call mom at 6",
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
    ("remind me next week to call", ["monday at 10 am"], "2027-01-04 10:00", None),
    ("remind me to call mom", ["monday", "10 am"], "2027-01-04 10:00", None),
    ("remind me to gym monday and friday at 7 am", ["monday"], "2027-01-04 07:00", None),
    ("remind me tomorrow to call mom", ["today at 11 pm"], "2027-01-01 23:00", None),
    ("remind me every week at 9 am to clean", ["monday"], "2027-01-04 09:00", {"days": [0]}),
    ("remind me next monday at 5 pm to call", ["monday 11 january"], "2027-01-11 17:00", None),
    ("remind me to call mom", ["next week", "monday at 10 am"], "2027-01-04 10:00", None),
    ("remind me to take my medicine every day at nine", ["pm"], "2027-01-01 21:00", EVERY_DAY),
    ("remind me tomorrow at 7 to study", ["it's am"], "2027-01-02 07:00", None),
    ("remind me to call mom", ["no, 6 pm"], "2027-01-01 18:00", None),
    ("remind me to call mom", ["6 pm thanks"], "2027-01-01 18:00", None),
    ("set a timer", ["10", "minutes"], "2027-01-01 12:57", None),
    ("set a timer", ["20", "in minutes"], "2027-01-01 13:07", None),
    ("set a timer", ["45", "minutes"], "2027-01-01 13:32", None),
    ("remind me to call mom", ["around 6"], "2027-01-01 18:00", None),
    ("remind me to call mom", ["maybe 6 pm"], "2027-01-01 18:00", None),
    ("remind me to call mom", ["6 pm ji"], "2027-01-01 18:00", None),
    ("remind me to call mom", ["1800"], "2027-01-01 18:00", None),
    ("remind me to call mom", ["the 5th", "9 am"], "2027-01-05 09:00", None),
    ("set a timer for 10", ["minutes please"], "2027-01-01 12:57", None),
    ("remind me at 6 pm to prepare for monday meeting", ["today"], "2027-01-01 18:00", None),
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
    # "Z" is usually the AI's sloppy way of writing local time; 5.5 hours off in India.
    assert rt.read_when("2027-01-02T07:00:00Z").question
    assert rt.read_when("tomorrow at 7 am whenever possible").question
    assert rt.read_when("every monday to friday at 7 am").repeat == WEEKDAYS


def test_an_unsupported_answer_says_so_instead_of_crashing():
    pending = rt.parse_reminder("remind me to call mom")
    for answer in ("every month", "on 5/1", "next week"):
        assert rt.resolve(rt.parse_answer(pending, answer)).question


def test_describe():
    assert rt.describe(datetime(2027, 1, 1, 18, 0)) == "today at 6:00 PM"
    assert rt.describe(datetime(2027, 1, 2, 9, 0), EVERY_DAY) == "every day at 9:00 AM, starting tomorrow"
    assert rt.describe(datetime(2027, 1, 4, 17, 0)) == "on Monday 4 January at 5:00 PM"


# ─── Every mix of day, time, task and word order: right, or a question; never wrong ───

_DAYS = {  # words -> dates it may mean (None = not said)
    "": None, "today": "2027-01-01", "tomorrow": "2027-01-02", "tmrw": "2027-01-02", "day after tomorrow": "2027-01-03",
    "on monday": "2027-01-04", "this sunday": "2027-01-03", "on 5th": "2027-01-05", "on 5 january": "2027-01-05",
    "every day": EVERY_DAY, "daily": EVERY_DAY, "every monday": {"days": [0]}, "every weekday": WEEKDAYS,
    "every monday to friday": WEEKDAYS, "on weekends": {"days": [5, 6]}, "every tue and thu": {"days": [1, 3]},
    "every day except sunday": {"days": [0, 1, 2, 3, 4, 5]},
}
_TIMES = {  # words -> hour it must be (None = must ask unless only one is still to come today)
    "at 7 am": (7, 0), "at 7am": (7, 0), "at 7 a.m.": (7, 0), "7:30 pm": (19, 30), "at 7 in the morning": (7, 0),
    "at 7 in morning": (7, 0), "at 9 at night": (21, 0), "at 18:15": (18, 15), "at noon": (12, 0), "at seven pm": (19, 0),
    "at half past 6 pm": (18, 30), "at 615 pm": (18, 15), "at 7": None, "at 7 o'clock": None,
}
_TASKS = ["call mom", "buy 2 kg rice", "watch the friday movie", "log in", "say good morning to sir", "finish chapter 3", "read for 20 minutes"]


def test_every_mix_is_right_or_asked():
    wrong, asked, total = [], 0, 0
    for (day, date_), (clock, hm), task in itertools.product(_DAYS.items(), _TIMES.items(), _TASKS):
        for text in (f"remind me {day} {clock} to {task}", f"remind me {clock} {day} to {task}",
                     f"remind me to {task} {day} {clock}", f"please remind me to {task} {clock} {day}"):
            total += 1
            got = rt.resolve(rt.parse_reminder(text))
            if got.question:
                asked += 1
                if hm and not (day == "today" and hm[0] <= 12):  # clear requests must not be questioned
                    wrong.append((text, got.question))
                continue
            if hm is None and not (day in ("", "today") and got.when == NOW.replace(hour=19, minute=0)):
                wrong.append((text, got.when))
            elif hm and (got.when.hour, got.when.minute) != hm:
                wrong.append((text, got.when))
            elif got.repeat != (date_ if isinstance(date_, dict) else None):
                wrong.append((text, got.repeat))
            elif isinstance(date_, str) and str(got.when.date()) != date_:
                wrong.append((text, got.when))
            elif date_ is None and not timedelta(0) < got.when - NOW <= timedelta(days=1):
                wrong.append((text, got.when))
    assert not wrong, f"{len(wrong)} of {total} wrong, e.g. {wrong[:15]}"
    assert asked < total / 4


@pytest.mark.parametrize("text,when", [
    ("kal remind me at 2 pm to call papa", "2027-01-02 14:00"), ("remind me kal at 2 pm to call papa", "2027-01-02 14:00"),
    ("parso remind me at 2 pm to call papa", "2027-01-03 14:00"), ("remind me kal ho na ho at 9 pm", "2027-01-01 21:00"),
])
def test_kal_and_parso_are_days(text, when):
    assert rt.resolve(rt.parse_reminder(text)).when == datetime.fromisoformat(when)


@pytest.mark.parametrize("text", ["x" * 20000, "remind me to " + "x" * 5000 + " at 6", "x" * 5000 + " remind me", "1 " * 5000])
def test_long_pasted_text_does_not_freeze_the_app(text):
    """Every message passes through here; one pattern used to take minutes on text like this."""
    started = time.monotonic()
    rt.parse_reminder(text)
    rt.has_second_job(text)
    assert time.monotonic() - started < 5


@pytest.mark.parametrize("when,expected", [
    ("1 day before monday at 9 pm", "2027-01-03 21:00"), ("one day before day after tomorrow at 9 pm", "2027-01-02 21:00"),
    ("the night before monday at 10 pm", "2027-01-03 22:00"), ("a week before 20 january at 11 am", "2027-01-13 11:00"),
    ("30 minutes before tomorrow at 11 am", "2027-01-02 10:30"), ("half an hour before today at 7 pm", "2027-01-01 18:30"),
    ("1 day before monday", None), ("1 day before today at 9 pm", None), ("3 days before the exam at 9 pm", None),
])
def test_the_app_counts_back_from_the_event(when, expected):
    """The AI passes the event's day on; its own counting put the reminder after the train had left."""
    schedule = rt.read_when(when)
    assert (f"{schedule.when:%Y-%m-%d %H:%M}" if schedule.when else None) == expected
    assert bool(schedule.question) == (expected is None)


@pytest.mark.parametrize("said,when,right", [
    ("pandar minit nu timer muki do", "in 5 minutes", False), ("pandar minit nu timer muki do", "in 15 minutes", True),
    ("bees minute baad yaad dilana", "in 2 minutes", False), ("das ghante baad dawai", "in 10 hours", True),
    ("har tees minute paani yaad dilana", "every 30 minutes", True), ("har tees minute paani yaad dilana", "every 3 minutes", False),
    ("ek ghanta pandar minit ka timer", "in 75 minutes", True), ("timer laga do 5 minute ka", "in 5 minutes", True),
])
def test_the_ai_cannot_mix_up_a_hindi_or_gujarati_number(said, when, right):
    token = rt.user_words.set(said)
    try:
        problem = rt.question_if_ai_guessed(rt.read_when(when), when)
    finally:
        rt.user_words.reset(token)
    assert (problem is None) == right
    assert right or rt.next_step(problem).startswith("Call this tool again")
