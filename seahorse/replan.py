"""The plan follows the life of the user. Every morning, and when something changes what the user can do, the model
reads the situation (where the user is, what is going on, how the days are) and decides where each task goes.

- `4. 🪞 Identity/Situation.md` is the picture of now and of the next weeks. The Integrator keeps it when a message
  changes it, the user can edit it, and this run brings it up to date before it plans.
- The model decides what makes sense: the room of each day, which task goes on which day, what waits and until when.
  It answers with JSON. It never writes the week: code puts the file back as it was, and applies the answer.
- Code decides when, and keeps the limits: no task on a day that passed, none that is not an open task, no day over its
  room, no day that the user chose and no appointment is changed, and no task before its `not_before`.
- With no answer from the model, `week.reschedule` decides alone, with the room that the days have.
"""
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import config, i18n, llm, notes, tasks, vault, week, week_image

log = logging.getLogger(__name__)

STATE = config.STATE / "replan.json"
LATE_MINUTES = 90  # with no morning run by then, such as a computer that was off, code moves the tasks alone
MOST_OPEN = 80  # the open tasks out of the week that the model sees
MOST_LINES = 15  # the moves that one message lists
FARTHEST = 366  # days: a `not_before` later than this is a mistake


def situation_path():
    return config.VAULT / "4. 🪞 Identity" / "Situation.md"


def _load() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _digest() -> str:
    """What the situation says, without its frontmatter and its History: a new date there changes nothing."""
    path = situation_path()
    if not path.exists():
        return ""
    body = re.split(r"(?m)^## History\s*$", notes.read(path)[1])[0]
    return hashlib.sha256(" ".join(body.split()).encode("utf-8")).hexdigest()


def remember(today: date) -> None:
    """The plan of this day follows the situation as it is now."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"day": today.isoformat(), "situation": _digest()}), encoding="utf-8")


def ran(today: date) -> bool:
    return _load().get("day") == today.isoformat()


def changed(today: date) -> bool:
    """The situation changed after the plan of today was made. Before the morning run it is not a change yet: that
    run reads the situation anyway."""
    return ran(today) and _load().get("situation") != _digest()


def late(moment: datetime) -> bool:
    """The morning run should have come already, and did not."""
    morning = max(config._hhmm(config.SCHEDULE["morning"]), config.QUIET_UNTIL)
    return not ran(moment.date()) and moment.hour * 60 + moment.minute >= morning + LATE_MINUTES


def situation_excerpt(limit: int = 1500) -> str:
    """The situation for a model that cannot read the vault, without its History."""
    path = situation_path()
    if not path.exists():
        return ""
    body = re.split(r"(?m)^## History\s*$", notes.read(path)[1])[0]
    return re.sub(r"\s*\^\[\[[^\]]*\]\]", "", body).strip()[:limit]


# ---- what the model sees ---------------------------------------------------------------------------------

@dataclass
class Board:
    """The week of today, the next one when it is planned, and the week before, for its open lines."""
    today: date
    weeks: list[week.Week]
    previous: week.Week | None
    by_name: dict[str, tasks.Task]
    work: set[str]

    @property
    def ahead(self) -> list[week.Day]:
        return [d for w in self.weeks for d in w.days if d.date >= self.today]

    @property
    def passed(self) -> list[week.Day]:
        return [d for w in ([self.previous] if self.previous else []) + self.weeks for d in w.days if d.date < self.today]

    @property
    def end(self) -> date:
        return self.weeks[0].days[-1].date

    def open(self, name: str) -> tasks.Task | None:
        note = self.by_name.get(name)
        return note if note and not note.done and not note.cancelled else None

    def left(self) -> list[tuple[week.Day, week.Item]]:
        """The open lines of the days that passed. A line of last week whose task is in this week already is old."""
        here = {i.name for d in self.ahead for i in d.items if not i.done}
        return [(d, i) for d in self.passed for i in d.items if not i.done and self.open(i.name)
                and not (d.date < self.weeks[0].days[0].date and i.name in here)]


def board(today: date) -> Board | None:
    this = week.read(today)
    if not this:
        return None
    following = week.read(today + timedelta(days=7))
    return Board(today, [this] + ([following] if following else []), week.read(today - timedelta(days=7)),
                 {t.name: t for t in tasks.all_tasks()}, tasks.work_tasks())


def _facts(note: tasks.Task, today: date, size: int = 0) -> str:
    """One task on one line: its size and every field that says when or where it can be done."""
    size = size or week.size(str(note.fm.get("estimate", "")), note.fm.get("points", ""))
    found = [week.amount(size) if size else "no size"]
    if note.due:
        found.append(f"happens on {note.due}: it stays there" if note.event else
                     f"due {note.due}" + (" (late)" if note.due < today else ""))
    if note.planned and note.planned >= today:
        found.append(f"{config.USER_NAME} chose {note.planned}: it stays there")
    if note.not_before and note.not_before > today:
        found.append(f"not before {note.not_before}")
    if str(note.fm.get("needs", "")).strip():
        found.append(f"needs: {str(note.fm['needs']).strip()}")
    if note.count("moved"):
        found.append(f"planned and not done {note.count('moved')} times")
    return " · ".join(found)


def _day_name(day: date) -> str:
    return f"{week.ENGLISH_DAYS[day.weekday()]} {day.isoformat()}"


def _cards(b: Board) -> str:
    lines = []
    for day in b.ahead:
        lines.append(f"{_day_name(day.date)}{' (today)' if day.date == b.today else ''} · room {week.amount(day.capacity)}, "
                     f"{week.amount(day.total(b.work))} planned")
        for item in day.items:
            note = b.open(item.name)
            if not item.done and note:
                lines.append(f"- {item.name} · {_facts(note, b.today, item.size)}" + (" · work" if item.name in b.work else ""))
            else:
                lines.append(f"- {item.name} · {'done' if item.done else 'a line of the user, it stays'}")
    return "\n".join(lines)


def _open_tasks(b: Board) -> str:
    """The open tasks out of the week, the nearest due date first."""
    there = {i.name for d in b.ahead for i in d.items} | {i.name for _, i in b.left()}
    found = [t for t in b.by_name.values() if b.open(t.name) and t.name not in there]
    found.sort(key=lambda t: (t.due or date.max, t.name.lower()))
    lines = [f"- {t.name} · {_facts(t, b.today)}" for t in found[:MOST_OPEN]]
    if len(found) > MOST_OPEN:
        lines.append(f"(and {len(found) - MOST_OPEN} more in `1. 🎯 Intention/Tasks/`)")
    return "\n".join(lines) or "none"


# ---- the answer of the model -----------------------------------------------------------------------------

@dataclass
class Plan:
    why: str = ""
    question: str = ""
    rooms: dict[date, int] = field(default_factory=dict)
    days: dict[date, list[str]] = field(default_factory=dict)
    out: dict[str, tuple[str, date | None]] = field(default_factory=dict)  # task → (why, the day it can come back)
    reasons: dict[date, str] = field(default_factory=dict)


def _line(value, limit: int = 200) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _name(value) -> str:
    return _line(value).strip("[]").split("|")[0].strip()


def _list(value) -> list:
    return value if isinstance(value, list) else []


def parse(text: str) -> Plan | None:
    """The plan in the answer. None when there is no JSON object with it. Bad entries are left out."""
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1]) if start != -1 else None
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not ("days" in data or "out" in data):
        return None
    plan = Plan(_line(data.get("why")), _line(data.get("question")))
    for entry in _list(data.get("days")):
        day = tasks._date(entry.get("date")) if isinstance(entry, dict) else None
        if not day:
            continue
        room = week.read_amount(entry["room"]) if entry.get("room") is not None else None
        if room is not None:
            plan.rooms[day] = room
        plan.days[day] = list(dict.fromkeys(_name(n) for n in _list(entry.get("tasks"))))
        plan.reasons[day] = _line(entry.get("why"), 120)
    for entry in _list(data.get("out")):
        if isinstance(entry, dict) and _name(entry.get("task")):
            plan.out[_name(entry["task"])] = (_line(entry.get("why"), 120), tasks._date(entry.get("not_before")))
    return plan


# ---- code applies it, within the limits ------------------------------------------------------------------

def _spot(b: Board, name: str) -> list[date]:
    """The days of the open lines of a task, the ones that passed too."""
    return [d.date for d in b.passed + b.ahead for i in d.items if i.name == name and not i.done]


def _take(b: Board, name: str) -> str | None:
    """Takes every open line of a task out of the cards. Returns one of them, to write it again elsewhere."""
    line = None
    for day in b.passed + b.ahead:
        for item in [i for i in day.items if i.name == name and not i.done]:
            line = item.line
            day.lines.remove(item.line)
    return line


def _held(note: tasks.Task, day: date) -> bool:
    """A task that stays on this day whatever the room is: the user chose the day, or it is due by then."""
    return note.planned == day or bool(note.due and note.due <= day)


def apply(b: Board, plan: Plan) -> list[week.Move]:
    """Puts the plan of the model in the cards, and in the notes of the tasks that wait. Returns what really moved.
    A task that the plan does not name stays where it is, except on a day that no longer has room for it."""
    ahead = {d.date: d for d in b.ahead}
    for day, room in plan.rooms.items():
        if day in ahead:  # a day can have less room than usual, never more, unless the user gave it more
            ahead[day].capacity = min(room, max(week.daily(), ahead[day].capacity))
    # The day that the user chose, or that an appointment has, is not for the model to change: it asks.
    chosen = {n for n, t in b.by_name.items()
              if (t.planned and t.planned >= b.today) or (t.event and t.due and t.due >= b.today)}
    wanted: dict[str, list[date]] = {}
    for day in sorted(plan.days):
        for name in plan.days[day] if day in ahead else []:
            if b.open(name) and name not in chosen:
                wanted.setdefault(name, []).append(day)
    out = {n: why for n, why in plan.out.items() if b.open(n) and n not in chosen and n not in wanted}
    before = {n: _spot(b, n) for n in [*wanted, *out]}
    lines, reasons, back = {}, {}, {}
    for name in before:
        note = b.by_name[name]
        until = out[name][1] if name in out else None
        if until and b.today < until <= b.today + timedelta(days=FARTHEST):
            back[name] = until
        slipped = [d for d in before[name] if d < b.today]
        if slipped and name not in back and week.slips(note, b.end):  # its day passed for no reason that we know
            week.count_field(note, "moved")
        lines[name] = _take(b, name) or week.task_line(note)
        if name in out:
            reasons[name] = out[name][0]
        elif week.stuck(note, b.today, b.end) and (slipped or not before[name]):
            reasons[name] = "slipped"  # the answer of the user brings it back, not the model
            wanted[name] = []
    for name, days in wanted.items():
        note = b.by_name[name]
        for when in days:
            day, item = ahead[when], week.Item(lines[name], False, week.ITEM.match(lines[name])[2])
            item.fallback, item.points = day.estimates.get(name, (0, 0))
            if note.waits(when):
                reasons.setdefault(name, "not yet")
            elif _held(note, when) or week.room_for(day, item, b.work):
                day.add(lines[name])
            else:
                reasons.setdefault(name, "no room")
    for day in ahead.values():  # a day with less room than before keeps what fits, from the top
        _trim(b, day, plan, before, reasons)
    moves = []
    for name, old in before.items():
        new, note = _spot(b, name), b.by_name[name]
        if name in back:
            notes.set_field(note.path, "not_before", back[name].isoformat())
        if not new and old and not note.due and name not in back:
            week.count_field(note, "postponed")
        if new == old or (not new and not old):
            continue
        first = next((d for d in old if d not in new), old[0] if old else None)
        target = next((d for d in new if d not in old), new[0] if new else None)
        why = plan.reasons.get(first, "") if target and first else ""
        moves.append(week.Move(name, first, target, why if target else reasons.get(name, "") or "no room", back.get(name)))
    return moves


def _trim(b: Board, day: week.Day, plan: Plan, before: dict, reasons: dict) -> None:
    if day.date not in plan.rooms:
        return
    for item in reversed(day.items):
        if day.total(b.work) <= day.capacity:
            return
        note = b.open(item.name)
        if item.done or not note or item.name in b.work or _held(note, day.date) or not item.size:
            continue
        before.setdefault(item.name, _spot(b, item.name))
        reasons.setdefault(item.name, plan.reasons.get(day.date) or "no room")
        day.lines.remove(item.line)


# ---- the run ---------------------------------------------------------------------------------------------

@dataclass
class Result:
    moves: list[week.Move] = field(default_factory=list)
    why: str = ""
    question: str = ""
    error: str = ""


REASONS = {
    "morning": "It is the start of the day. Look at today and the days ahead again, with what is true now.",
    "change": "Something in the situation of $user changed a moment ago, and the plan may no longer make sense.",
}


def run(today: date, reason: str, after=lambda: None) -> Result:
    """One run: the model brings the situation up to date and decides, code applies. The caller holds the vault lock.
    `after` is what the agents do after a model wrote in the vault."""
    from . import agents  # imported here: the agents call this module
    b = board(today)
    if not b:
        return Result(error="no week")
    left = "\n".join(f"- {item.name} · it was on {_day_name(day.date)} · {_facts(b.by_name[item.name], today, item.size)}"
                     for day, item in b.left()) or "none"
    files = {week.path_for(today + timedelta(days=n)): None for n in (-7, 0, 7)}
    for path in files:
        files[path] = path.read_bytes() if path.exists() else None
    answer = llm.run(agents.request("replan", reason=REASONS[reason].replace("$user", config.USER_NAME), cards=_cards(b),
                                    left=left, open=_open_tasks(b)), "replan", write=True, max_turns=60, timeout=1800)
    for path, data in files.items():  # the week belongs to code: an edit of the model there does not count
        if data is None:
            path.unlink(missing_ok=True)
        elif path.read_bytes() != data:
            path.write_bytes(data)
    after()
    plan = None if answer.error else parse(answer.text)
    if not plan:
        log.warning("replan: no plan in the answer: %s", _line(answer.text, 300))
        return Result(error=answer.text or "no answer")
    b = board(today)  # again: the model may have written `needs` or `points` in the notes
    old_lines = [list(d.lines) for d in b.previous.days] if b.previous else []
    moves = apply(b, plan)
    left_last_week = b.previous and [d.lines for d in b.previous.days] != old_lines  # else that week stays as it was
    for w in b.weeks + ([b.previous] if left_last_week else []):
        text = w.text(b.work)
        if text != w.path.read_text(encoding="utf-8").replace("\r\n", "\n"):
            w.path.write_bytes(text.encode("utf-8"))
    log.info("replan (%s): %s", reason, "; ".join(str(m) for m in moves) or "nothing moved")
    return Result(moves, plan.why, plan.question)


# ---- the message -----------------------------------------------------------------------------------------

def _shown(day: date, today: date) -> str:
    return i18n.t("replan.today") if day == today else \
        f"{i18n.words('days_short')[day.weekday()]} {week_image.day_month(day)}"


def message(result: Result, today: date) -> str:
    """What changed in the plan, for Telegram: the reason in the words of the model, and each move as code made it."""
    known = {"no room": "replan.no_room", "not yet": "replan.not_yet", "slipped": "replan.slipped"}
    lines = [f"🗓️ {result.why or i18n.t('replan.title')}", ""]
    for m in result.moves[:MOST_LINES]:
        if m.new:
            old = _shown(m.old, today) if m.old else i18n.t("replan.open")
            lines.append(f"• {m.name}: {old} → {_shown(m.new, today)}")
        elif m.back:
            lines.append(f"• {m.name}: {i18n.t('replan.until', day=_shown(m.back, today))}")
        else:
            why = i18n.t(known[m.reason]) if m.reason in known else m.reason
            lines.append(f"• {m.name}: {i18n.t('replan.out')}" + (f" ({why})" if why else ""))
    if len(result.moves) > MOST_LINES:
        lines.append(i18n.t("image.more", n=len(result.moves) - MOST_LINES))
    if result.question:
        lines += ["", f"❓ {result.question}"]
    return "\n".join(lines)
