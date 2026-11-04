"""The pause: Seahorse stops starting things while the user is away.

After a week with no message and no tap from the user, Seahorse asks once whether to pause. While it is paused, it
starts nothing: no morning summary, reminders, conversations, weekly plan, retro or update notice, and the nightly
Reviewer does not run. What the user sends is still saved and answered, and a research they asked for still
arrives. /pause and /resume change it by hand. After "Continue", it does not ask again for 30 days."""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timedelta

from . import config, i18n, telegram_api

log = logging.getLogger(__name__)
STATE = config.STATE / "pause.json"
ASK_AFTER = timedelta(days=7)
QUIET_AFTER_NO = timedelta(days=30)  # after "Continue", no new question for this long
SEEN_EVERY = timedelta(minutes=10)  # the time of the last message is written at most this often
JOBS = frozenset({"morning", "reviewer", "weekly", "update check", "retro"})  # the scheduled runs that a pause stops
PAUSE, GO = "pause", "go"  # the buttons under the question, `pau|pause` and `pau|go`
_lock = threading.Lock()
_written: datetime | None = None


def _read() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE.with_name(f"{STATE.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(STATE)


def _time(data: dict, key: str) -> datetime | None:
    try:
        return datetime.fromisoformat(data[key])
    except (KeyError, TypeError, ValueError):
        return None


def _change(**fields) -> dict:
    """Writes some fields and returns the state as it was before."""
    with _lock:
        data = _read()
        before = dict(data)
        data.update({key: (value.isoformat() if isinstance(value, datetime) else value) for key, value in fields.items()})
        _write(data)
    return before


def paused() -> bool:
    return bool(_read().get("paused"))


def seen(moment: datetime) -> None:
    """The user sent something or tapped a button. The time goes to the file at most every ten minutes."""
    global _written
    if _written is not None and timedelta(0) <= moment - _written < SEEN_EVERY:
        return
    _change(seen=moment)
    _written = moment


def set_paused(on: bool, moment: datetime) -> bool:
    """Pauses or resumes. False when it was like this already."""
    return bool(_change(paused=on, seen=moment).get("paused")) != on


def keep_going(moment: datetime) -> None:
    """The user tapped "Continue": no question again for 30 days."""
    _change(declined=moment, seen=moment)


def offer_due(moment: datetime) -> bool:
    """A week since the last message, not asked yet in this silence, and not within 30 days of a "Continue".
    The first check after an update only starts the count, so nobody gets the question on the day of the update."""
    data = _read()
    if data.get("paused"):
        return False
    last = _time(data, "seen")
    if last is None:
        _change(seen=moment)
        return False
    asked, declined = _time(data, "asked"), _time(data, "declined")
    return (moment - last >= ASK_AFTER and (asked is None or asked < last)
            and (declined is None or moment - declined >= QUIET_AFTER_NO))


def offer(moment: datetime) -> bool:
    """Sends the question, with its two buttons. It is recorded, so it goes once in a silence."""
    buttons = [(i18n.t("pause.pause_button"), f"pau|{PAUSE}"), (i18n.t("pause.go_button"), f"pau|{GO}")]
    if telegram_api.send(i18n.t("pause.offer"), buttons) is None:
        return False
    _change(asked=moment)
    log.info("pause: a week with no message, so Seahorse asked whether to pause")
    return True
