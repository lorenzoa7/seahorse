"""The gift of January 1: a short film of the year, and a letter that only the user reads.

- December 27: the studio is made, so a problem of the machine shows in time.
- December 30, at noon: the moments of the film, in a message. The user approves them, or answers with a change.
- After the approval, or on December 31 in the evening with no answer: the film and the letter are made.
- January 1, at noon: both arrive.
One tick each half hour does what is due and remembers it, so a restart or an error loses nothing.
"""
import json
import logging
import os
import re
import threading
import uuid
from datetime import date, datetime
from pathlib import Path

from .. import config, i18n, llm, messenger, pause, telegram_api, vault
from . import script, studio

log = logging.getLogger(__name__)
STATE = config.STATE / "year.json"
FILMS = config.STATE / "year"
APPROVE = "ok"  # the button under the list: `yr|<year>|ok`
LEAST_DAYS = 15  # a diary with fewer days has no year to tell
TRIES = 3  # for each step, in one day
LETTER = 2400  # characters
_lock = threading.Lock()


# ---- what is known of each year ---------------------------------------------------------------------------

def _load() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def known(year: int) -> dict:
    return _load().get(str(year), {})


def _set(year: int, **fields) -> None:
    """Writes some fields of a year. A field with None goes away."""
    with _lock:
        data = _load()
        now = data.setdefault(str(year), {})
        now.update(fields)
        data[str(year)] = {key: value for key, value in now.items() if value is not None}
        STATE.parent.mkdir(parents=True, exist_ok=True)
        temp = STATE.with_name(f"{STATE.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temp.replace(STATE)


def film_path(year: int) -> Path:
    return FILMS / f"{year}.mp4"


# ---- the answers of the user ------------------------------------------------------------------------------

def list_of(message_id: int | None) -> int | None:
    """The year whose list of moments is this message, while the film can still change."""
    for year, entry in _load().items():
        if message_id and message_id in entry.get("lists", []) and not entry.get("sent"):
            return int(year)
    return None


def approve(year: int) -> None:
    _set(year, approved=True)


def ask(year: int, words: str) -> None:
    """A change that the user asked for, in answer to the list. The next tick writes the script again."""
    _set(year, asks=[*known(year).get("asks", []), words.strip()], approved=None, film=None, tries=None)


# ---- the steps --------------------------------------------------------------------------------------------

def _tries(year: int, moment: datetime) -> dict:
    """How many times each step failed today."""
    tries = known(year).get("tries", {})
    return tries if tries.get("day") == f"{moment:%m-%d}" else {"day": f"{moment:%m-%d}"}


def _step(year: int, name: str, work, moment: datetime) -> bool:
    """Does one step. An error is logged and counted: after some, the step waits for the next day, and the user
    hears once that the film has a problem."""
    tries = dict(_tries(year, moment))
    if tries.get(name, 0) >= TRIES:
        return False
    try:
        work()
        return True
    except Exception as error:  # noqa: BLE001 - the other half of the gift can still arrive
        log.exception("year: %s failed", name)
        tries[name] = tries.get(name, 0) + 1
        _set(year, tries=tries)
        if tries[name] >= TRIES and name in ("studio", "script", "film") and not known(year).get("told"):
            if telegram_api.send(i18n.t("year.trouble", detail=str(error)[:200])):
                _set(year, told=True)
        return False


def listed(found: dict) -> str:
    """The moments of the film as a message: what each scene says, then what comes next."""
    def said(texts):
        return "• " + " ".join(script.spoken(text) for text in texts)
    lines = [i18n.t("year.list", year=found["year"]), "", *(said(s["texts"]) for s in found["scenes"] if s["part"] == "year")]
    if missed := [said(s["texts"]) for s in found["scenes"] if s["part"] == "missed"]:
        lines += ["", f"{i18n.t('year.missed')}:", *missed]
    lines += ["", f"{found['year'] + 1}:", *(said([i["small"], i["big"]]) for i in found["next"])]
    return "\n".join([*lines, "", i18n.t("year.list_end")])


def _write(year: int, show: bool) -> None:
    entry = known(year)
    asks = entry.get("asks", [])
    found = script.write(year, " | ".join(asks), entry.get("script"))
    late = known(year).get("asks", [])[len(asks):]  # asked for while the model wrote
    _set(year, script=found, asks=late or None, film=None)
    if show and not late:
        sent = telegram_api.send(listed(found), [(i18n.t("year.approve"), f"yr|{year}|{APPROVE}")])
        if sent:
            _set(year, lists=[*entry.get("lists", []), sent])


def _film(year: int) -> None:
    made = known(year)["script"]
    studio.prepare()
    studio.film(made, film_path(year))
    if known(year).get("script") == made and not known(year).get("asks"):  # else the user changed it meanwhile
        _set(year, film=True)


def _letter(year: int) -> None:
    answer = llm.run(llm.prompt("letter", year=year, next_year=year + 1, most=LETTER), "year", max_turns=80, timeout=900)
    found = re.search(r"<answer>(.*)</answer>", answer.text, re.S)
    if answer.error or not found or not found.group(1).strip():
        raise RuntimeError(f"the letter failed: {answer.text[:200]}")
    _set(year, letter=telegram_api.tidy(found.group(1).strip()))


def deliver(year: int) -> bool:
    """Sends the film and the letter, whichever exists. True when something went out."""
    entry, out = known(year), False
    if entry.get("film") and film_path(year).exists():
        out = telegram_api.send_video(film_path(year)) is not None
        if not out:
            raise RuntimeError("Telegram did not take the film")
    if entry.get("letter"):
        out = telegram_api.send(entry["letter"]) is not None or out
    return out


def _send(year: int) -> None:
    if not deliver(year):
        raise RuntimeError("nothing went out")
    _set(year, sent=messenger.now().isoformat(timespec="minutes"))
    with vault.lock():
        vault.pull()
        messenger.record("retro", "[[_Seahorse]]", i18n.t("year.opening", name=config.USER_NAME), None, uuid.uuid4().hex[:6])
        vault.publish(f"retro: year {year}")


# ---- the calendar -----------------------------------------------------------------------------------------

def tick(moment: datetime | None = None) -> str | None:
    """What is due now, one step after the other. Most of the year: nothing."""
    moment = moment or messenger.now()
    if (moment.month, moment.day) >= (12, 27):
        year = moment.year
    elif moment.month == 1 and moment.day <= 7:
        year = moment.year - 1
    else:
        return None
    def due(day: int, hour: int) -> bool:  # a day of December
        return moment.year > year or (moment.day, moment.hour) >= (day, hour)
    entry = known(year)
    if entry.get("sent") or entry.get("skipped") or pause.paused():
        return None
    if len(script.journal(date(year, 1, 1), date(year, 12, 31))) < LEAST_DAYS:
        if due(30, 12):
            _set(year, skipped=True)
        return None
    done = []
    if not entry.get("studio") and _step(year, "studio", studio.prepare, moment):
        _set(year, studio=True)
        done.append("studio")
    ready = known(year).get("studio")
    first = due(30, 12) and not entry.get("script") and not messenger.quiet(moment)
    if ready and (entry.get("asks") or first):
        if _step(year, "script", lambda: _write(year, show=moment.year == year or bool(entry.get("asks"))), moment):
            done.append("script")
    entry = known(year)
    if entry.get("script") and not entry.get("asks") and not entry.get("film") and (entry.get("approved") or due(31, 18)):
        if _step(year, "film", lambda: _film(year), moment):
            done.append("film")
    if due(31, 18) and not entry.get("letter") and _step(year, "letter", lambda: _letter(year), moment):
        done.append("letter")
    entry = known(year)
    if moment.year > year and (moment.day > 1 or moment.hour >= 12) and not messenger.quiet(moment):
        tries = _tries(year, moment)
        waits = [name for name in ("film", "letter") if not entry.get(name) and tries.get(name, 0) < TRIES
                 and (name == "letter" or (tries.get("script", 0) < TRIES and tries.get("studio", 0) < TRIES))]
        if not waits and (entry.get("film") or entry.get("letter")) and _step(year, "send", lambda: _send(year), moment):
            done.append("sent")
    return f"year {year}: {', '.join(done)}" if done else None
