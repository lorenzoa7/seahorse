"""The week: reads the day cards of `1. 🎯 Intention/Week/<year>-W<nn>.md` and moves what was left behind.

Each card is the day of the date in its title (dd/mm), or of its day name, or of its place in the file. The
titles can be in English, Portuguese or Spanish, folded (`[!day]-`) and with text after the totals. Code writes
the titles again, with the totals, in the user's language.

A task with no due date that was not done on its day is never "late". Every morning the model looks at the life of
the user and decides where it goes (`replan.py`). The code here keeps the limits, and decides alone only when the
model did not: the next day with room, or out of the week, as an open task for the next plan. A day can have less
room than the others, down to none: the number after "of" in its title says it.

The size of a task is its estimate in hours, or its points (`config.MEASURE`). Everything here is code, without a model.
"""
import json
import logging
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import cache
from pathlib import Path

from . import config, i18n, notes, tasks, vault

log = logging.getLogger(__name__)

TITLE = re.compile(r"^>\s*\[!day\]([+-]?)(.*)$", re.I)
ITEM = re.compile(r"^>\s*[-*+] \[([ xX])\] (.*)$")
DATE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)")
GROUP = re.compile(r"\(([^()]*)\)")
HOURS = r"h|hr|hrs|hour|hours|hora|horas"
MINUTES = r"m|min|mins|minute|minutes|minuto|minutos"
DURATION = re.compile(rf"(\d+(?:[.,]\d+)?)\s*(?:{HOURS})\s*(?:(\d+)\s*(?:{MINUTES})?)?|(\d+)\s*(?:{MINUTES})", re.I)
REVIEW = ["> [!review]- Review", "> - Planned:", "> - Done:", "> - Estimated vs actual:", "> - Postponed:"]
# Tasks that left a week this many times are not brought into the next week by code: the Planner asks about them.
POSTPONED_LIMIT = 3
# A task whose day passed this many times, not done, leaves the week: Seahorse asks about it, and pushes it no more.
SLIP_LIMIT = 3
POINT_WORDS = r"pts?|points?|pontos?|puntos?"
POINTS = re.compile(rf"(\d{{1,2}})\s*(?:{POINT_WORDS})", re.I)


def minutes(text: str) -> int:
    """"2h", "1h30", "1h 30m", "1.5h", "90 min" or "~15m?" in minutes. Zero when it is not a duration."""
    m = DURATION.fullmatch(text.strip().lstrip("~≈").rstrip("?").strip())
    if not m:
        return 0
    return round(float(m[1].replace(",", ".")) * 60) + int(m[2] or 0) if m[1] else int(m[3])


def duration(total: int) -> str:
    hours, rest = divmod(total, 60)
    if not hours:
        return f"{rest}m" if rest else "0h"
    return f"{hours}h{rest:02d}" if rest else f"{hours}h"


def by_points() -> bool:
    return config.MEASURE == "points"


def points(text: str) -> int:
    """"2 pts", "2 pontos" or "~2 pts?" as a number. Zero when it is not a number of points."""
    m = POINTS.fullmatch(text.strip().lstrip("~≈").rstrip("?").strip())
    return int(m[1]) if m else 0


def points_of(estimate: int) -> int:
    """The points of a task that has only a time: 1 up to 30 minutes, 2 up to 2 hours, 3 above."""
    return 1 if estimate <= 30 else 2 if estimate <= 120 else 3


def amount(total: int) -> str:
    """A size in the measure of the user: "1h30", or "3 pts"."""
    return (f"{total} pt" if total == 1 else f"{total} pts") if by_points() else duration(total)


def read_amount(text: str) -> int | None:
    """A size written in the measure of the user, such as "2h" or "2 pts". None when it is something else, such as
    hours when the user counts in points. "0h" and "0 pts" are zero, not None."""
    text = str(text).strip().lstrip("~≈").rstrip("?").strip()
    if by_points():
        m = POINTS.fullmatch(text)
        return int(m[1]) if m else int(text) if re.fullmatch(r"\d{1,2}", text) else None
    return minutes(text) if DURATION.fullmatch(text) else 0 if text == "0" else None


def daily() -> int:
    """What fits in a normal day, in the measure of the user."""
    return config.DAILY_POINTS if by_points() else minutes(config.DAILY_CAPACITY) or 240


def size(estimate: str, own_points: str = "") -> int:
    """The size of a task from the `estimate` and the `points` of its note."""
    time = minutes(estimate)
    if not by_points():
        return time
    found = re.match(r"\d{1,2}", str(own_points).strip())
    return int(found[0]) if found else points_of(time)


def is_size(text: str) -> bool:
    return bool(minutes(text) or points(text))


def _estimate(text: str) -> re.Match | None:
    """The last group in parentheses that is a size, such as `(1h 30m)` in `[[Task]] (1h 30m) ⚠️ due Thu`."""
    found = [m for m in GROUP.finditer(text) if is_size(m[1])]
    return found[-1] if found else None


@dataclass
class Item:
    line: str
    done: bool
    text: str
    fallback: int = 0  # the `estimate` of the task note, when the line has none
    points: int = 0  # the `points` of the task note

    @property
    def name(self) -> str:
        """The task note's name if the line is a link. Otherwise the text without the estimate."""
        found = notes.links(self.text)
        if found:
            return found[0]
        m = _estimate(self.text)
        return " ".join((self.text[:m.start()] + self.text[m.end():]).split()) if m else self.text.strip()

    @property
    def minutes(self) -> int:
        m = _estimate(self.text)
        return (minutes(m[1]) if m else 0) or self.fallback

    @property
    def size(self) -> int:
        """What it takes from the room of its day: minutes, or points."""
        if not by_points():
            return self.minutes
        m = _estimate(self.text)
        return (points(m[1]) if m else 0) or self.points or points_of(self.minutes)

    def relabel(self) -> str:
        """The line with its size in the measure of the user, after the user changed from hours to points or back."""
        m = _estimate(self.text)
        if not m or bool(points(m[1])) == by_points():
            return self.line
        new = f"({amount(self.size)})" if self.size else ""
        text = self.text[:m.start()] + new + self.text[m.end():]
        return self.line[:len(self.line) - len(self.text)] + (text if new else " ".join(text.split()))


@dataclass
class Day:
    label: str
    day_month: str
    capacity: int
    date: date
    lines: list[str] = field(default_factory=list)
    fold: str = ""
    extra: str = ""  # text after the totals in the title, kept as it is
    estimates: dict = field(default_factory=dict, repr=False)

    @property
    def items(self) -> list[Item]:
        found = []
        for line in self.lines:
            m = ITEM.match(line)
            if m:
                item = Item(line, m[1] != " ", m[2])
                item.fallback, item.points = self.estimates.get(item.name, (0, 0))
                found.append(item)
        return found

    def total(self, work: set[str]) -> int:
        return sum(i.size for i in self.items if i.name not in work)

    def title(self, work: set[str]) -> str:
        """The title in the user's language, such as `> [!day] Seg 05/10 · 1h de 4h`. The date stays dd/mm."""
        label = i18n.words("days_short")[self.date.weekday()].capitalize()
        total = str(self.total(work)) if by_points() else duration(self.total(work))  # "3 of 4 pts", "1h of 4h"
        title = f"> [!day]{self.fold} {label} {self.date:%d/%m} · {total} {i18n.t('week.of')} {amount(self.capacity)}"
        return f"{title} {self.extra}" if self.extra else title

    def add(self, line: str) -> None:
        """Adds a task line after the last line of the card that is inside the callout."""
        inside = [i for i, text in enumerate(self.lines) if text.startswith(">")]
        self.lines.insert(inside[-1] + 1 if inside else 0, line)


@dataclass
class Week:
    path: Path
    before: list[str]
    days: list[Day]
    after: list[str]

    def text(self, work: set[str]) -> str:
        parts = list(self.before)
        for day in self.days:
            parts += [day.title(work), *day.lines, ""]
        return "\n".join(parts + self.after)

    def day(self, when: date) -> Day | None:
        return next((d for d in self.days if d.date == when), None)


# ---- reading --------------------------------------------------------------------------------------------

def _plain(word: str) -> str:
    """A word to compare day names: lowercase, without accents, without "-feira" and the final dot."""
    word = unicodedata.normalize("NFKD", word.lower()).encode("ascii", "ignore").decode()
    return word.strip(".,:;").removesuffix("-feira")


@cache
def _day_names() -> dict[str, int]:
    """Every day name of every language, short and long, to its weekday: "qua" → 2."""
    found = {"tues": 1, "thur": 3, "thurs": 3}
    for language in i18n.LANGUAGES:
        for key in ("days_short", "days_long"):
            for number, name in enumerate(i18n.words(key, language)):
                found[_plain(name)] = number
    return found


@cache
def _totals() -> re.Pattern:
    """`1h of 4h`, `30m de 4h` or `1h/4h`, with the connector words of every language."""
    words = sorted({i18n.t("week.of", language) for language in i18n.LANGUAGES}, key=len, reverse=True)
    connector = "|".join(re.escape(w) for w in words)
    return re.compile(rf"(\d[^\s/]*)\s*(?:(?<=\s)(?:{POINT_WORDS})\s*)?(?:(?<=\s)(?:{connector})(?=\s)|/)\s*"
                      rf"(\d[\dhHmM.,]*(?:\s*(?:{POINT_WORDS})\b)?)", re.I)


@dataclass
class _Card:
    fold: str
    rest: str
    body: list[str]
    number: int  # line number in the file

    def parts(self, monday: date) -> tuple[date | None, date | None, bool]:
        """The day of its date and the day of its name, in this week. And if the title has a date at all."""
        dates = [monday + timedelta(days=i) for i in range(7)]
        m = DATE.search(self.rest)
        by_date = None
        if m:
            a, b = int(m[1]), int(m[2])
            by_date = next((d for d in dates if (d.day, d.month) == (a, b)), None) \
                or next((d for d in dates if (d.month, d.day) == (a, b)), None)  # 10/05 for an English user
        words = re.findall(r"[^\s\d·/|:,()\[\]]+", self.rest[:m.start()] if m else self.rest)
        number = _day_names().get(_plain(words[0])) if words else None
        return by_date, (dates[number] if number is not None else None), bool(m)

    def _name_end(self) -> int | None:
        """Where the day name of a title with no date ends, such as after "Tuesday". None with no day name."""
        m = re.search(r"[^\s\d·/|:,()\[\]]+", self.rest)
        return m.end() if m and _plain(m[0]) in _day_names() else None

    def _totals(self) -> tuple[re.Match | None, int]:
        """The totals, and where the text after the date (or the day name) starts."""
        found = DATE.search(self.rest)
        if found:
            return _totals().search(self.rest, found.end()), found.end()
        name = self._name_end()
        return _totals().search(self.rest), len(self.rest) if name is None else name

    def capacity(self) -> int | None:
        """The room of the day in its title. Zero is a day with no room; None is a title that does not say it."""
        m, _ = self._totals()
        return read_amount(m[2]) if m else None

    def extra(self) -> str:
        """The text after the totals, such as a note the user wrote in the title. With no totals, the text after the
        date, or after the day name: "Tuesday - dentist day" keeps "dentist day"."""
        m, start = self._totals()
        if m:
            return self.rest[m.end():].strip()
        tail = self.rest[start:].strip().strip("·-–—:").strip()
        return "" if is_size(tail) or tail == "0h" else tail


def _tidy(lines: list[str]) -> list[str]:
    """No blank line at the start or the end of a card, and never two in a row."""
    out: list[str] = []
    for line in lines:
        if not line.strip():
            if out and out[-1].strip():
                out.append("")
            continue
        out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return out


def _split(text: str) -> tuple[list[str], list[_Card], list[str]]:
    """The text before the first card, the cards, and the part after them: the first callout that is not a
    day, or a heading. Free text between cards stays in the card above it."""
    before, cards, after = [], [], []
    for number, line in enumerate(text.split("\n"), 1):
        title = TITLE.match(line)
        if title:
            if after and cards:  # a card after other text: that text stays with the card before it
                cards[-1].body += after
                after = []
            cards.append(_Card(title[1], title[2].strip(), [], number))
        elif not cards:
            before.append(line)
        elif after or line.startswith(("> [!", "#")):
            after.append(line)
        else:
            cards[-1].body.append(line)
    return before, cards, after


def _assign(cards: list[_Card], monday: date) -> tuple[list[date | None], dict[int, date]]:
    """The date of each card, and the cards that repeat a day and join the card of that day.

    1. A date that agrees with the day name, or with no day name. 2. A date with another day name: the date if
    it is free, else the day name. 3. Only a day name. 4. Nothing readable: the next free day in the file."""
    dates = [monday + timedelta(days=i) for i in range(7)]
    parts = [c.parts(monday) for c in cards]
    owner: list[date | None] = [None] * len(cards)
    joins: dict[int, date] = {}
    taken: set[date] = set()

    def take(i: int, day: date | None) -> bool:
        if day is None or day in taken:
            return False
        taken.add(day)
        owner[i] = day
        return True

    for i, (by_date, by_label, _) in enumerate(parts):
        if by_date and by_label in (None, by_date) and not take(i, by_date):
            joins[i] = by_date
    for i, (by_date, by_label, _) in enumerate(parts):
        if by_date and by_label and by_label != by_date and not take(i, by_date) and not take(i, by_label):
            joins[i] = by_date
    for i, (by_date, by_label, _) in enumerate(parts):
        if not by_date and by_label and not take(i, by_label):
            joins[i] = by_label
    for i, (by_date, by_label, _) in enumerate(parts):
        if by_date or by_label:
            continue
        previous = next((owner[j] for j in range(i - 1, -1, -1) if owner[j]), monday - timedelta(days=1))
        free = [d for d in dates if d > previous and d not in taken] or [d for d in dates if d not in taken]
        if not (free and take(i, free[0])):
            joins[i] = max(previous, monday)
    return owner, joins


def _capacity(before: list[str]) -> int:
    for line in before:
        if line.startswith("daily_capacity:"):
            found = read_amount(line.split(":", 1)[1].strip().strip("\"'"))
            if found:
                return found
    return daily()


def _estimates() -> dict[str, tuple[int, int]]:
    """The minutes and the points of each task note, for the lines that do not say their size."""
    return {t.name: (minutes(str(t.fm.get("estimate", ""))), t.count("points")) for t in tasks.all_tasks()}


def parse(text: str, path: Path, monday: date, estimates: dict | None = None) -> Week | None:
    """A week from the text of its file. None when it has no day card. A day with no card gets an empty one,
    so the week always has its seven days, in order."""
    before, cards, after = _split(text.replace("\r\n", "\n"))
    if not cards:
        return None
    estimates = _estimates() if estimates is None else estimates
    default = _capacity(before)
    owner, joins = _assign(cards, monday)
    days: dict[date, Day] = {}
    for card, when in zip(cards, owner):
        if when:
            room = card.capacity()
            days[when] = Day(card.rest.split(" ")[0] if card.rest else "", f"{when:%d/%m}",
                             default if room is None else room, when, _tidy(card.body), card.fold, card.extra(), estimates)
    for i, when in joins.items():
        days[when].lines = _tidy(days[when].lines + cards[i].body)
    for i in range(7):
        when = monday + timedelta(days=i)
        days.setdefault(when, Day(i18n.words("days_short")[i].capitalize(), f"{when:%d/%m}", default, when,
                                  estimates=estimates))
    return Week(path, before, [days[d] for d in sorted(days)], after)


def path_for(day: date) -> Path:
    return config.WEEKS / f"{vault.week_name(day)}.md"


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def read(day: date) -> Week | None:
    """The week that holds the day, or None when it has no file or no day card."""
    path = path_for(day)
    if not path.exists():
        return None
    return parse(path.read_text(encoding="utf-8"), path, _monday(day))


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def problems(path: Path) -> list[str]:
    """What is wrong with the day cards of a week file, for the lint and the Planner check. Empty when each of
    the seven days has one card with a readable date or day name."""
    m = re.fullmatch(r"(\d{4})-W(\d{2})", path.stem)
    try:
        monday = date.fromisocalendar(int(m[1]), int(m[2]), 1) if m else None
    except ValueError:
        monday = None
    if not monday:
        return ["the file name is not YYYY-Www, such as 2026-W41"]
    if not path.exists():
        return ["the file does not exist"]
    _, cards, _ = _split(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    if not cards:
        return ["no day card, such as `> [!day] Mon 05/10 · 0h of 4h`"]
    found, claims = [], Counter()
    for card in cards:
        by_date, by_label, has_date = card.parts(monday)
        if has_date and not by_date:
            found.append(f"line {card.number}: the date is not in this week")
        if not (by_date or by_label):
            found.append(f"line {card.number}: the card has no date or day name of this week")
        claims[by_date or by_label] += 1
    for i in range(7):
        day = monday + timedelta(days=i)
        label = f"{('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[i]} {day:%d/%m}"
        if not claims[day]:
            found.append(f"no card for {label}")
        elif claims[day] > 1:
            found.append(f"{claims[day]} cards for {label}")
    return found


def create_if_missing(day: date) -> Path:
    """Writes the week that holds the day, with empty cards, if it does not exist yet."""
    path = path_for(day)
    if path.exists():
        return path
    monday = _monday(day)
    days = [Day("", "", daily(), monday + timedelta(days=i)) for i in range(7)]
    before = ["---", "type: week", f"week: {vault.week_name(day)}", f"daily_capacity: {config.capacity()}", "---"]
    _write(path, Week(path, before, days, [*REVIEW, ""]).text(set()))
    return path


def check(name: str, when: date) -> bool:
    """Checks the open line of a task on the card of a day, as a tap in Obsidian does. `tasks.sync` then does the
    rest. False when the card has no open line of the task."""
    w = read(when)
    day = w.day(when) if w else None
    item = next((i for i in day.items if i.name == name and not i.done), None) if day else None
    if not item:
        return False
    day.lines[day.lines.index(item.line)] = item.line.replace("[ ]", "[x]", 1)
    _write(w.path, w.text(tasks.work_tasks()))
    return True


def _relabel(w: Week) -> None:
    for day in w.days:
        for item in day.items:
            if not item.done:
                day.lines[day.lines.index(item.line)] = item.relabel()


def refresh(today: date | None = None) -> bool:
    """Writes again the titles of the week that holds the day, with the totals computed in code, and puts the
    cards in order. The open lines get their size in the measure of the user. It changes the file only when
    something changed. True if it did."""
    w = read(today or datetime.now(config.TIMEZONE).date())
    if not w:
        return False
    _relabel(w)
    new = w.text(tasks.work_tasks())
    if new == w.path.read_text(encoding="utf-8").replace("\r\n", "\n"):
        return False
    _write(w.path, new)
    return True


# ---- moves ----------------------------------------------------------------------------------------------

@dataclass
class Move:
    name: str
    old: date | None  # None: it came from the open tasks
    new: date | None
    reason: str = ""  # why it left the week: "no room", "due later"… or the words of the model
    back: date | None = None  # out of the week until this day

    def __str__(self) -> str:
        days = i18n.words("days_short")
        target = days[self.new.weekday()] if self.new else f"out of the week, {self.reason or 'no room'}"
        return f"{self.name}: {days[self.old.weekday()] if self.old else 'open tasks'} → {target}"


ENGLISH_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def describe(move: Move, today: date) -> str:
    """One line in plain English for the morning prompt, such as `Book the doctor: Tuesday 06/10 → today`."""
    def day(when: date) -> str:
        return "today" if when == today else f"{ENGLISH_DAYS[when.weekday()]} {when:%d/%m}"
    old = day(move.old) if move.old else "the open tasks"
    if move.new:
        return f"{move.name}: {old} → {day(move.new)}" + (f" ({move.reason})" if move.reason else "")
    why = {"due later": "its due date is later", "no room": "no room in the week", "": "no room in the week",
           "postponed": f"postponed {POSTPONED_LIMIT} times, the Sunday plan asks about it",
           "not yet": "it cannot be done yet",
           "slipped": f"planned {SLIP_LIMIT} times or more and not done: ask whether it is done already, still "
                      "wanted, or cancelled"}
    until = f" until {day(move.back)}" if move.back else ""
    return f"{move.name}: {old} → out of the week{until} ({why.get(move.reason, move.reason)}); it waits in the open tasks"


def _state(name: str) -> Path:
    return config.STATE / name


def _load(name: str, empty):
    try:
        return json.loads(_state(name).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return empty


def _save(name: str, data) -> None:
    _state(name).parent.mkdir(parents=True, exist_ok=True)
    _state(name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def record_moves(moves: list[Move], when: datetime | None = None) -> None:
    """Keeps the moves for the morning summary. `take_moves` reads them."""
    if not moves:
        return
    when = when or datetime.now(config.TIMEZONE)
    saved = _load("moves.json", [])
    saved += [{"name": m.name, "old": m.old.isoformat() if m.old else None, "new": m.new.isoformat() if m.new else None,
               "back": m.back.isoformat() if m.back else None, "reason": m.reason, "at": when.isoformat(timespec="minutes")} for m in moves]
    _save("moves.json", saved)


def take_moves(today: date | None = None) -> list[Move]:
    """The moves recorded since the last call, and it forgets them. A task that moved more than once is one
    move, from its first day to its last. Moves older than a week are left out."""
    today = today or datetime.now(config.TIMEZONE).date()
    saved = _load("moves.json", [])
    _save("moves.json", [])
    by_name: dict[str, Move] = {}
    for m in saved:
        if (today - date.fromisoformat(m["at"][:10])).days > 7:
            continue
        old, new, back = (date.fromisoformat(m[key]) if m.get(key) else None for key in ("old", "new", "back"))
        first = by_name.get(m["name"])
        by_name[m["name"]] = Move(m["name"], first.old if first else old, new, m["reason"], back)
    return [m for m in by_name.values() if m.new != m.old]


def slips(note: tasks.Task | None, end: date) -> bool:
    """The day of a task passed and it was not done: that counts one `moved`. At SLIP_LIMIT the task is stuck, and
    Seahorse asks about it. A task due after this week was only early, so it does not count."""
    return bool(note and (note.planned or not note.due or note.due <= end))


def stuck(note: tasks.Task | None, today: date, end: date) -> bool:
    """Its day passed again and again: it leaves the week, and only the user brings it back, with a day. A task that
    is due this week stays."""
    return bool(note and note.count("moved") >= SLIP_LIMIT and not (note.due and note.due <= end)
                and not (note.planned and note.planned >= today))


def room_for(day: Day, item: Item, work: set[str]) -> bool:
    """A work task always fits. Any other task needs room, so a day with none takes nothing."""
    return item.name in work or (day.capacity > 0 and day.total(work) + item.size <= day.capacity)


def _target(item: Item, note: tasks.Task | None, ahead: list[Day], work: set[str], end: date) -> tuple[Day | None, str]:
    """Where an open task of a past day goes, and if none, why.

    - A due date until the end of this week: the first day with room up to the due date. With no room, or a
      due date that passed, it stays on today, even over the limit.
    - Otherwise: the first day with room, from today to Sunday. With no room it leaves the week.
    - Never on a day before its `not_before`."""
    def fits(day: Day) -> bool:
        return room_for(day, item, work)
    ahead = [d for d in ahead if not (note and note.waits(d.date))]
    if not ahead:
        return None, "not yet"
    due = note.due if note else None
    if due and due <= end:
        return next((d for d in ahead if d.date <= due and fits(d)), ahead[0]), ""
    target = next((d for d in ahead if fits(d)), None)
    return target, "" if target else ("due later" if due else "no room")


def count_field(note: tasks.Task, field_name: str) -> None:
    """Adds one to a counter of the task, in its note and in memory."""
    note.fm[field_name] = str(note.count(field_name) + 1)
    notes.set_field(note.path, field_name, note.fm[field_name])


def _move(item: Item, old: Day, note: tasks.Task | None, ahead: list[Day], work: set[str], end: date,
          other_week: bool, counted: set) -> Move | None:
    """Moves one open line of a past day, and counts it in the task note."""
    old.lines.remove(item.line)
    if slips(note, end) and (item.name, old.date) not in counted:
        counted.add((item.name, old.date))  # two sessions left on the same day are one slip
        count_field(note, "moved")
    if other_week and any(i.name == item.name and not i.done for d in ahead for i in d.items):
        target, reason = None, "in this week already"  # the Planner already put it in this week
    elif other_week and note and not note.due and note.count("postponed") + 1 >= POSTPONED_LIMIT:
        target, reason = None, "postponed"  # postponed again and again: the Planner asks about it
    elif stuck(note, old.date, end):
        target, reason = None, "slipped"
    else:
        target, reason = _target(item, note, ahead, work, end)
    if note is None and target is None and reason != "in this week already" and ahead:
        target, reason = ahead[-1], ""  # a line with no task note has no other home: it stays in the week, never lost
    if target:
        target.add(item.line)
    if note and not note.due and reason != "not yet" and (other_week or not target):
        count_field(note, "postponed")  # it left a week unfinished
    if reason == "in this week already":
        return None
    return Move(item.name, old.date, target.date if target else None, reason)


def task_line(note: tasks.Task) -> str:
    """The open line of a task in a day card, with its size."""
    estimate = str(note.fm.get("estimate", "")).strip()
    label = amount(size(estimate, note.fm.get("points", ""))) if by_points() else estimate
    return f"> - [ ] [[{note.name}]]" + (f" ({label})" if label else "")


def _place_planned(week: Week, by_name: dict, today: date) -> bool:
    """Puts each open task with `planned: <day>` on that day, once, when the day is today or later and the task
    is not in the week yet. The user chose the day, so it goes in even over the limit."""
    saved = _load("week.json", {}).get("placed", {})
    placed = {name: when for name, when in saved.items() if name in by_name}
    changed = False
    for note in by_name.values():
        day = week.day(note.planned) if note.planned and not note.done else None
        if not day or day.date < today or placed.get(note.name) == day.date.isoformat():
            continue
        placed[note.name] = day.date.isoformat()
        if any(i.name == note.name for d in week.days for i in d.items):
            continue  # already in the week, on that day or on another one the user chose
        day.add(task_line(note))
        changed = True
    if placed != saved:
        _save("week.json", {"placed": placed})
    return changed


def place(today: date) -> None:
    """Puts the tasks with a day that the user chose on that day, and writes the titles again. The open tasks of the
    days that passed stay where they are: the morning decides about them, with the model (`replan.py`)."""
    w = read(today)
    if not w:
        return
    _place_planned(w, {t.name: t for t in tasks.all_tasks()}, today)
    _relabel(w)
    new = w.text(tasks.work_tasks())
    if new != w.path.read_text(encoding="utf-8").replace("\r\n", "\n"):
        _write(w.path, new)


def reschedule(today: date | None = None) -> list[Move]:
    """Moves forward the open tasks of the days that passed, and records the moves for the morning summary. The model
    decides first (`replan.py`): this is for what it left, and for a day when it did not run.

    - On the first runs of a new week, the open lines of the week before come into this one too: the Planner
      plans on Sunday evening, before Sunday ends.
    - Where a task goes: see `_target`. A work task always fits.
    - Counters in the task note: `moved` + 1 when the day of a task passed (see `slips`), and at SLIP_LIMIT the
      task leaves the week; `postponed` + 1 when a task with no due date leaves a week unfinished.
    - A task with `planned: <day>` goes on that day: see `_place_planned`.
    - The titles of the cards are written again when their totals changed, as in `refresh`.
    """
    today = today or datetime.now(config.TIMEZONE).date()
    week = read(today)
    if not week:
        return []
    work = tasks.work_tasks()
    by_name = {t.name: t for t in tasks.all_tasks()}
    ahead = [d for d in week.days if d.date >= today]
    end = week.days[-1].date
    moves, previous_changed, counted = [], False, set()
    previous = read(today - timedelta(days=7))
    for w in (previous, week) if previous else (week,):
        for day in w.days:
            if day.date >= today:
                continue
            for item in [i for i in day.items if not i.done]:
                note = by_name.get(item.name)
                if note and note.done:
                    continue  # checked in the table: `tasks.sync` checks the line, it does not move
                move = _move(item, day, note, ahead, work, end, w is previous, counted)
                previous_changed |= w is previous
                if move:
                    moves.append(move)
                if note:  # the counters changed on disk: read the note again for its next line
                    by_name[note.name] = tasks.Task(note.path, notes.read(note.path)[0])
    _place_planned(week, by_name, today)
    if previous_changed:
        _write(previous.path, previous.text(work))
    new = week.text(work)  # also the titles: their totals stay right even when nothing moved
    if new != week.path.read_text(encoding="utf-8").replace("\r\n", "\n"):
        _write(week.path, new)
    if moves:
        record_moves(moves)
        log.info("week rescheduled: %s", "; ".join(str(m) for m in moves))
    return moves


# ---- git conflicts --------------------------------------------------------------------------------------

def _names(text: str) -> Counter:
    return Counter(Item(line, m[1] != " ", m[2]).name for line in text.split("\n") if (m := ITEM.match(line)))


def merge_conflict(path: Path, union: str, base: str, ours: str, theirs: str) -> str:
    """The text of a week file after a git conflict, made from the union of the lines of both sides.

    Each task keeps as many lines as the side that had more. Of the extra lines, an open line goes before a
    checked one, and a line that was already there in the base goes before a line that moved: so a check on
    the phone wins, and so does a move made by code. The titles are written again."""
    monday = date.fromisocalendar(*map(int, re.fullmatch(r"(\d{4})-W(\d{2})", path.stem).groups()), 1)
    estimates = _estimates()
    w = parse(union, path, monday, estimates)
    if not w:
        return theirs
    old = parse(base, path, monday, estimates) if base else None
    in_base = {(d.date, i.name) for d in old.days for i in d.items} if old else set()
    mine, phone = _names(ours), _names(theirs)
    for name in _names(union):
        found = [(day, item) for day in w.days for item in day.items if item.name == name]
        extra = len(found) - max(mine[name], phone[name], 1)
        order = sorted(range(len(found)), key=lambda k: (found[k][1].done, (found[k][0].date, name) not in in_base,
                                                         found[k][0].date))
        drop = set(order[:max(extra, 0)])
        for k in sorted(drop):
            day, item = found[k]
            at = day.lines.index(item.line)
            # A line that stays, later in the same day, takes the place of the one that goes.
            later = next((found[j][1] for j in range(k + 1, len(found)) if j not in drop and found[j][0] is day), None)
            if later and later.line != item.line:
                day.lines.pop(day.lines.index(later.line, at + 1))
                day.lines[at] = later.line
            else:
                day.lines.pop(at)
    return w.text(tasks.work_tasks())
