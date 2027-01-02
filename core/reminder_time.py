"""
Covemind — reminder times in plain English.

One rule: understand the time or ask. A reminder at a guessed time is worse than no reminder,
because the user trusts it. Used by the planner (typed and spoken commands) and by the reminder
tool itself (times passed on by the AI).
"""

from __future__ import annotations

import re
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from difflib import get_close_matches
from typing import Optional

ASK_DAY_ITSELF = "When exactly should I remind you? Please tell me the day and time itself, for example \"on Sunday at 9 pm\"."
ASK_WHEN = "When should I remind you? For example: \"at 6 pm\", \"tomorrow at 7 am\" or \"every day at 9 am\"."
ASK_LENGTH = "How long should the timer run? For example: \"10 minutes\"."
_UNSUPPORTED_REPEAT = ("I can repeat a reminder every day, on chosen weekdays, or every few minutes or hours, "
                       "but not {what} yet. I haven't set anything. Please ask again with one of those.")
_ONE_TIME_EACH = "I can set one time per reminder. Please ask once for each time, for example \"every day at 9 am\"."
_ASK_MIDNIGHT = "Is that midnight at the start of that day, or at the end of it?"
_ASK_DAY = "Which day should I remind you, and at what time?"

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
# Spellings people really type, and what speech-to-text makes of it.
_TOMORROW = r"(?:to?m+[oa]r+[oa]?w?|tomm?oro+w?|tmrw|tmr|tmrow|2moro)"
_UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|(?<=\d)[smh]|(?<=\d\s)[smh])\b"
_DUR = (rf"(?:half\s+an?\s+hour|half\s+hour|quarter\s+of\s+an\s+hour|"
        rf"{_NUM}(?:\s+and\s+a\s+half)?\s*{_UNIT}(?:\s+and\s+a\s+half)?(?:\s*(?:,|and)?\s*{_NUM}\s*{_UNIT}){{0,2}})")
_HOUR = r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_MIN_WORDS = rf"(?:{_TENS_RE}|ten|fifteen|oh\s+five)"
_AMPM = r"(?P<ap>a\.?\s?m\b\.?|p\.?\s?m\b\.?)"
_WD = rf"(?:{'|'.join(WEEKDAYS)})"
_WD_SHORT = r"(?:mon|tues?|wed|thurs?|thu|fri|sat|sun)"
_WD_ANY = rf"(?:(?:{_WD}|{_WD_SHORT})s?)\b"
_WD_LIST = rf"{_WD_ANY}(?:(?:\s*[,&]\s*|\s+)(?:and\s+)?(?:every\s+)?{_WD_ANY})*"
_PART_WORDS = "morning|afternoon|evening|night"
_PART = r"(?P<part>morning|afternoon|evening|night)"
_MONTH_RE = (r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
             r"sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")

_MONTHS_ANY = _MONTH_RE.replace("?P<mon>", "?:")

# Each clock pattern captures h / m / ap; "at 6" needs the "at" so that plain numbers stay text.
_CLOCKS = [re.compile(p, re.I) for p in (
    r"\b(?:at\s+|by\s+)?(?P<word>(?:12|twelve)\s+noon|noon|midday|(?:12|twelve)\s+midnight|midnight)\b",
    rf"\b(?:(?:at|for|around|about)\s+)?(?P<frac>half|quarter|{_TENS_RE}|five|ten|[1-5]?\d)(?:\s+minutes?)?\s+"
    rf"(?P<dir>past|to)\s+(?P<h>{_HOUR})\b(?:\s*{_AMPM})?",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>\d{{1,2}}):(?P<m>\d{{2}})(?:\s*{_AMPM}|\b)",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>\d{{1,2}})(?P<m>[0-5]\d)\s*{_AMPM}",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?\s*{_AMPM}",
    rf"(?:\b(?:at|for|around|about)\s+|@\s*)?\b(?P<h>{_HOUR})\s+o'?\s?clock\b",
    rf"(?:\bat\s+(?:around\s+|about\s+)?|(?<=remind\sme\s)around\s+|@\s*)(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?\b"
    r"(?!\s*(?:%|percent|degrees?|km|kg|rs\b|rupees|dollars|st\b|nd\b|rd\b|th\b|/|-\d|:|\.\d|people|places?))",
    rf"\bfor\s+(?P<h>{_HOUR})(?=\s*(?:$|[,.!?\x00]|to\b|tomorrow|today|tonight|in\s+the|this|on\b|every))",
)]
# "the 6 pm call", "submit it by 5 pm": a time inside the thing to remember, not when to remind.
# "by friday 5 pm": the hour belongs to the deadline too.
_NOT_A_TRIGGER = re.compile(
    rf"\b(?:the|my|our|your|his|her|by|before|until|till|after|since|from|a|an|due(?:\s+on)?)\s+(?:(?:{_WD}|today|{_TOMORROW}|tonight)[\s,]+(?:at\s+)?)?$", re.I)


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
    vague: bool = False                          # a day-part word we couldn't place: confirm AM/PM
    number: Optional[int] = None                 # "timer for 10": ten of what?
    repeat_days: Optional[tuple[int, ...]] = None
    repeat_seconds: Optional[int] = None
    question: Optional[str] = None               # something we saw but must ask about
    resumable: bool = True                       # can a short answer ("9 am") complete it?

    @property
    def has_time(self) -> bool:
        return any(v is not None for v in (self.delta, self.day, self.day_offset, self.weekday, self.clock,
                                           self.part, self.repeat_days, self.repeat_seconds, self.number, self.question))


@dataclass(frozen=True)
class Schedule:
    when: Optional[datetime] = None   # local time, no tzinfo
    repeat: Optional[dict] = None     # {"days": [0..6]} or {"seconds": n}
    question: Optional[str] = None


_set_count: dict[str, int] = {}


def count_reminder_set() -> None:
    from core.brain.task_model import current_execution_context
    session = getattr(current_execution_context.get(), "session_id", None) or "local"
    _set_count[session] = _set_count.get(session, 0) + 1


def reminders_set(session: str) -> int:
    """How many reminders were set since the start: tells whether an open question was answered by the AI."""
    return _set_count.get(session, 0)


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


_SPELLINGS = [(re.compile(p, re.I), new) for p, new in (
    (r"[’‘`]", "'"),
    # Missed, a repeating reminder would ring once and never again. Only before a time word: Evey is also a name.
    (rf"\b(?:every\s+single|(?:evr?r?e?y|eve+yr|eevry|everry|ever)(?:\s+single)?)(?=\s+(?:{_NUM}|other|{_UNIT}|{_WD_ANY}|{_PART}|days?|weeks?|weekdays?|weekends?|months?|years?)\b)", "every"),
    (r"\b(?:dialy|daliy|dayly|evr?r?yday|everday|evry\s*day|every\s+day)\b", "everyday"),
    # "kal" can also be yesterday ("kal exam tha"), but not right next to the request
    (r"(?:^(?=kal\s+(?:remind|wake|set|alarm|at\b|\d))|(?<=\bremind me ))kal\b(?!\s+ho\b)", "tomorrow"),
    (r"(?:^(?=parson?\s+(?:remind|wake|set|alarm|at\b|\d))|(?<=\bremind me ))parson?\b", "day after tomorrow"),
    (r"\b(?:on\s+)?(\d{1,2})\s*(?:t[ae]+r[ie]+kh?|taarikh)\b(?:\s+(?:ko|ke\s+din))?", r"on \1th"),  # "5 tarikh ko"
    (r"\b(?:mrng|mrning|mornin|moring)\b", "morning"),
    (r"\b(?:evng|evning|eveing)\b", "evening"),
    (r"(?<=\d)\s+(?=(?:st|nd|rd|th)\b)", ""),                                # "20 th"
    (r"(?<!\ba\s)\bcouple\s+of\b", "a couple of"),
    (r"\band\s+half\b", "and a half"),
    # "at 4, no wait, make it 5 pm": only the corrected time counts. It must be a whole time ("actually 3 friends" isn't).
    (r"\b(at|for|in)\s+\d[\d:.]*\s*(?:[ap]\.?m\.?|min(?:ute)?s?|hours?)?[\s,.]*\b(?:no\s*,?\s*(?:wait|sorry)|wait\s+no|sorry|i\s+mean|actually|make\s+it)\b"
     r"[\s,]*(?:no\b[\s,]*)?(?:i\s+mean\s+)?(?:make\s+it\s+)?(?:(at|in)\s+)?"
     r"(?=\d{1,2}(?:[:.][0-5]\d)?\s*(?:[ap]\.?m\b\.?|min(?:ute)?s?|hours?)?\s*(?:$|[,.!?]|(?:to|for|please|today|tomorrow|tonight|in|on)\b))",
     lambda m: f"{m.group(2) or m.group(1)} "),
    (r"\b(at|by|for)\s+(\d{1,2})(?:[;,']|\s*\.\s*|\s*[:;]\s+|\s+[:;]\s*)([0-5]\d)(?=\s*[ap]\.?m\b)", r"\1 \2:\3"),  # "at 5;30 pm", "at 5 . 30 pm"
    (r"(?<![\d:])(\d{1,2})[;']([0-5]\d)(?=\s*[ap]\.?m\b)", r"\1:\2"),
    (r"\b(minutes?|mins?)\s+(\d{1,2})(?=\s*(?:$|[,.!?]))", r"\1 \2 seconds"),  # "1 minute 30"
    (r"(?:(?<=\bin )|(?<=\btimer for ))(\d{1,2}):([0-5]\d)\s*(?:hours|hrs)\b", r"\1 hours \2 minutes"),  # "in 1:30 hours"
    (r"\b([01]?\d|2[0-3]):?([0-5]\d)\s*(?:hours|hrs)\b", r"\1:\2"),                                # "at 18:30 hrs", "0700 hrs"
    (rf"\b(hours?|hrs?)\s+(?:and\s+)?(\d{{1,2}}|{_MIN_WORDS})(?=\s*(?:$|[,.!?]|to\b))", r"\1 \2 minutes"),  # "1 hour and 15"
    (rf"\b({_NUM}\s*(?:days?|weeks?))\s+from\s+today\b", r"in \1"),
    (r"\b(?:in\s+about|in\s+around|within)\s+(?=\S+\s*\S*\s*(?:sec|min|hour|hr))", "in "),
    (r"\b(a|another)\s+second\s+(?=timer|alarm|reminder)", r"\1 "),
)]


class _Text:
    """Text that loses the time words as they are understood; what is left is the title."""

    def __init__(self, text: str):
        self.text = text
        self.kept: list[str] = []

    def keep(self, pattern: str) -> Optional[re.Match]:
        """Hide words that stay in the title, so their times aren't read as the reminder's."""
        m = re.search(pattern, self.text, re.I)
        if m:
            self.text = f"{self.text[:m.start()]}{chr(0xE000 + len(self.kept))}{self.text[m.end():]}"
            self.kept.append(m.group(0))
        return m

    def rest(self) -> str:
        text = re.sub(r"\b(?:at|for|from|starting|of|by)\s*(?=\x00)", "", self.text, flags=re.I)
        for i, words in enumerate(self.kept):
            text = text.replace(chr(0xE000 + i), words)
        return re.sub(r"\s+", " ", text.replace("\x00", " ")).strip()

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
    text = text[:500]
    for spelling, usual in _SPELLINGS:
        text = spelling.sub(usual, text)
    t = _Text(text)
    found: dict = {}

    def ask(question: str, resumable: bool = True) -> None:
        found.setdefault("question", question)
        found["resumable"] = found.get("resumable", True) and resumable

    # Repeats
    if t.take(r"\b(?:\d+|two|three|four|five|six)\s+times\s+(?:a|per|every|in\s+a)\s+day\b|\b(?:twice|thrice)\s+(?:a\s+|every\s+)?(?:day|daily)\b"):
        ask(_ONE_TIME_EACH, resumable=False)
    except_days: set = set()
    m = t.take(rf"\b(?:except|excluding|(?:but\s+)?not\s+on|but\s+not|other\s+than|apart\s+from)\s+(?:for\s+|on\s+)?(?P<off>weekends?|{_WD_LIST})")
    if m:
        except_days = {5, 6} if m.group("off").lower().startswith("weekend") else _weekdays_in(m.group("off"))
    m = t.take(rf"\b(?:every|each)\s+(?:(?:other|alternate|second|third|2nd|3rd|{_NUM})\s+(?:days?|weeks?|months?|years?|{_WD_ANY})"
               r"|(?:last\s+)?(?:months?|years?|fortnights?|quarters?(?!\s+(?:of|hour)))|\d{1,2}(?:st|nd|rd|th))\b"
               rf"|\b(?:monthly|quarterly|yearly|annually|fortnightly|alternate\s+(?:days?|weeks?|{_WD_ANY}))\b"
               r"|\b(?:once|twice|thrice|\d+\s+times)\s+(?:a|in\s+an?|every|per)\s+(?:week|month|year|fortnight)\b")
    if m:
        ask(_UNSUPPORTED_REPEAT.format(what=f"\"{m.group(0).strip()}\""), resumable=False)
    m = t.take(rf"\b(?:every|each)\s+(?P<dur>half\s+an?\s+hour|half\s+hour|(?:{_NUM}\s*)?{_UNIT}(?:\s+and\s+a\s+half)?)(?<!day)(?<!week)|\bhourly\b")
    if m:
        dur = m.group("dur")
        found["repeat_seconds"] = int((_duration(dur) if dur and re.match(rf"(?:half|{_NUM}\s*{_UNIT})", dur, re.I)
                                       else _duration(f"1 {dur or 'hour'}")).total_seconds())
        if re.search(rf"\b(?:from|between|starting|beginning)\s+(?:at\s+)?{_HOUR}\b", t.text, re.I):
            ask(_UNSUPPORTED_REPEAT.format(what="only between certain hours"), resumable=False)
    else:
        m = t.take(rf"\b(?P<every>(?:(?:every|each)(?:\s?day)?|daily)\s+)?(?:from\s+)?(?P<a>{_WD_ANY})\s*(?:to|-|–|till|until|through|thru)\s*(?P<b>{_WD_ANY})")
        if m:
            first, last = _weekday(m.group("a")), _weekday(m.group("b"))
            if m.group("every") or t.take(r"\b(?:every\s?day|daily)\b"):
                found["repeat_days"] = tuple(sorted({(first + i) % 7 for i in range((last - first) % 7 + 1)}))
            else:
                ask(f"Should that repeat every week? Then please ask again with \"every {WEEKDAYS[first]} to {WEEKDAYS[last]}\" and the time.", resumable=False)
        elif (m := t.take(rf"\b(?:every|each)\s+{_WD_LIST}|\b(?:on\s+)?{_WD}s\b(?:\s*(?:,|and|&)+\s*{_WD}s?\b)*")):
            found["repeat_days"] = tuple(sorted(_weekdays_in(m.group(0))))
        elif (m := t.take(rf"\b(?:every\s+|each\s+|on\s+)?(?:week\s?|working\s+)days?\b(?:\s*(?:,|and|&)\s*(?P<more>{_WD_LIST}))?")):
            found["repeat_days"] = tuple(sorted({0, 1, 2, 3, 4} | _weekdays_in(m.group("more") or "")))
        elif t.take(r"\b(?:every|each)\s+weekend\b|\b(?:on\s+)?weekends\b"):
            found["repeat_days"] = (5, 6)
        elif t.take(r"\bevery\s?day\b|\bonce\s+(?:a\s+day|daily)\b|\beach\s+day\b|(?<!my )(?<!the )(?<!our )(?<!your )\bdaily\b"):
            found["repeat_days"] = tuple(range(7))
        elif (m := t.take(rf"\b(?:every|each)\s+{_PART}\b")):
            found["repeat_days"], found["part"] = tuple(range(7)), m.group("part").lower()
            if t.take(r"^.*?\x00\s*(?:and|&)\s+(?:every\s+)?(?:morning|afternoon|evening|night)\b"):
                ask(_ONE_TIME_EACH, resumable=False)
        elif t.take(r"\b(?:every|each)\s+week\b|(?<!my )(?<!the )(?<!our )\bweekly\b"):
            found["repeat_days"] = ()  # which day? completed below
    if except_days:
        found["repeat_days"] = tuple(d for d in found.get("repeat_days", ()) if d not in except_days)
        if not found["repeat_days"]:
            ask(_UNSUPPORTED_REPEAT.format(what="with those exceptions"), resumable=False)
    repeating = "repeat_days" in found or "repeat_seconds" in found
    if repeating and re.search(rf"\b(?:until|till)\b|\bfor\s+(?:the\s+)?(?:next\s+)?{_NUM}\s*(?:days?|weeks?|months?{'|hours?|hrs?|minutes?|mins?' if 'repeat_seconds' in found else ''})\b", t.text, re.I):
        ask(_UNSUPPORTED_REPEAT.format(what="with an end date (I can repeat it until you cancel it)"), resumable=False)
    if repeating:
        t.take(rf"\b(?:(?:starting|beginning)(?:\s+from)?|from(?=\s+(?:{_TOMORROW}|today|{_WD}|(?:the\s+)?\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?[a-z]{{3}}|[a-z]{{3,9}}\s+\d)))\b")
    elif not timer and re.search(rf"\bfor\s+(?:the\s+)?(?:next\s+)?{_NUM}\s*(?:days|weeks|months)\b", t.text, re.I):
        ask("Do you want that once, or every day? Please ask again with the time, for example \"every day at 9 am\" "
            "(I repeat it until you cancel it) or \"tomorrow at 9 am\".", resumable=False)

    # "study from 5 to 7 pm", "5-7 pm": when the thing happens, not when to remind
    t.keep(rf"\b(?:from|between)\s+{_HOUR}(?::\d\d)?\s*(?:[ap]\.?m\.?)?\s*(?:to|-|–|till|until|and)\s*{_HOUR}(?::\d\d)?\b(?:\s*[ap]\.?m\b)?"
           r"|\b\d{1,2}(?::\d\d)?\s*(?:[ap]\.?m\.?)?\s*(?:to|-|–)\s*\d{1,2}(?::\d\d)?\s*[ap]\.?m\b")
    if t.take(rf"\b(?:in\s+|for\s+)?{_NUM}(?:\s*(?:to|or)\s*|(?<=\d)\s*[-–]\s*(?=\d)){_NUM}\s*{_UNIT}"):  # "in 5 to 10 minutes"
        ask(ASK_LENGTH if timer else ASK_WHEN)

    # "10 minutes before ...", "the night before my flight" count from the event. The event's own time would be too late.
    m = re.search(rf"\b(?:(?:{_DUR}|(?:one|an?|{_NUM})\s+nights?)\s+(?:before|prior|ahead\s+of|early|earlier)"
                  rf"|(?:(?<!\bin )the\s+|(?<=\bremind me ))(?:day|night|evening|morning|afternoon|week)\s+(?:before|prior|earlier|after(?!\s+{_TOMORROW}))|day\s+before"
                  r"|(?:the\s+)?previous\s+(?:day|night|evening|morning|afternoon|week))\b", t.text, re.I)
    if m:
        t.take(re.escape(m.group()))
        ask(ASK_DAY_ITSELF)

    # Relative times
    m = (t.take(rf"\b(?:in|after)\s+(?P<dur>{_DUR})(?:'?s?\s+time)?") or t.take(rf"\b(?P<dur>{_DUR})\s+(?:from\s+now|later)\b"))
    if not m and (timer or bare):
        m = t.take(rf"\b(?:for\s+)?(?P<dur>{_DUR})")
    if m:
        delta = _duration(m.group("dur"))
        units = [u[0].lower() for u in re.findall(rf"{_NUM}\s*({_UNIT})", m.group("dur"), re.I)]
        if len(set(units)) < len(units):  # "in 10 minutes and 20 minutes"
            ask(ASK_LENGTH if timer else ASK_WHEN)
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
    date_re = rf"(?:\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTHS_ANY}|{_MONTHS_ANY}\s+\d{{1,2}}(?:st|nd|rd|th)?)\b"
    till = r"\s*(?:to|-|–|till|until|through)\s*"
    if t.take(rf"\b(?:from\s+)?(?:{date_re}|\d{{1,2}}(?:st|nd|rd|th)?){till}{date_re}|\b{_MONTHS_ANY}\s+\d{{1,2}}(?:st|nd|rd|th)?{till}\d{{1,2}}(?:st|nd|rd|th)?\b"):
        ask(_UNSUPPORTED_REPEAT.format(what="between two dates"), resumable=False)
    if t.take(rf"\b{_WD_ANY}\s+after\s+(?:this|that|next|the)\b(?:\s+(?:one|week|{_WD}))?"):
        ask(_ASK_DAY)
    if repeating and re.search(rf"\b(?:and|also|plus|&)\s+(?:also\s+)?(?:on\s+)?(?:the\s+)?{date_re}", t.text, re.I):
        ask(_ONE_TIME_EACH, resumable=False)
    # "prepare for monday meeting" names the meeting's day; "set an alarm for monday" the reminder's.
    other_day = None
    if not re.search(r"(?:^|\b(?:alarm|reminder|timer|remind\s+me|wake\s+me(?:\s+up)?))[\s\x00]*for\b", t.text, re.I):
        other_day = t.keep(rf"\bfor\s+(?:{_WD}|{_TOMORROW}|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}|{_MONTH_RE.replace('<mon>', '<mon2>')}\s+\d{{1,2}})\b")
    while t.keep(rf"\b(?:{_TOMORROW}|today|tonight|{_WD})'s\b(?!\s+(?:at\s+)?\d)"):
        pass
    if not other_day:  # "submit tomorrow homework": a noun right after the day
        other_day = t.keep(rf"(?<!\bme\s)(?<!\bon\s)(?<!\bthis\s)(?<!\bnext\s)(?<!\bcoming\s)(?<!\bafter\s)(?<!\bfrom\s)(?<!\bfor\s)(?<!\bthe\s)(?<!\bmy\s)(?<!\bour\s)(?<!\byour\s)(?<=[a-z]\s)"
                           rf"(?:{_TOMORROW}|{_WD}(?:\s+(?:and|&)\s+{_WD})?)(?=\s+(?!(?:at|by|to|in|on|for|about|with|from|before|after|around|and|or|as|because|please|if|when|so|via|regarding|"
                           rf"morning|afternoon|evening|night|noon|midnight|early|late|itself|sharp|remind|every|each|{_HOUR}|half|quarter|{_MONTH_RE.replace('?P<mon>', '?:')})\b)[a-z]{{2,}})")
    if t.take(rf"\b(?:on\s+)?(?:the\s+)?(?:\d(?:st|nd|rd|th)|first|second|third|fourth|last)\s+{_WD_ANY}(?:\s+of\b)?"
              r"|\b(?:the\s+)?(?:end\s+of\s+(?:the\s+|this\s+|next\s+)?(?:month|week|year)|(?:month|week|year)[\s-]end)\b|\bnext\s+day\b"):
        ask(_ASK_DAY)
    for pattern, offset in ((rf"\b(?:the\s+)?day\s+after\s+{_TOMORROW}\b", 2),
                            (rf"\b{_TOMORROW}(?:'s)?\b", 1),
                            (r"\btonight\b", 0), (r"\btoday\b", 0)):
        m = t.take(pattern, guard=True)
        if m:
            found["day_offset"], days_seen = offset, days_seen + 1
            if "tonight" in m.group(0).lower():
                found["part"] = "night"
    while (m := t.take(rf"\b(?:on\s+)?(?P<next>next\s+|this\s+|coming\s+)?(?P<wd>{_WD})\b"
                       rf"|(?:\b(?:on|this|coming|(?P<next2>next))\s+|(?<=\bme\s))(?P<wds>{_WD_SHORT})\b|(?<!\bin\s)\b(?P<wdt>{_WD_SHORT})\b(?=\s+(?:at\b|\d))", guard=True)):
        found["weekday"], days_seen = _weekday(m.group("wd") or m.group("wds") or m.group("wdt")), days_seen + 1
        found["next_weekday"] = (m.group("next") or m.group("next2") or "").strip().lower() == "next"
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
        elif found.get("weekday") == found["day"].weekday():  # "monday 11 january" is one day
            found.pop("weekday")
            found.pop("next_weekday")
            days_seen -= 1
    elif (m := t.take(r"(?:\bon\s+(?:the\s+)?|(?<=\bme\s)|^(?:the\s+)?)(?P<d>\d{1,2})(?:st|nd|rd|th)\b(?:\s+(?:of\s+)?this\s+month\b)?(?=\s*(?:$|[,.!?\x00]|at\b|to\b|by\b|\d|morning|evening|night))", guard=True)):
        found["day"], days_seen = _calendar_day(int(m.group("d")), None, None), days_seen + 1
        if not found["day"]:
            ask("That date doesn't exist. Which day did you mean?")
    if t.take(r"\b(?:on\s+)?\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|\bon\s+\d{1,2}\.\d{1,2}\b|\b\d{1,2}\.\d{1,2}\.\d{2,4}\b"):
        ask("Which date is that? Please use the month's name, for example \"5 March at 6 pm\".")
    if t.take(r"\b(?:next\s+(?:week|month|year)|(?:this|next|on\s+the)\s+weekend|(?:in|after)\s+(?:an?|\d+)\s+(?:months?|years?)"
              r"|on\s+(?:\w+\s+)?(?:birthday|anniversary|diwali|holi|eid|christmas|navratri|dussehra|uttarayan|new\s+year(?:'s)?(?:\s+(?:day|eve))?))\b"):
        ask(_ASK_DAY)
    if other_day and not days_seen and not repeating and "delta" not in found:
        ask("Should I remind you today, or on another day? Please say the day and the time.")
    if (days_seen or repeating) and any(not _NOT_A_TRIGGER.search(t.text[:m.start()]) for m in re.finditer(rf"\b(?:on\s+)?{date_re}", t.text, re.I)):
        days_seen += 1  # "exam on 5 jan, remind me on 4 jan"
    if "delta" in found and days_seen and found.get("day_offset") != 0 and not found.get("question"):
        ask(ASK_WHEN)  # "check the oven in 10 mins and call mom tomorrow"
    if days_seen > 1 and not repeating:
        ask("I can set one day at a time. Which day and time should I use for this one?")

    # Part of the day: "in the morning", "this evening", "tomorrow morning", "7 in morning", "morning 7 o'clock"
    early = r"(?:early\s+|late\s+)?"
    m = (t.take(rf"(?:\b(?:in\s+(?:the\s+)?|this\s+|at\s+)|\x00\s*){early}{_PART}\b")
         or t.take(rf"(?<=\d)\s+{early}{_PART}\b") or t.take(rf"(?<!good )\b{early}{_PART}(?=\s+(?:at\s+)?\d)")
         or (t.take(rf"\b{early}{_PART}\b") if bare else None))
    if m:
        found["part"] = m.group("part").lower()
        if re.match(r"\s*this", m.group(0), re.I):
            found["day_offset"] = 0

    # Clock times
    clocks: list[tuple[int, int, bool]] = []
    m = t.take(r"(?:\bat\s+|^\s*)(?P<h>1[3-9]|2[0-3])(?P<m>[0-5]\d)\b(?!\s*(?:rs|rupees|\w*meters?|people))")  # "at 1900"
    if m:
        clocks.append((int(m.group("h")), int(m.group("m")), True))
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
            g = m.groupdict()
            if (g.get("dir") or "").lower() == "to" and "minute" not in m.group(0).lower() and g["frac"].lower() not in ("half", "quarter"):
                first = int(_number(g["frac"]))
                if first not in (5, 10, 20, 25) or first + 1 == int(_number(g["h"])):  # "7 to 8 for a walk" is no 7:53
                    ask("What time exactly should I remind you?")
                    continue
            clocks.append(value)  # twice the same as well: "at 8 in the morning and at 8 in the evening"
            if "midnight" in (m.groupdict().get("word") or "").lower() and days_seen and found.get("part") != "night" and found.get("day_offset") != 0 and not repeating:
                ask(_ASK_MIDNIGHT)
    if bare and not clocks and "delta" not in found:
        m = re.fullmatch(rf"[\s\x00]*(?P<h>{_HOUR})(?:[.\s](?P<m>\d{{2}}|{_MIN_WORDS}))?[\s\x00.!?]*", t.text, re.I)
        value = _clock(m) if m else None
        if value:
            clocks.append(value)
            t.text = ""
    if not clocks and "delta" not in found and (days_seen or repeating or found.get("part")):
        # "alarm for tomorrow 6", "today evening 5 to call", "every evening 5 30"
        m = re.search(rf"\x00\s*(?P<h>{_HOUR})(?:[.:\s](?P<m>[0-5]\d))?(?=\s*(?:$|[,.!?\x00]|to\b))", t.text, re.I)
        if m and (value := _clock(m)):
            clocks.append(value)
            t.cut(m)
    if timer and len(clocks) == 1 and not re.search(r"\d\s*[ap]\.?m\b|\bat\b|o'?\s?clock|noon|night|half|quarter", text, re.I) and not found.get("part") and not days_seen:
        hour, minute, _ = clocks.pop()
        if minute:
            ask(ASK_LENGTH)  # "1:30" may be a length or a clock time
        else:
            found["number"] = hour
    if len(clocks) > 1:
        ask("I can set one time per reminder. Which time should I use for this one?")
    elif clocks:
        found["clock"] = clocks[0]
        if "delta" in found:
            if "day_offset" in found:
                found.pop("delta")
            else:
                ask(ASK_WHEN)

    # A second time we'd have to drop: "at 6 and 7", "8 in the morning and 8 at night", "in 1 hour wait 2 hours", "5:3 pm".
    hour = rf"{_HOUR}(?::\d\d)?"
    weak, strong = r"(?:(?:an?|one|timer|alarm|reminder|for|at|in|set|it|to)\b[\s,]*)*", r"(?:and|or|&|no|wait|then|but|maybe|actually|sorry|another|again|also)\b[\s,]*"
    if (re.search(rf"\x00[\s,]*{weak}{strong}(?:{weak}{strong})*{weak}{hour}\s*(?:$|[,.!?\x00]|(?:to|and|or|at\s+night|in\s+the|{_PART_WORDS}|[ap]\.?m|noon|{_UNIT[:-2]}|o'?clock)\b)"
                  rf"|\x00\s*,\s*{hour}\s*(?:$|(?:and|or)\b|,\s*{hour}\b)"
                  rf"|\b(?:at|for)\s+{_HOUR}\s*(?:,|and|or|&)\s*\x00"  # "for 6 and 7 am"
                  rf"|\d[:;]\s*\x00|\bat\s+\d{{1,2}}[:;]\d(?!\d)"
                  rf"|\b(?:and|then)\s+(?:another\s+)?(?:in\s+|after\s+)?{_NUM}\s*(?:sec(?:ond)?|min(?:ute)?|hour|hr)s?\b(?=\s*(?:$|for\b|to\b|timer\b))"  # "... and in 20 minutes to"
                  rf"|\x00.*\band\s+(?:on\s+)?(?:the\s+)?(?:\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTHS_ANY}|{_MONTHS_ANY}\s+\d{{1,2}})\b", t.text, re.I)
            or re.search(
                rf"(?<!good )\b(?P<one>{_PART_WORDS})\b.*?\b(?:and|or|&)\s+(?:also\s+)?(?:at\s+|in\s+the\s+|the\s+)?(?:{hour}\s+(?:at\s+|in\s+the\s+)?)?(?!(?P=one)\b)(?:{_PART_WORDS})\b(?=\s*(?:$|[,.!?]|at\b|to\b|\d))", text, re.I)
            or re.search(rf"\d\s*[ap]\.?m\b.*?\band\s+(?:also\s+)?in\s+the\s+(?:{_PART_WORDS})\b", text, re.I)):
        ask(_ONE_TIME_EACH if "delta" not in found else ASK_LENGTH if timer else ASK_WHEN, resumable="delta" in found)

    # A second occasion in words: "at 9 am and at night", "tomorrow and the day after", "in 10 minutes and in half an hour".
    meal = r"(?:bed(?:\s?time)?|sleep(?:ing)?|lunch|dinner|breakfast|school|work|office)"
    if (re.search(rf"\b(?:and|then|also|plus|&)\s+(?:(?:also|then|again)\s+)*(?:at\s+(?:night|noon|bedtime)|(?:before|after)\s+{meal}|(?:on\s+)?the\s+(?:next\s+)?day(?:\s+after)?"
                  rf"|(?:in|after)\s+(?:{_DUR})" + ("" if repeating else rf"|(?:on\s+)?{_WD}|{_TOMORROW}|tonight") + r")\b", text, re.I)
            or ("delta" in found and re.search(rf"\b(?:in|after)\s+{_DUR}", t.text, re.I))):
        ask(_ONE_TIME_EACH if "delta" not in found else ASK_LENGTH if timer else ASK_WHEN, resumable="delta" in found)

    # Time words nobody claimed mean we may have misunderstood: ask, don't guess.
    loose = [m for m in re.finditer(r"[a-z']+", t.text, re.I) if not _NOT_A_TRIGGER.search(t.text[:m.start()])]
    names = [m.group(0).lower() for m in loose]
    if (any(get_close_matches(n, WEEKDAYS + ["tomorrow"], 1, 0.8) for n in names if len(n) > 4)
            or re.search(rf"\b(?:every|each)\s+(?:\w+\s+)?(?:week|month|year|day|night|morning|evening|hour|minute|{_WD_ANY})\b"
                         r"|\b(?:fortnight|weekends?|january|february|april|june|july|august|september|october|november|december)\b"
                         r"|\b\d{1,2}(?:st|nd|rd|th)\b(?=\s*(?:$|[,.!?\x00]|(?:of|this|and|at|to)\b))", t.text, re.I)):
        ask("I'm not sure about the day. Please say it like \"on Monday at 6 pm\" or \"every Monday and Friday at 6 pm\".")
    found["vague"] = not found.get("part") and bool(re.search(rf"(?<!good )\b{_PART}\b", t.text, re.I))
    return Parsed(timer=timer, **found), t.rest()


def _weekdays_in(text: str) -> set[int]:
    return {_weekday(n) for n in re.findall(rf"\b({_WD_SHORT})", text, re.I)}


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

_FILLER = re.compile(r"^(?:(?:um+|uh+|hey|hi|ok|okay|so|please|just|covemind|jarvis|and|then|also|can you|could you|ist|again|of|"
                     r"would you|will you|i need to|i have to|i must|i want to|i've got to|i gotta|to|that|about)\b[\s,:.-]*)+", re.I)
_TRIGGER = re.compile(r"\b(?:remind\s+me|don'?t\s+let\s+me\s+forget|wake\s+me(?:\s+up)?)\b", re.I)
_TIMER = re.compile(
    rf"^(?!(?:the|my)\b)(?:(?:set|start|create|add|make|put|begin|run|schedule|give|i\s+need|i\s+want|need)\s+(?:me\s+)?(?:up\s+|on\s+)?)?"
    rf"(?:(?:(?:an?|my|another)\s+[a-z]+(?=\s+(?:timer|alarm)\b)|an?|one|another|the|my|new|quick|daily|repeating|recurring|{_DUR}(?:[\s-]+[a-z]+)?)[\s-]+){{0,5}}?(?:(?:countdown|cooking|egg|pomodoro|study|break|tea|workout|kitchen|daily)\s+)?"
    r"(?P<kind>timer|alarm|reminder)\b(?!\s+(?:app|application|script|program|function|component|widget|button|feature|page|email|code|in\s+(?:python|javascript|java|html|react|excel))\b)", re.I)
# Questions, memory recall and requests about existing reminders are not new reminders.
_NOT_NEW = re.compile(
    r"\bremind\s+me\s+(?:why|what|who|whose|how|where|which|when|whether|if)\b"
    r"|\b(?:forgot|failed|supposed)\s+to\s+remind\b|\b(?:do\s+not|don'?t(?!\s+forget\s+to\b)|never|stop|didn'?t|did\s+not|did\s+you|why)\b[^.]{0,20}\bremind"
    r"|^(?:how|why|what|who|explain|describe|tell\s+me|show|list|check|cancel|delete|remove|stop|clear|when)\b", re.I)


_OTHER_COMMAND = re.compile(r"^(?:add|put|open|check|search|find|play|send|write|translate|delete|show|get|give|summari[sz]e|create|type)\b", re.I)
# After the time: "a timer for 25 minutes and mute the volume", "call nani at 7 pm instead" (changes an earlier reminder).
_AND_A_COMMAND = re.compile(
    rf"(?:\d|[ap]\.?m\b\.?|\bminutes?|\bmins?|\bhours?|\b{_TOMORROW}|\btoday|\btonight|\b(?:{_PART_WORDS})|\b{_WD})\s*(?:instead\b(?!\s+of)"
    r"|(?:,|\band\b|\bthen\b)\s*(?:(?:and|then|also|please)\s+)*(?:(?:un)?mute|open|play|show|lock|turn|add|send|search|tell|start|close|shut)\b(?!\s+(?:an?\s+)?(?:\w+\s+)?(?:timer|alarm)\b))", re.I)
# Taken back in the same breath. Not "so i don't forget it" or "call jio and cancel it".
_TAKEN_BACK = re.compile(
    rf"(?:\bnever\s?mind|(?:[,.;]|\b(?:no|wait|actually|sorry)\b|\d|[ap]\.?m\b\.?|\bminutes?|\bhours?|\b{_TOMORROW}|\btoday|\btonight)[\s,.]*(?:(?:no|wait|actually|sorry|oh|ok|okay|please)\b[\s,.]*)*"
    r"(?:\bforget\s+(?:it|that)|\bcancel\s+(?:that|it)|\bscratch\s+that|\bleave\s+it|\b(?:stop|don'?t|no)\b))(?:\s+(?:please|thanks))?[\s.!]*$", re.I)
_EARLIER = re.compile(r"\b(?:actually|sorry|no|wait|make\s+it|i\s+mean)\b[\s,]*(?:an?|\w+|half\s+an)\s+(?:hours?|hrs?|minutes?|mins?)\s+(?:earlier|later|sooner)\b", re.I)
_TODO_NOTE = re.compile(r"^(?:add|put|write|note)\b[^:]*\b(?:list|to-?\s?dos?|notes?)\b\s*[:-]", re.I)


def has_second_job(text: str) -> bool:
    """"check the weather and remind me at 6": more than a reminder, so one rule can't do it all."""
    if _TODO_NOTE.match(text.strip()):
        return False  # "add to my to-do list: remind me to ..." is one to-do
    trigger = _TRIGGER.search(text)
    if (trigger or _TIMER.match(_FILLER.sub("", text))) and _AND_A_COMMAND.search(text):
        return True
    text = _FILLER.sub("", text) if not trigger else text
    before = _FILLER.sub("", text[:trigger.start()]) if trigger else ""
    if re.match(r"\W*(?:\w+\W+){0,3}?i(?:'ve\s+got\s+to|\s+have\s+to|\s+need\s+to|\s+must|\s+want\s+to|\s+gotta)\b", text, re.I) and before:
        # "i have to send the report at 5, remind me": the verb is the thing to remember
        return bool(re.search(r"\w\s+(?:and|then|also)\s+(?:please\s+)?$", before, re.I))
    return bool(re.search(r"\w\s+(?:and|then|also)\s+(?:please\s+)?$", before, re.I) or _OTHER_COMMAND.match(before)
                or re.search(r"\w\s*(?:,|\b(?:and|then))\s*(?:please\s+)?(?:set|start)\s+(?:an?\s+)?(?:\w+\s+)?(?:timer|alarm|reminder)\b", text, re.I))


# Where the reason or a story begins: "..., i have an exam tomorrow", "... because the test is on monday".
_NEW_CLAUSE = re.compile(r"[,;]|\.\s|\b(?:because|coz|cuz|bcoz|bcz|since)\b|\s(?=(?:i|we)(?:'m|'ve|'ll|\s+(?:have|am|are|will|need|must|got|gotta))\b)", re.I)
_TELLS = re.compile(r"\b(?:is|are|am|was|have|has|got|will|starts?|begins?|ends?|need|must|gotta|going|comes?|coming|leaves?|expires?)\b|'(?:s|m|ve|ll)\b", re.I)


def _day_of_something_else(clean: str, full: Parsed) -> Optional[tuple[Parsed, str]]:
    """
    "remind me at 8 pm to study, i have an exam tomorrow": tomorrow is the exam's day. Returns the request without
    that day, and its own words, when the day came only from the other clause and makes a difference.
    """
    if full.question or full.repeat_seconds is not None or not (full.day or full.day_offset or full.weekday is not None):
        return None
    start = _TRIGGER.search(clean) or _TIMER.match(clean)
    parts = [(clean[:start.start()], clean[start.start():])] if start and start.start() else []  # "i have a test tomorrow, remind me at 8 pm"
    parts += [(clean[m.end():], clean[:m.start()]) for m in list(_NEW_CLAUSE.finditer(clean))[:6] if start and m.start() >= start.end()]
    for story, request in parts:
        own, rest = parse_time(request, timer=full.timer)
        if not (own.clock or own.delta) or own.question or own.day or own.day_offset is not None or own.weekday is not None:
            continue
        other, words = parse_time(story)
        if other.clock or other.delta or not (other.day or other.day_offset or other.weekday is not None) or not _TELLS.search(words):
            continue
        own = replace(own, wake=bool(re.search(r"\bwake\s+me|\balarm\b", request, re.I)))
        if resolve(own).when != resolve(replace(full, wake=own.wake)).when:
            return own, rest
    return None


def parse_reminder(text: str) -> Optional[Parsed]:
    """Understand "remind me ...", "set a timer ...", "wake me up ...". None when it isn't one."""
    clean = re.sub(r"[’‘`]", "'", text).strip()
    body = _FILLER.sub("", clean)
    if not body or _NOT_NEW.search(body) or _TODO_NOTE.match(clean) or has_second_job(clean):
        return None
    trigger, timer = _TRIGGER.search(clean), _TIMER.match(body)
    if not trigger and not timer:
        return None

    kind = (timer.group("kind").lower() if timer else "")
    parsed, _ = parse_time(body, timer=kind == "timer" or bool(timer and re.match(rf"\s*(?:for\s+)?{_DUR}", body[timer.end("kind"):], re.I)))
    if trigger and not parsed.has_time and re.search(r"\bremind\s+me\s+(?:again\s+)?(?:about|of)\b", body, re.I):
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
    title = _tidy(after) or _tidy(re.sub(r"\s(?:is|are)[\s,.]*$", "", before))  # "my flight is on monday at 6, remind me ..."
    fallback = {"timer": "Timer", "alarm": "Alarm"}.get(kind) or ("Wake up" if wake else "Reminder")
    if _TAKEN_BACK.search(clean):
        parsed = replace(parsed, question="Okay, I haven't set anything.", resumable=False)
    elif _EARLIER.search(clean):  # "at 6 pm, actually 1 hour earlier"
        parsed = replace(parsed, question=ASK_WHEN)
    elif re.search(r"\b(?:kal(?!\s+ho\b)|parson?)\b", rest, re.I):  # yesterday or tomorrow? "at 5 pm kal", "kal exam tha, ..."
        parsed = replace(parsed, question="Should I remind you today or tomorrow, and at what time?")
    elif re.search(r"\bremind\s+me\b|(?:\bmin(?:ute)?s?|\bhours?|\banother|\bsecond|,|\band)\s+(?:an?\s+)?(?:timer|alarm)\b", after, re.I):
        parsed = replace(parsed, question=_ONE_TIME_EACH, resumable=False)  # two reminders in one sentence
    elif (own := _day_of_something_else(clean, parsed)):
        # "every day at 8 pm to study, exam is on monday" is clear without the day
        parsed = own[0] if own[0].repeat_days else replace(own[0], question="Should I remind you today, or on another day? Please say the day.")
        m = _TRIGGER.search(own[1])
        title = _tidy(own[1][m.end():]) if m else title
    return replace(parsed, title=title or fallback, wake=wake)


def _tidy(text: str) -> str:
    text = _FILLER.sub("", text.strip(" ,.;:!?-"))
    text = re.sub(r"(?:\s+|^)(?:please|for me|and|sharp|ist)$", "", text.strip(" ,.;:!?-"), flags=re.I)
    return text.strip(" ,.;:!?-")[:200]


_ANSWER_WORDS = re.compile(r"\b(?:ji|bhai|bro|yaar|maybe|no|thanks?|thank\s+you|you|actually|sorry|sir|then|that's|that|let's|lets|say|works|how|what|about|guess|think|would|be|good|fine|well|ist|of|from|starting|at|in|the|on|it|its|it's|is|make|set|do|ok|okay|yes|yeah|please|um+|uh+|for|around|"
                           r"about|sharp|i|mean|meant|said|time|one|o'?clock|early|late|every)\b", re.I)


def parse_answer(pending: Parsed, text: str) -> Optional[Parsed]:
    """Complete a pending reminder with a short answer such as "9 in the morning". None if it isn't one."""
    if pending.number and (m := re.fullmatch(rf"\W*(?:in\s+)?(?P<unit>seconds?|secs?|minutes?|mins?|hours?|hrs?)\b(?:\s+please)?\W*", text, re.I)):
        text = f"{pending.number} {m.group('unit')}"
    if pending.timer and (m := re.fullmatch(r"\W*(\d{1,3})(?:\s+please)?\W*", text)) and int(m.group(1)):
        return replace(pending, question=None, number=int(m.group(1)))
    if pending.question == _ASK_MIDNIGHT and (m := re.fullmatch(r"\W*(?:at\s+)?(?:the\s+)?(?:very\s+)?(start|beginning|end)(?:\s+of\s+(?:(?:the|that)\s+day|it))?(?:\s+please)?\W*", text, re.I)):
        return replace(pending, question=None, clock=(23, 59, True) if m.group(1).lower() == "end" else (0, 0, True))
    text = re.sub(r"^\W*(?:(?:around|about|maybe|by)\s+)+", "", text, flags=re.I)
    for hinglish, english in (("suba+h|subeh|subh|savere|savare", "morning"), ("sha+m|sanje", "evening"), ("raat|raate", "night"),
                              ("dopahar|dopaher|bapore", "afternoon"), ("kal|kaa?le", "tomorrow"), ("parson?", "day after tomorrow")):
        text = re.sub(rf"\b(?:{hinglish})\b(?:\s+(?:ko|me|mein))?", english, text, flags=re.I)
    text = re.sub(r"(\d)\s*ba?je\b", r"\1 o'clock", text, flags=re.I)
    # "the morning one" chooses; it is no 1 o'clock
    text = re.sub(rf"\b({_PART_WORDS}|[ap]\.?m\.?|noon|midnight)\s+one\b(?!\s*(?:o'|\d|[ap]\.?m\b|{_MIN_WORDS}))", r"\1", text, flags=re.I)
    text = re.sub(r"(\d+\s*(?:min(?:ute)?s?|hours?))\s+(?:baad|me|mein)\b", r"in \1", text, flags=re.I)
    m = re.fullmatch(rf"\W*(?:(?:it's|its|in|at|the)\s+)*{_AMPM}(?:\s+please)?\W*", text, re.I)
    if m and pending.clock and not pending.clock[2]:
        hour, minute, _ = pending.clock
        return replace(pending, question=None, vague=False,
                       clock=(hour % 12 + (12 if m.group("ap").lower().startswith("p") else 0), minute, True))
    answer, rest = parse_time(text, timer=pending.timer, bare=True)
    if not answer.has_time or _ANSWER_WORDS.sub("", rest).strip(" ,.;:!?-"):
        return None
    new = {k: v for k, v in vars(answer).items()
           if v is not None and v is not False and k not in ("title", "timer", "wake", "resumable")}  # 0 is Monday / today
    merged = replace(pending, **{"question": None, "number": None, "vague": False, **new}, resumable=answer.resumable)
    if any(k in new for k in ("day", "day_offset", "weekday")):  # a new day replaces the old one
        merged = replace(merged, **{k: new.get(k) for k in ("day", "day_offset", "weekday")},
                         next_weekday=bool(new.get("next_weekday")))
    if "delta" in new:
        merged = replace(merged, clock=new.get("clock"), part=new.get("part"))
    if "midnight" in text.lower() and not merged.question and merged.repeat_days is None and (merged.day or merged.day_offset or merged.weekday is not None):
        merged = replace(merged, question=_ASK_MIDNIGHT)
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
    if hour == 12:
        return f"Is that 12:{minute:02d} in the afternoon or 12:{minute:02d} at night?"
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
        if p.number:
            return Schedule(question=f"Is that {p.number} minutes, {p.number} seconds or {p.number} hours?")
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
    if extra and now.hour < 5 and day in (None, today) and datetime(today.year, today.month, today.day, hour, minute) > now:
        extra = 0  # said after midnight, "tonight at 1" is still to come in this night
    if days is not None:
        extra = 0  # "every day at 12 at night" is simply every midnight
        if not certain and p.wake:
            hour, certain = hour % 12, True
        if not certain:
            return Schedule(question=_ask_am_pm(hour, minute))
        # A second earlier, because "midnight on that day" itself counts
        start = max(now, datetime.combine(day, datetime.min.time()) - timedelta(seconds=1)) if day else now
        return Schedule(next_on_days(days, hour, minute, start), {"days": list(days)})

    def at(d: date, h: int) -> datetime:
        return datetime(d.year, d.month, d.day, h, minute) + timedelta(days=extra)

    if not certain and p.vague:
        return Schedule(question=_ask_am_pm(hour, minute))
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
        # real seconds, not clock times: the clock jumps an hour when summer time starts or ends
        missed = max(0, int(now.timestamp() - last.timestamp()) // step)
        return datetime.fromtimestamp(last.timestamp() + step * (missed + 1))
    return next_on_days(repeat["days"], last.hour, last.minute, now)


# What the user wrote in this and the last few messages while the AI is answering; None for the built-in rules.
user_words: ContextVar[Optional[str]] = ContextVar("user_words", default=None)
# While the AI answers: why the last reminder was not set. Empty once one is set; None outside an AI answer.
not_set: ContextVar[Optional[list]] = ContextVar("not_set", default=None)
# The request a built-in question was about, when the answer goes to the AI ("remind me to call nani" -> "subah saat baje").
earlier_words: ContextVar[str] = ContextVar("earlier_words", default="")

_HOUR_WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)} | {
    "noon": 12, "midday": 12, "midnight": 12}
_CLOCK_UNIT = re.compile(r"(?:\b|\d)(?:ba?je?|bajkar|ba[dj]kar|vag[ey]+|vagya|o'?clock)\b|बजे|વાગ", re.I)
_LENGTH_UNIT = re.compile(r"(?:\b|\d)(?:sec(?:ond)?s?|min(?:ute)?s?|minat|minit|mnts?|h(?:ou)?rs?|hourly|g[ha]+nt[aeo]n?|kalaa?k|di?n|days?|(?<!next )weeks?|(?<!agle )(?<!agale )(?<!aavta )hafte)\b"
                          r"|घंट|घण्ट|मिनट|मिनिट|दिन|કલાક|મિનિટ|દિવસ", re.I)
_HALF_OF_DAY = re.compile(  # "subah", "shaam", "savare", "sanje" ... in the spellings people use
    r"\d\s*[ap]\.?\s?m\b|(?<!\bi )\b(?:a\.?m|p\.?m)\b|\b(?:morn\w*|moring|mrn\w*|mng|sub+h?a+h?|subhe|subeh|subh|su?bah|sbh|bhor|s[au]v[ae]+re?|saw[ae]re?|tadke"
    r"|evening|evenin|evng|evning|eveing|eve|sha*m|sa+nje?|(?:mid|to)?night|nite|tonite|raat\w{0,4}|rat|ratko|after\s?no+n|aft?r?no+n|noon|do?p[ae]h[ae]?r|dupahar|bapor\w*"
    r"|wake|u[ta]h?a\s?(?:dena|dijiye|do|djo|dejo|jo)|uthadjo|jaga\w*)\b"
    r"|(?<![\d:.])(?:0\d|1[3-9]|2[0-3])(?:[:.][0-5]\d\b|(?:[0-5]\d)?\s*(?:ba?je|hrs|hours)\b)"
    r"|सुबह|सवेरे|तड़के|शाम|रात|दोपहर|સવાર|સાંજ|રાત|બપોર", re.I)


# Hindi and Gujarati numbers from ten up: "pandar minit" (15) became 5 minutes. The small ones are everyday words ("do", "be").
_BIG_NUMBERS = {10: "d[au]s", 11: "gyarah?|agiyar", 12: "barah", 15: "pandh?rah?|pandh?ar", 20: "bees|bis|vees|vis", 25: "pach[ie]+s", 30: "tees|tis|tr[ie]+s",
                40: "chal[ie]+s", 45: "pa[iy]n?tal[ie]+s|pistal[ie]+s", 50: "pacha+s"}
_BIG_WAIT = [(n, re.compile(rf"\b(?:{words})\s+(?:(min(?:ute)?s?|minat|minit|mnts?)|h(?:ou)?rs?|g[ha]+nt[aeo]n?|kalaa?k)\b", re.I)) for n, words in _BIG_NUMBERS.items()]


def has_hinglish_time(text: str) -> bool:
    """Time words the built-in rules don't read: "kal subah 7 baje"."""
    return bool(re.search(r"\b(?:kal(?!\s+ho\b)|parson?|aaj|suba+h|savere|sha+m|raat|dopahar|baad|savare|sanje|kaa?le)\b", text, re.I) or _CLOCK_UNIT.search(re.sub(r"o'?clock", "", text)))


def _said_hours(said: str) -> set[int]:
    """Every clock hour (1-12) the words could mean: "1830", "6:15", "nine"."""
    hours = {_HOUR_WORDS[w] for w in re.findall(r"[a-z]+", said.lower()) if w in _HOUR_WORDS}
    for digits in re.findall(r"\d{1,4}", said):
        n = int(digits)
        for hour in {n, n // 100} if n >= 100 else {n}:
            if hour <= 24:
                hours.add(hour % 12 or 12)
    return hours


def question_if_ai_guessed(schedule: Schedule, when: str) -> Optional[str]:
    """The question to ask when the AI filled in a time, or a morning/evening, that the user never said."""
    said = user_words.get()
    said = said and re.sub(r"\b(?:good\s+(?:morning|afternoon|evening|night)|gm|gn)\b", "", said, flags=re.I)  # a greeting is no time
    if said is None or schedule.question or not schedule.when:
        return None
    # "in 2 hours" is a wait; "in 7 days at 10 am" names an hour, which must be the user's.
    waiting = not when.strip() or (re.match(r"\s*(?:in|after)\s+(?!the\b)", when, re.I) and not re.search(r"\bat\b|\d\s*[ap]\.?m\b|\d:\d", when, re.I))
    if waiting or "seconds" in (schedule.repeat or {}):
        if units := _LENGTH_UNIT.findall(said):
            for n, pattern in _BIG_WAIT:
                # With a second unit ("ek ghanta pandar minit") the number alone is not the whole length.
                if len(units) == 1 and (m := pattern.search(said)):
                    wanted = n * (60 if m.group(1) else 3600)
                    got = (schedule.repeat or {}).get("seconds") or (schedule.when - now_local()).total_seconds()
                    if abs(got - wanted) > 90:
                        return f'"{m.group()}" means {n} {"minutes" if m.group(1) else "hours"}. Use that in `when`.'
            return None
        return "Put the user's own time words in `when`; don't calculate." if _CLOCK_UNIT.search(said) or _HALF_OF_DAY.search(said) else ASK_WHEN
    # "buy 3 apples" is no reason for 9 o'clock. ("paune 7" is 6:45, so the next hour counts as well.)
    hours, hour = _said_hours(said), schedule.when.hour % 12 or 12
    if hour not in hours and not (schedule.when.minute >= 30 and hour % 12 + 1 in hours) and not _CLOCK_UNIT.search(said):
        return ASK_WHEN
    # As for the built-in rules: today "at 6" is the next 6 o'clock, on another day it is unclear.
    if (schedule.when.date() == now_local().date() and not schedule.repeat) or _HALF_OF_DAY.search(said):
        return None
    return _ask_am_pm(hour, schedule.when.minute)


def next_step(problem: str) -> str:
    """What the AI should do when its reminder was not set: pass a question on, or correct its own time."""
    return "Call this tool again with the right time." if "`when`" in problem else "Ask the user this now. Don't try another time yourself."


def correct_promise(reply: str) -> str:
    """What to add when the AI says "I'll remind you" although no reminder was set and it asks nothing."""
    problem = (not_set.get() or [None])[0]
    if not problem or "?" in reply:
        return ""
    return "\n\nNo reminder is set yet. " + (ASK_WHEN if "`when`" in problem else problem)


def read_when(text: str) -> Schedule:
    """Resolve the `when` text given to the reminder tool (our own format or the AI's wording)."""
    text = (text or "").strip()
    try:
        # Not "...Z": usually the AI's sloppy way of writing local time, hours off outside the UK.
        exact = datetime.fromisoformat(text) if len(text) > 10 and not text.upper().endswith("Z") else None
    except ValueError:
        exact = None
    if exact:
        if exact.tzinfo:
            exact = exact.astimezone().replace(tzinfo=None)
        if exact <= now_local():
            return Schedule(question=f"{describe(exact)} has already passed. When should I remind you?")
        return Schedule(exact)
    # Counting back is done here: the AI often kept the event's own day, which is too late.
    if m := re.match(rf"(?P<back>{_DUR}|(?:the\s+|{_NUM}\s+|one\s+)?(?:day|night|week)s?)\s+before\s+(?:the\s+)?(?=\S)", text, re.I):
        event = read_when(text[m.end():])
        if event.question or event.repeat:
            return Schedule(question=ASK_DAY_ITSELF)
        back = _duration(re.sub(r"^(?:the\s+)?(?=[a-z]+$)", "1 ", m.group("back"), flags=re.I).replace("night", "day"))
        when = event.when - back
        return Schedule(when) if when > now_local() else Schedule(question=f"{describe(when)} has already passed. When should I remind you?")
    parsed, rest = parse_time(text, bare=True)
    if not parsed.question and _ANSWER_WORDS.sub("", rest).strip(" ,.;:!?-"):
        parsed = replace(parsed, question=ASK_WHEN)  # part of it wasn't understood
    if parsed.question == ASK_WHEN and has_hinglish_time(text):
        return Schedule(question='Write `when` in English words, for example "tomorrow at 6:45 pm".')  # the AI passed the user's Hinglish on
    return resolve(parsed)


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
