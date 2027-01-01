"""
Covemind — reminder times in plain English.

One rule: understand the time or ask. A reminder at a guessed time is worse than no reminder,
because the user trusts it. Used by the planner (typed and spoken commands) and by the reminder
tool itself (times passed on by the AI).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Optional

ASK_WHEN = "When should I remind you? For example: \"at 6 pm\", \"tomorrow at 7 am\" or \"every day at 9 am\"."
ASK_LENGTH = "How long should the timer run? For example: \"10 minutes\"."
_UNSUPPORTED_REPEAT = ("I can repeat a reminder every day, on chosen weekdays, or every few minutes or hours, "
                       "but not {what} yet. I haven't set anything. Please ask again with one of those.")

_TOO_FAR = timedelta(days=3650)  # longer waits are a slip ("in 99999 days"), so they are asked about
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_ONES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90}

_TENS_RE = rf"(?:{'|'.join(_TENS)})(?:[\s-](?:one|two|three|four|five|six|seven|eight|nine)\b)?"
_ONES_RE = "|".join(sorted(list(_ONES)[1:], key=len, reverse=True))
_NUM = rf"(?:\d+(?:\.\d+)?|{_TENS_RE}|{_ONES_RE}|a\s+couple\s+of|an?)"
_UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|(?<=\d)[smh]|(?<=\d\s)[smh])\b"
_DUR = (rf"(?:half\s+an?\s+hour|half\s+hour|quarter\s+of\s+an\s+hour|"
        rf"{_NUM}(?:\s+and\s+a\s+half)?\s*{_UNIT}(?:\s+and\s+a\s+half)?(?:\s*(?:,|and)?\s*{_NUM}\s*{_UNIT})?)")
_HOUR = r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_MIN_WORDS = rf"(?:{_TENS_RE}|ten|fifteen|oh\s+five)"
_AMPM = r"(?P<ap>a\.?\s?m\b\.?|p\.?\s?m\b\.?)"
_WD = rf"(?:{'|'.join(WEEKDAYS)})"
_WD_SHORT = r"(?:mon|tues?|wed|thurs?|thu|fri|sat|sun)"
_PART = r"(?P<part>morning|afternoon|evening|night)"
_MONTH_RE = (r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
             r"sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")

# Each clock pattern captures h / m / ap; "at 6" needs the "at" so that plain numbers stay text.
_CLOCKS = [re.compile(p, re.I) for p in (
    r"\b(?:at\s+|by\s+)?(?P<word>(?:12|twelve)\s+noon|noon|midday|(?:12|twelve)\s+midnight|midnight)\b",
    rf"\b(?:(?:at|for|around|about)\s+)?(?P<frac>half|quarter|five|ten|twenty|5|10|20)(?:\s+minutes?)?\s+"
    rf"(?P<dir>past|to)\s+(?P<h>{_HOUR})\b(?:\s*{_AMPM})?",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>\d{{1,2}}):(?P<m>\d{{2}})(?:\s*{_AMPM}|\b)",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>\d{{1,2}})(?P<m>[0-5]\d)\s*{_AMPM}",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?\s*{_AMPM}",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>{_HOUR})\s+o'?\s?clock\b",
    rf"(?:\bat\s+(?:around\s+|about\s+)?|(?<=remind\sme\s)around\s+|@\s*)(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?\b"
    r"(?!\s*(?:%|percent|degrees?|km|kg|rs\b|rupees|dollars|st\b|nd\b|rd\b|th\b|/|-\d|:|\.\d|people|places?))",
    rf"\bfor\s+(?P<h>{_HOUR})(?=\s*(?:$|[,.!?]|to\b|tomorrow|today|tonight|in\s+the|this|on\b|every))",
)]
# "the 6 pm call", "submit it by 5 pm": a time inside the thing to remember, not when to remind.
# "by friday 5 pm": the hour belongs to the deadline too.
_NOT_A_TRIGGER = re.compile(
    rf"\b(?:the|my|our|your|his|her|by|before|until|till|after|since|from|a|an)\s+(?:(?:{_WD}|today|tomorrow|tonight)[\s,]+(?:at\s+)?)?$", re.I)


@dataclass(frozen=True)
class Parsed:
    """What a piece of text says about a reminder. Unknown parts stay None."""
    title: str = ""
    timer: bool = False
    wake: bool = False
    delta: Optional[timedelta] = None
    day: Optional[date] = None
    day_offset: Optional[int] = None             # today = 0, tomorrow = 1, "in 3 days" = 3
    weekday: Optional[int] = None
    next_weekday: bool = False
    clock: Optional[tuple[int, int, bool]] = None  # hour, minute, True when AM/PM is certain
    part: Optional[str] = None
    repeat_days: Optional[tuple[int, ...]] = None
    repeat_seconds: Optional[int] = None
    question: Optional[str] = None               # something we saw but must ask about
    resumable: bool = True                       # can a short answer ("9 am") complete it?

    @property
    def has_time(self) -> bool:
        return any(v is not None for v in (self.delta, self.day, self.day_offset, self.weekday, self.clock,
                                           self.part, self.repeat_days, self.repeat_seconds, self.question))


@dataclass(frozen=True)
class Schedule:
    when: Optional[datetime] = None   # local time, no tzinfo
    repeat: Optional[dict] = None     # {"days": [0..6]} or {"seconds": n}
    question: Optional[str] = None


def now_local() -> datetime:
    return datetime.now()


# ─── Reading numbers, durations and clock times ──────────────────────────────

def _number(text: str) -> float:
    t = re.sub(r"[\s-]+", " ", text.strip().lower())
    if t in ("a", "an"):
        return 1
    if t == "a couple of":
        return 2
    if t[0].isdigit():
        return float(t)
    if t.startswith("oh "):
        t = t[3:]
    first, _, rest = t.partition(" ")
    return _TENS.get(first, _ONES.get(first, 0)) + (_ONES.get(rest, 0) if rest else 0)


def _duration(text: str) -> timedelta:
    t = text.lower()
    if re.match(r"half\s+(?:an?\s+)?hour", t):
        return timedelta(minutes=30)
    if "quarter of" in re.sub(r"\s+", " ", t):
        return timedelta(minutes=15)
    sizes = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
    total = last_size = 0.0
    for m in re.finditer(rf"({_NUM})(?:\s+and\s+a\s+half)?\s*({_UNIT})", t):
        last_size = last_size or sizes[m.group(2)[0]]
        total += _number(m.group(1)) * sizes[m.group(2)[0]]
    if re.search(r"and\s+a\s+half", t):
        total += last_size / 2
    return min(timedelta(seconds=min(round(total), _TOO_FAR.total_seconds())), _TOO_FAR)


def _clock(m: re.Match) -> Optional[tuple[int, int, bool]]:
    g = m.groupdict()
    if g.get("word"):
        return (0, 0, True) if "midnight" in g["word"].lower() else (12, 0, True)
    raw_hour = g["h"]
    hour = int(_number(raw_hour))
    minute = int(_number(g["m"])) if g.get("m") else 0
    if g.get("frac"):
        frac = {"half": 30, "quarter": 15}.get(g["frac"].lower()) or int(_number(g["frac"]))
        if g["dir"].lower() == "to":
            hour, minute = (hour - 1) or 12, 60 - frac
        else:
            minute = frac
    if minute > 59 or hour > 23:
        return None
    ap = (g.get("ap") or "").lower()
    if ap:
        if not 1 <= hour <= 12:
            return None
        return (hour % 12 + (12 if ap.startswith("p") else 0), minute, True)
    certain = hour > 12 or hour == 0 or (len(raw_hour) == 2 and raw_hour.startswith("0"))
    return (hour, minute, certain)


class _Text:
    """Text that loses the time words as they are understood; what is left is the title."""

    def __init__(self, text: str):
        self.text = text

    def take(self, pattern: str, guard: bool = False) -> Optional[re.Match]:
        for m in re.finditer(pattern, self.text, re.I):
            if guard and _NOT_A_TRIGGER.search(self.text[:m.start()]):
                continue
            self.cut(m)
            return m
        return None

    def cut(self, m: re.Match) -> None:
        self.text = self.text[:m.start()] + " \x00 " + self.text[m.end():]


# ─── Understanding a whole phrase ────────────────────────────────────────────

def parse_time(text: str, *, timer: bool = False, bare: bool = False) -> tuple[Parsed, str]:
    """
    Read every time expression in `text`. Returns what was understood and the remaining words.
    `bare` accepts a lone "9" or "morning", as in an answer to our own question.
    """
    t = _Text(re.sub(r"[’‘`]", "'", text)[:500])
    found: dict = {}

    def ask(question: str, resumable: bool = True) -> None:
        found.setdefault("question", question)
        found["resumable"] = found.get("resumable", True) and resumable

    # Repeats
    m = t.take(rf"\b(?:every|each)\s+(?:(?:other|alternate|second|third|{_NUM})\s+(?:days?|weeks?|months?|years?)|months?|years?)\b"
               r"|\b(?:monthly|yearly|annually|fortnightly|alternate\s+days?)\b")
    if m:
        ask(_UNSUPPORTED_REPEAT.format(what=f"\"{m.group(0).strip()}\""), resumable=False)
    m = t.take(rf"\b(?:every|each)\s+(?P<dur>half\s+an?\s+hour|half\s+hour|(?:{_NUM}\s*)?{_UNIT})(?<!day)(?<!week)|\bhourly\b")
    if m:
        dur = m.group("dur")
        found["repeat_seconds"] = int((_duration(dur) if dur and re.match(rf"(?:half|{_NUM}\s*{_UNIT})", dur, re.I)
                                       else _duration(f"1 {dur or 'hour'}")).total_seconds())
        if re.search(rf"\b(?:from|between|starting|beginning)\s+(?:at\s+)?{_HOUR}\b", t.text, re.I):
            ask(_UNSUPPORTED_REPEAT.format(what="only between certain hours"), resumable=False)
    else:
        m = t.take(rf"\b(?:every|each)\s+(?:{_WD}|{_WD_SHORT})\b(?:\s*(?:,|and|&)+\s*(?:every\s+)?(?:{_WD}|{_WD_SHORT})\b)*"
                   rf"|\b(?:on\s+)?{_WD}s\b(?:\s*(?:,|and|&)+\s*{_WD}s?\b)*")
        if m:
            names = re.findall(rf"\b({_WD_SHORT})", m.group(0), re.I)
            found["repeat_days"] = tuple(sorted({_weekday(n) for n in names}))
        elif t.take(r"\b(?:every\s+|each\s+|on\s+)?week\s?days?\b"):
            found["repeat_days"] = (0, 1, 2, 3, 4)
        elif t.take(r"\b(?:every|each)\s+weekend\b|\b(?:on\s+)?weekends\b"):
            found["repeat_days"] = (5, 6)
        elif t.take(r"\bevery\s?day\b|\beach\s+day\b|(?<!my )(?<!the )(?<!our )(?<!your )\bdaily\b"):
            found["repeat_days"] = tuple(range(7))
        elif (m := t.take(rf"\b(?:every|each)\s+{_PART}\b")):
            found["repeat_days"], found["part"] = tuple(range(7)), m.group("part").lower()
        elif t.take(r"\b(?:every|each)\s+week\b|(?<!my )(?<!the )(?<!our )\bweekly\b"):
            found["repeat_days"] = ()  # which day? completed below
    repeating = "repeat_days" in found or "repeat_seconds" in found
    if repeating and re.search(rf"\b(?:until|till)\b|\bfor\s+(?:the\s+)?(?:next\s+)?{_NUM}\s*(?:days?|weeks?|months?)\b", t.text, re.I):
        ask(_UNSUPPORTED_REPEAT.format(what="with an end date (I can repeat it until you cancel it)"), resumable=False)
    if repeating:
        t.take(r"\b(?:starting|beginning)(?:\s+from)?\b")

    # "10 minutes before ..." depends on something we don't know
    if t.take(rf"\b{_DUR}\s+(?:before|prior\s+to|ahead\s+of|early)\b"):
        ask(ASK_WHEN)

    # Relative times
    m = (t.take(rf"\b(?:in|after)\s+(?P<dur>{_DUR})(?:'?s?\s+time)?") or t.take(rf"\b(?P<dur>{_DUR})\s+(?:from\s+now|later)\b"))
    if not m and (timer or bare):
        m = t.take(rf"\b(?:for\s+)?(?P<dur>{_DUR})")
    if m:
        delta = _duration(m.group("dur"))
        if delta.total_seconds() % 86400 == 0 and delta.days:
            found["day_offset"] = delta.days
            found["delta"] = delta          # same time of day unless a clock time is given too
        else:
            found["delta"] = delta
        if delta.total_seconds() < 1 or delta >= _TOO_FAR:
            found.pop("delta")
            found.pop("day_offset", None)
            ask(ASK_WHEN)

    # Days
    days_seen = 0
    for pattern, offset in ((r"\b(?:the\s+)?day\s+after\s+tomorrow\b", 2),
                            (r"\b(?:tomorrow|tommorr?ow|tomorow|tmrw|tmr)(?:'s)?\b", 1),
                            (r"\btonight\b", 0), (r"\btoday\b", 0)):
        m = t.take(pattern, guard=True)
        if m:
            found["day_offset"], days_seen = offset, days_seen + 1
            if "tonight" in m.group(0).lower():
                found["part"] = "night"
    while (m := t.take(rf"\b(?:on\s+)?(?P<next>next\s+|this\s+|coming\s+)?(?P<wd>{_WD})\b|\bon\s+(?P<wds>{_WD_SHORT})\b", guard=True)):
        found["weekday"], days_seen = _weekday(m.group("wd") or m.group("wds")), days_seen + 1
        found["next_weekday"] = (m.group("next") or "").strip().lower() == "next"
    m = t.take(r"\b(?:on\s+)?(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})\b")
    if not m:
        m = (t.take(rf"\b(?:on\s+)?(?:the\s+)?(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}\b(?:,?\s+(?P<y>\d{{4}}))?", guard=True)
             or t.take(rf"\b(?:on\s+)?{_MONTH_RE}\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(?P<y>\d{{4}}))?", guard=True))
    if m:
        g, days_seen = m.groupdict(), days_seen + 1
        month = int(g["mo"]) if g.get("mo") else _MONTHS.index(g["mon"].lower()[:3]) + 1
        found["day"] = _calendar_day(int(g["d"]), month, int(g["y"]) if g.get("y") else None)
        if not found["day"]:
            ask("That date doesn't exist. Which day did you mean?")
    elif (m := t.take(r"\bon\s+the\s+(?P<d>\d{1,2})(?:st|nd|rd|th)\b")):
        found["day"], days_seen = _calendar_day(int(m.group("d")), None, None), days_seen + 1
        if not found["day"]:
            ask("That date doesn't exist. Which day did you mean?")
    if t.take(r"\b(?:on\s+)?\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b"):
        ask("Which date is that? Please use the month's name, for example \"5 March at 6 pm\".")
    if t.take(r"\b(?:next\s+(?:week|month|year)|(?:this|next|on\s+the)\s+weekend|in\s+(?:an?|\d+)\s+(?:months?|years?))\b"):
        ask("Which day should I remind you, and at what time?")
    if days_seen > 1 and not repeating:
        ask("I can set one day at a time. Which day and time should I use for this one?")

    # Part of the day: "in the morning", "this evening", "tomorrow morning", "at night"
    lead = r"(?:in\s+the\s+|this\s+|at\s+|\x00\s*)" + ("?" if bare else "")
    m = t.take(rf"\b{lead}{_PART}\b" if bare else rf"(?:\b(?:in\s+the|this|at)\s+|\x00\s*){_PART}\b")
    if m:
        found["part"] = m.group("part").lower()
        if re.match(r"\s*this", m.group(0), re.I):
            found["day_offset"] = 0

    # Clock times
    clocks: list[tuple[int, int, bool]] = []
    for pattern in _CLOCKS:
        start = 0
        while (m := pattern.search(t.text, start)):
            if _NOT_A_TRIGGER.search(t.text[:m.start()]) or re.match(r"by\b", m.group(0), re.I):
                start = m.end()
                continue
            value = _clock(m)
            if value is None:
                start = m.end()
                continue
            t.cut(m)
            start = 0
            if value not in clocks:
                clocks.append(value)
    if bare and not clocks and "delta" not in found:
        m = re.fullmatch(rf"[\s\x00]*(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?[\s\x00.!?]*", t.text, re.I)
        value = _clock(m) if m else None
        if value:
            clocks.append(value)
            t.text = ""
    if len(clocks) > 1:
        ask("I can set one time per reminder. Which time should I use for this one?")
    elif clocks:
        found["clock"] = clocks[0]
        if "delta" in found:
            if "day_offset" in found:
                found.pop("delta")
            else:
                ask(ASK_WHEN)

    rest = re.sub(r"\s+", " ", t.text.replace("\x00", " ")).strip()
    return Parsed(timer=timer, **found), rest


def _weekday(name: str) -> int:
    return [d[:3] for d in WEEKDAYS].index(name.lower()[:3])


def _calendar_day(day: int, month: Optional[int], year: Optional[int]) -> Optional[date]:
    """The next such date from today (or exactly that one when the year is given)."""
    today = now_local().date()
    if month and year:
        candidates = [(year, month)]
    elif month:
        candidates = [(today.year + i, month) for i in range(5)]  # 5: covers 29 February
    else:
        candidates = [(today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1) for i in range(3)]
    for y, mo in candidates:
        try:
            found = date(y, mo, day)
        except ValueError:
            continue
        if found >= today or year:
            return found
    return None


# ─── Is this a reminder request? ─────────────────────────────────────────────

_FILLER = re.compile(r"^(?:(?:um+|uh+|hey|hi|ok|okay|so|please|just|covemind|jarvis|and|then|also|can you|could you|"
                     r"would you|will you|i need to|i have to|i must|i want to|i've got to|i gotta|to|that|about)\b[\s,:.-]*)+", re.I)
_TRIGGER = re.compile(r"\b(?:remind\s+me|don'?t\s+let\s+me\s+forget|wake\s+me(?:\s+up)?)\b", re.I)
_TIMER = re.compile(
    rf"^(?!(?:the|my)\b)(?:(?:set|start|create|add|make|put|begin|give|i\s+need|i\s+want|need)\s+(?:me\s+)?(?:up\s+|on\s+)?)?"
    rf"(?:(?:an?|another|the|my|new|quick|daily|repeating|recurring|{_DUR}(?:[\s-]+[a-z]+)?)[\s-]+)*?(?P<kind>timer|alarm|reminder)\b(?!s)", re.I)
# Questions, memory recall and requests about existing reminders are not new reminders.
_NOT_NEW = re.compile(
    r"\bremind\s+me\s+(?:why|what|who|whose|how|where|which|when|whether|if|of)\b"
    r"|\b(?:do\s+not|don'?t|never|stop|didn'?t|did\s+not|did\s+you|why)\b[^.]{0,20}\bremind"
    r"|^(?:how|why|what|who|explain|describe|tell\s+me|show|list|check|cancel|delete|remove|stop|clear|when)\b", re.I)


def has_second_job(text: str) -> bool:
    """"check the weather and remind me at 6": more than a reminder, so one rule can't do it all."""
    trigger = _TRIGGER.search(text)
    return bool(trigger and re.search(r"\w\s+(?:and|then|also)\s+(?:please\s+)?$", text[:trigger.start()], re.I))


def parse_reminder(text: str) -> Optional[Parsed]:
    """Understand "remind me ...", "set a timer ...", "wake me up ...". None when it isn't one."""
    clean = re.sub(r"[’‘`]", "'", text).strip()
    body = _FILLER.sub("", clean)
    if not body or _NOT_NEW.search(body) or has_second_job(clean):
        return None
    trigger, timer = _TRIGGER.search(clean), _TIMER.match(body)
    if not trigger and not timer:
        return None

    kind = (timer.group("kind").lower() if timer else "")
    parsed, _ = parse_time(body, timer=kind == "timer" or bool(timer and re.match(r".*?\bfor\b", body[timer.end("kind"):], re.I)))
    if trigger and not parsed.has_time and re.search(r"\bremind\s+me\s+(?:again\s+)?about\b", body, re.I):
        return None  # "remind me about our last chat" may be a memory question: let the AI decide

    # Title: the words after the trigger, or before it ("pay the bill on friday, remind me").
    _, rest = parse_time(body, timer=parsed.timer)
    if trigger:
        m = _TRIGGER.search(rest)
        before, after = (rest[:m.start()], rest[m.end():]) if m else ("", rest)
        wake = m is not None and m.group(0).lower().startswith("wake")
    else:
        before, after = "", re.sub(r"^.*?\b(?:timer|alarm|reminder)\b(?:\s+for\b)?", "", rest, count=1, flags=re.I)
        wake = kind == "alarm"
    title = _tidy(after) or _tidy(before)
    fallback = {"timer": "Timer", "alarm": "Alarm"}.get(kind) or ("Wake up" if wake else "Reminder")
    return replace(parsed, title=title or fallback, wake=wake)


def _tidy(text: str) -> str:
    text = _FILLER.sub("", text.strip(" ,.;:!?-"))
    text = re.sub(r"(?:\s+|^)(?:please|for me|at|on|in|for|and|sharp|from|starting)$", "", text.strip(" ,.;:!?-"), flags=re.I)
    return text.strip(" ,.;:!?-")[:200]


_ANSWER_WORDS = re.compile(r"\b(?:at|in|the|on|it|its|it's|is|make|set|do|ok|okay|yes|yeah|please|um+|uh+|for|around|"
                           r"about|sharp|i|mean|meant|said|time|one|o'?clock|early|late|every)\b", re.I)


def parse_answer(pending: Parsed, text: str) -> Optional[Parsed]:
    """Complete a pending reminder with a short answer such as "9 in the morning". None if it isn't one."""
    answer, rest = parse_time(text, timer=pending.timer, bare=True)
    if not answer.has_time or _ANSWER_WORDS.sub("", rest).strip(" ,.;:!?-"):
        return None
    new = {k: v for k, v in vars(answer).items()
           if v not in (None, False) and k not in ("title", "timer", "wake", "resumable")}
    merged = replace(pending, question=None, resumable=answer.resumable, **new)
    if any(k in new for k in ("day", "day_offset", "weekday")):  # a new day replaces the old one
        merged = replace(merged, **{k: new.get(k) for k in ("day", "day_offset", "weekday")},
                         next_weekday=bool(new.get("next_weekday")))
    if "delta" in new:
        merged = replace(merged, clock=new.get("clock"), part=new.get("part"))
    return merged


# ─── Turning it into an exact moment ─────────────────────────────────────────

def _apply_part(hour: int, part: str) -> tuple[int, int]:
    """(24-hour hour, extra days) for a 12-hour clock time and a part of the day."""
    if part == "morning":
        return hour % 12, 0
    if part == "night" and (hour == 12 or hour <= 4):
        return hour % 12, 1  # "tonight at 1" is after midnight
    return hour % 12 + 12, 0


def _ask_am_pm(hour: int, minute: int) -> str:
    if hour == 12 and not minute:
        return "Is that 12 noon or 12 midnight?"
    return f"Is that {hour}:{minute:02d} in the morning or {hour}:{minute:02d} {'at night' if hour in (8, 9, 10, 11, 12) else 'in the evening' if hour in (5, 6, 7) else 'in the afternoon'}?"


def resolve(p: Parsed, now: Optional[datetime] = None) -> Schedule:
    """The exact next moment, or the question to ask. Never a guess."""
    now = now or now_local()
    today = now.date()
    if p.question:
        return Schedule(question=p.question)
    if p.repeat_seconds is not None:
        if any(v is not None for v in (p.clock, p.part, p.day, p.day_offset, p.weekday)):
            return Schedule(question=_UNSUPPORTED_REPEAT.format(what="every few minutes or hours only at certain times"))
        if p.repeat_seconds < 60:
            return Schedule(question="The shortest repeat is every minute. How often should I remind you?")
        return Schedule(now + timedelta(seconds=p.repeat_seconds), {"seconds": p.repeat_seconds})
    if p.delta is not None and p.clock is None and p.part is None and p.repeat_days is None:
        return Schedule(now + p.delta)

    days = p.repeat_days
    if days == ():
        if p.weekday is None:
            return Schedule(question="Which day of the week, and at what time?")
        days = (p.weekday,)

    # Which day (None = not said)
    day = p.day or (today + timedelta(days=p.day_offset) if p.day_offset is not None else None)
    if day is None and p.weekday is not None:
        ahead = (p.weekday - today.weekday()) % 7
        day = today + timedelta(days=ahead)
        if p.next_weekday and days is None:
            if ahead:
                return Schedule(question=f"Do you mean {_day_name(day)} or {_day_name(day + timedelta(days=7))}?")
            day += timedelta(days=7)

    if p.clock is None:
        if p.timer:
            return Schedule(question=ASK_LENGTH)
        if p.part:
            return Schedule(question=f"What time {'at night' if p.part == 'night' else 'in the ' + p.part}?")
        if day or days:
            return Schedule(question=f"What time{' on ' + _day_name(day) if day and not days else ''}?")
        return Schedule(question=ASK_WHEN)

    hour, minute, certain = p.clock
    extra = 0
    if not certain and p.part:
        hour, extra = _apply_part(hour, p.part)
        certain = True
    elif certain and p.part == "night" and hour < 5:
        extra = 1  # "tonight at 1 am", "midnight tonight"
    if days is not None:
        extra = 0  # "every day at 12 at night" is simply every midnight
        if not certain and p.wake:
            hour, certain = hour % 12, True
        if not certain:
            return Schedule(question=_ask_am_pm(hour, minute))
        start = max(now, datetime.combine(day, datetime.min.time())) if day else now
        return Schedule(next_on_days(days, hour, minute, start), {"days": list(days)})

    def at(d: date, h: int) -> datetime:
        return datetime(d.year, d.month, d.day, h, minute) + timedelta(days=extra)

    if not certain:
        if day in (None, today):
            # "at 6" means the next 6 o'clock still to come today. An alarm at lunchtime "for 6" is more
            # likely tomorrow morning, so that one is asked.
            for h in (hour % 12,) if p.wake else (hour % 12, hour % 12 + 12):
                if at(today, h) > now:
                    return Schedule(at(today, h))
            if p.weekday is not None:  # "friday at 6", said on Friday evening
                day = today + timedelta(days=7)
            elif day == today and not p.wake:
                return Schedule(question=f"{hour}:{minute:02d} has already passed today. When should I remind you?")
        if p.wake and day not in (None, today):
            hour = hour % 12
        else:
            return Schedule(question=_ask_am_pm(hour, minute))

    if day is None:
        when = at(today, hour)
        return Schedule(when if when > now else when + timedelta(days=1))
    when = at(day, hour)
    if when <= now:
        if p.weekday is not None and p.day is None:
            return Schedule(when + timedelta(days=7))
        return Schedule(question=f"{_clock_text(when)} {'today' if day == today else 'on ' + _day_name(day)} has already passed. When should I remind you?")
    return Schedule(when)


def next_on_days(days, hour: int, minute: int, after: datetime) -> datetime:
    """First moment strictly after `after` at hour:minute on one of the weekdays."""
    for i in range(8):
        when = (after + timedelta(days=i)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if when > after and when.weekday() in days:
            return when
    raise ValueError("no weekday given")


def next_repeat(repeat: dict, last: datetime, now: datetime) -> datetime:
    """The next time a repeating reminder is due; occurrences missed while the PC was off are skipped."""
    if repeat.get("seconds"):
        step = int(repeat["seconds"])
        missed = max(0, int((now - last).total_seconds()) // step)
        return last + timedelta(seconds=step * (missed + 1))
    return next_on_days(repeat["days"], last.hour, last.minute, max(now, last))


def read_when(text: str) -> Schedule:
    """Resolve the `when` text given to the reminder tool (our own format or the AI's wording)."""
    text = (text or "").strip()
    try:
        exact = datetime.fromisoformat(text) if len(text) > 10 else None
    except ValueError:
        exact = None
    if exact:
        if exact.tzinfo:
            exact = exact.astimezone().replace(tzinfo=None)
        if exact <= now_local():
            return Schedule(question=f"{describe(exact)} has already passed. When should I remind you?")
        return Schedule(exact)
    return resolve(parse_time(text, bare=True)[0])


# ─── Saying it back ──────────────────────────────────────────────────────────

def _clock_text(when: datetime) -> str:
    return when.strftime("%I:%M %p").lstrip("0")


def _day_name(day: date) -> str:
    return f"{day.strftime('%A')} {day.day} {day.strftime('%B')}" + (f" {day.year}" if day.year != now_local().year else "")


def _every(seconds: int) -> str:
    for size, unit in ((3600, "hour"), (60, "minute"), (1, "second")):
        if seconds % size == 0:
            n = seconds // size
            return f"every {unit}" if n == 1 else f"every {n} {unit}s"
    return f"every {seconds} seconds"


def _days_text(days: list[int]) -> str:
    known = {tuple(range(7)): "every day", (0, 1, 2, 3, 4): "every weekday", (5, 6): "every weekend"}
    return known.get(tuple(days)) or "every " + " and ".join(WEEKDAYS[d].capitalize() for d in days)


def describe(when: datetime, repeat: Optional[dict] = None, first: str = "starting") -> str:
    """"tomorrow at 7:00 AM", "every day at 9:00 AM, starting tomorrow"."""
    ahead = (when.date() - now_local().date()).days
    day = {0: "today", 1: "tomorrow", -1: "yesterday"}.get(ahead) or f"on {_day_name(when.date())}"
    if repeat and repeat.get("seconds"):
        return f"{_every(int(repeat['seconds']))}, {first} {day} at {_clock_text(when)}"
    if repeat:
        return f"{_days_text(repeat['days'])} at {_clock_text(when)}, {first} {day}"
    return f"{day} at {_clock_text(when)}"


def to_when_text(s: Schedule) -> str:
    """Exact, readable text for the tool's `when` argument; read_when() turns it back into the same schedule."""
    if not s.repeat:
        return s.when.strftime("%Y-%m-%d %H:%M")
    if s.repeat.get("seconds"):
        return _every(int(s.repeat["seconds"]))
    return f"{_days_text(s.repeat['days'])} at {_clock_text(s.when)} starting {s.when:%Y-%m-%d}"
