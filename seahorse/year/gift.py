"""The gift of January 1: a short film of the year, and a letter that only the user reads. It is a surprise.

- December 27: the studio is made, so a problem of the machine shows in time.
- December 31, at noon: the film and the letter are made.
- January 1, at noon: both arrive. Then the film and the studio leave the machine: Telegram keeps the film.
One tick each half hour does what is due and remembers it, so a restart or an error loses nothing.
"""
import json
import logging
import os
import re
import shutil
import threading
import uuid
from datetime import date, datetime
from pathlib import Path

from .. import config, i18n, llm, messenger, pause, telegram_api, vault
from . import script, studio

log = logging.getLogger(__name__)
STATE = config.STATE / "year.json"
FILMS = config.STATE / "year"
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


def _film(year: int) -> None:
    studio.prepare()
    studio.film(known(year)["script"], film_path(year))
    _set(year, film=True)


def _letter(year: int) -> None:
    answer = llm.run(llm.prompt("letter", year=year, next_year=year + 1, most=LETTER), "year", max_turns=80, timeout=900)
    found = re.search(r"<answer>(.*)</answer>", answer.text, re.S)
    if answer.error or not found or not found.group(1).strip():
        raise RuntimeError(f"the letter failed: {answer.text[:200]}")
    _set(year, letter=telegram_api.tidy(found.group(1).strip()))


def _send(year: int) -> None:
    """Sends the film and the letter, whichever exists. After an error, only what did not go out goes again."""
    entry = known(year)
    if entry.get("film") and not entry.get("file"):
        file = telegram_api.send_video(film_path(year))
        if not file:
            raise RuntimeError("Telegram did not take the film")
        _set(year, file=file)
    if entry.get("letter") and telegram_api.send(entry["letter"]) is None:
        raise RuntimeError("Telegram did not take the letter")
    _set(year, sent=messenger.now().isoformat(timespec="minutes"))
    _tidy()
    with vault.lock():
        vault.pull()
        messenger.record("retro", "[[_Seahorse]]", i18n.t("year.opening", name=config.USER_NAME), None, uuid.uuid4().hex[:6])
        vault.publish(f"retro: year {year}")


def again(year: int) -> bool:
    """For `/retro 2026`: the film, from Telegram, and the letter. False when that year has none."""
    entry = known(year)
    if not entry.get("sent"):
        return False
    film = telegram_api.send_video(entry["file"]) if entry.get("file") else None
    letter = telegram_api.send(entry["letter"]) if entry.get("letter") else None
    return bool(film or letter)


def _tidy() -> None:
    """Takes the films and the studio off the machine: hundreds of MB that serve one day of the year."""
    for folder in (FILMS, studio.PLACE):
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)


# ---- the calendar -----------------------------------------------------------------------------------------

def tick(moment: datetime | None = None) -> str | None:
    """What is due now, one step after the other. Most of the year: nothing."""
    moment = moment or messenger.now()
    if (moment.month, moment.day) >= (12, 27):
        year = moment.year
    elif moment.month == 1 and moment.day <= 7:
        year = moment.year - 1
    else:
        _tidy()
        return None
    def due(day: int, hour: int) -> bool:  # a day of December
        return moment.year > year or (moment.day, moment.hour) >= (day, hour)
    entry = known(year)
    if entry.get("sent") or entry.get("skipped") or pause.paused():
        return None
    if len(script.journal(date(year, 1, 1), date(year, 12, 31))) < LEAST_DAYS:
        if due(31, 12):
            _set(year, skipped=True)
        return None
    done = []
    if not entry.get("studio") and _step(year, "studio", studio.prepare, moment):
        _set(year, studio=True)
        done.append("studio")
    if due(31, 12):
        if known(year).get("studio") and not entry.get("script") and _step(year, "script", lambda: _set(year, script=script.write(year)), moment):
            done.append("script")
        if known(year).get("script") and not entry.get("film") and _step(year, "film", lambda: _film(year), moment):
            done.append("film")
        if not entry.get("letter") and _step(year, "letter", lambda: _letter(year), moment):
            done.append("letter")
    entry = known(year)
    if moment.year > year and (moment.day > 1 or moment.hour >= 12) and not messenger.quiet(moment):
        tries = _tries(year, moment)
        waits = [name for name in ("film", "letter") if not entry.get(name) and tries.get(name, 0) < TRIES
                 and (name == "letter" or (tries.get("script", 0) < TRIES and tries.get("studio", 0) < TRIES))]
        if not waits and (entry.get("film") or entry.get("letter")) and _step(year, "send", lambda: _send(year), moment):
            done.append("sent")
    return f"year {year}: {', '.join(done)}" if done else None
