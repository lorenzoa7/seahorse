"""The script of the film of the year: one model writes it, code checks it.

No one reviews a film before it goes out, so what a reviewer would catch is checked here: each fact has a quote that
is in the note, code counts the days, a number has a source, a text is short enough to read, nothing is already past.
A script with problems goes back to the model with the list of them.
"""
import json
import logging
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from .. import config, llm, notes

log = logging.getLogger(__name__)

WORDS = 8  # of one text, at most
LONGEST = 90  # seconds of a film
TRIES = 3  # the first answer and two corrections
SCENES = (4, 10)  # of the year and of what did not happen
LANDS = ("hills", "beach", "country", "city")
# What each picture is for, and what goes in it: name -> (use, {field: kind}). A kind with "?" can be left out.
PICTURES = {
    "journey": ("from one place to another. A move, a change of city", {"from": LANDS, "to": LANDS, "sign": "24?"}),
    "window": ("a plane window. A trip by plane", {}),
    "number": ("one giant number. Years together, a record", {"value": "6"}),
    "days": ("one mark for each day of the diary, lit on the days counted. A person or a habit. Needs `count`", {"shape": ("heart", "dot")}),
    "calendar": ("up to 6 weeks, the days counted lit. Something intense for a short time. Needs `count`", {}),
    "stage": ("a stage with lights. A concert, a bar, a talk", {}),
    "versus": ("two sides that grow until one wins, at the last text. A surprise result, a choice", {"left": "16", "right": "16", "winner": ("left", "right")}),
    "sunset": ("a big sun between palm trees. A day off, a holiday, a launch", {}),
    "paper": ("a document. A contract, a diploma, a permission", {"title": "12", "stamp": "8?"}),
    "clock": ("the hours of one long day, with the people around it", {"hours": "int", "start": "int", "names": "list"}),
    "voice": ("a voice wave that dies at the last text, or wakes up with `grow`", {"grow": "bool?"}),
    "bubbles": ("the same words said by many people, then big. What others say about the user", {"text": "26"}),
    "page": ("pages being written, that go on at the second text. A book, a study", {"title": "24"}),
    "flips": ("a calendar that flips once for each time, then shows the last page. Something postponed", {"times": "int", "label": "16", "last": "6", "last_label": "16?"}),
    "people": ("the user with names around", {"names": "list"}),
    "rise": ("values that grow. An evolution with numbers", {"values": "numbers", "labels": "list"}),
    "check": ("a big check mark, at the last text. A goal met", {}),
    "party": ("confetti. A party, a graduation", {}),
    "finish": ("a finish line, crossed at the last text. A race, a long project", {}),
    "heart": ("a big heart. Love, a birth", {}),
    "punch": ("only words, filling the screen: one text of at most 5 words. The turn of the scene before it", {"carry": ("work", "nothing")}),
}


class Problems(Exception):
    def __init__(self, found: list[str]):
        super().__init__("; ".join(found))
        self.found = found


def pictures() -> str:
    """The list of the pictures for the prompt."""
    def kind(value):
        if isinstance(value, tuple):
            return " | ".join(f'"{v}"' for v in value)
        names = {"int": "a whole number", "list": "a list of short names", "numbers": "a list of 2 to 6 numbers", "bool": "true or false"}
        return names.get(value.rstrip("?")) or f"at most {value.rstrip('?')} characters"
    lines = []
    for name, (use, fields) in PICTURES.items():
        inside = "; ".join(f"`{f}`: {kind(k)}{', optional' if str(k).endswith('?') else ''}" for f, k in fields.items())
        lines.append(f"- {name}: {use}." + (f" In `show`: {inside}." if inside else ""))
    return "\n".join(lines)


def plain(text: str) -> str:
    """Without accents, case, markdown marks and double spaces, to compare a quote with its note."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()
    return re.sub(r"\s+", " ", re.sub(r"[*_`\[\]|\"“”'‘’]", " ", text)).strip()


def spoken(text: str) -> str:
    """The text without the marks of its strong words."""
    return text.replace("*", "")


# ---- counting ---------------------------------------------------------------------------------------------

def journal(first: date, last: date) -> dict[date, str]:
    """The text of each day of the diary in the period."""
    found = {}
    for path in (config.VAULT / "2. 📓 Memory/Journal").rglob("*.md"):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if first <= day <= last:
            found[day] = plain(notes.read(path)[1])
    return dict(sorted(found.items()))


def count(words: list[str], first: date, last: date) -> dict[date, bool]:
    """Each day of the diary in the period, and if one of the words is in it."""
    look = re.compile("|".join(rf"(?<!\w){re.escape(plain(w))}(?!\w)" for w in words if plain(w)) or r"(?!)")
    return {day: bool(look.search(text)) for day, text in journal(first, last).items()}


# ---- checking ---------------------------------------------------------------------------------------------

def read(answer: str) -> dict:
    found = re.search(r"<answer>(.*)</answer>", answer, re.S)
    try:
        script = json.loads((found.group(1) if found else answer).strip())
        assert isinstance(script, dict) and isinstance(script.get("scenes"), list)
    except (ValueError, AssertionError):
        raise Problems(["The answer is not the JSON that was asked for, inside <answer> tags."]) from None
    return script


def check(script: dict, year: int) -> dict:
    """The script with its counts done, ready for the film. Raises `Problems` with everything that is wrong."""
    bad, seen, scenes = [], set(), []
    for number, scene in enumerate(script["scenes"], 1):
        where = f"Scene {number} ({scene.get('picture')})"
        try:
            scenes.append(_scene(scene, year, seen, lambda text: bad.append(f"{where}: {text}")))
        except (TypeError, ValueError, AttributeError, KeyError) as error:
            bad.append(f"{where}: a field has the wrong form ({error}).")
    coming = script.get("next") or []
    for number, item in enumerate(coming, 1):
        def say(text, n=number):
            bad.append(f"Next {n}: {text}")
        for part, most in (("small", 4), ("big", 4)):
            _text(str(item.get(part) or ""), say, most, item.get("facts") or [], year)
        _facts(item.get("facts"), say)
        item["big"] = str(item.get("big") or "").strip()
        item["big"] += "" if item["big"].endswith((".", "?")) else "."
        when = str(item.get("date") or "")
        if when and when < f"{year + 1}-01-01":
            say(f"{when} is already past when the film arrives.")
    if not SCENES[0] <= len(scenes) <= SCENES[1]:
        bad.append(f"There are {len(scenes)} scenes: write between {SCENES[0]} and {SCENES[1]}.")
    if not 1 <= len(coming) <= 3:
        bad.append("`next` needs 1 to 3 items.")
    if sum(s["part"] == "missed" for s in scenes) > 2:
        bad.append("At most two scenes about what did not happen.")
    if bad:
        raise Problems(bad)
    scenes.sort(key=lambda s: (s["part"] == "missed", s["when"] if s["part"] == "year" else ""))
    return {"year": year, "scenes": scenes, "next": [{"small": i["small"], "big": i["big"]} for i in coming]}


def _scene(scene: dict, year: int, seen: set, say) -> dict:
    picture, texts, show = scene.get("picture"), scene.get("texts") or [], dict(scene.get("show") or {})
    if picture not in PICTURES:
        say("this picture is not in the list.")
        return scene
    if picture in seen:
        say("this picture was used before. Choose another one.")
    seen.add(picture)
    if scene.get("part") not in ("year", "missed"):
        say('`part` is "year" or "missed".')
    if not re.fullmatch(rf"{year}-(0[1-9]|1[0-2])", str(scene.get("when"))):
        say(f"`when` is not a month of {year}.")
    most = 1 if picture == "punch" else 3
    if not 1 <= len(texts) <= most:
        say(f"it needs 1 to {most} texts." if most > 1 else "it takes one text only.")
    if picture == "versus" and len(texts) < 2:
        say("it needs at least 2 texts: the last one says who won.")
    shown = _show(PICTURES[picture][1], show, say)
    texts = _count(scene.get("count"), picture, texts, shown, year, say)
    facts = scene.get("facts") or []
    for text in texts:
        _text(text, say, 5 if picture == "punch" else WORDS, facts, year)
    _facts(facts, say)
    if picture == "number" and str(shown.get("value", "")) in re.findall(r"\d+", " ".join(texts)):
        say("the picture already shows the number: take it out of the text.")
    return {"part": scene.get("part"), "when": str(scene.get("when")), "picture": picture, "texts": texts, "show": shown}


def _show(fields: dict, show: dict, say) -> dict:
    """The fields of the picture, each in its form."""
    found = {}
    for name, kind in fields.items():
        value, free = show.get(name), str(kind).endswith("?")
        kind = kind if isinstance(kind, tuple) else kind.rstrip("?")
        if value in (None, "", []):
            if not free:
                say(f"`show.{name}` is missing.")
        elif isinstance(kind, tuple):
            found[name] = value if value in kind else say(f"`show.{name}` must be one of {', '.join(kind)}.")
        elif kind == "int":
            found[name] = max(0, min(24, int(value)))
        elif kind == "bool":
            found[name] = bool(value)
        elif kind == "numbers":
            found[name] = [float(v) if float(v) % 1 else int(v) for v in value]
            if not 2 <= len(value) <= 6 or min(found[name]) < 0 or not max(found[name]):
                say(f"`show.{name}` needs 2 to 6 numbers, none below zero.")
        elif kind == "list":
            found[name] = [str(v) for v in value][:6]
            if max(len(v) for v in found[name]) > 12:
                say(f"`show.{name}` has a name longer than 12 characters.")
        else:
            found[name] = str(value)
            if len(found[name]) > int(kind):
                say(f"`show.{name}` is longer than {kind} characters.")
    return found


def _count(asked: dict | None, picture: str, texts: list[str], shown: dict, year: int, say) -> list[str]:
    """Counts the days of the diary, gives them to the picture, and writes them in the texts."""
    if not asked:
        if picture in ("days", "calendar") or re.search(r"\{\w+\}", " ".join(texts)):
            say("it needs `count`.")
        return texts
    first, last = (date.fromisoformat(str(asked[k])[:10]) for k in ("from", "to"))
    first, last = max(first, date(year, 1, 1)), min(last, date(year, 12, 31))
    days = count(asked.get("words") or [], first, last)
    hits = [day for day, on in days.items() if on]
    if len(hits) < 3:
        say(f"code found the words of `count` in {len(hits)} days of the diary only. Use other words, or tell it without a count.")
        return texts
    if picture == "days" and "{total}" not in " ".join(texts):
        say("{n} says little without {total}: write both.")
    if picture == "days":
        shown["marks"] = list(days.values())
    if picture == "calendar":
        first, last = hits[0], hits[-1]
        if (last - first).days >= 42:
            say(f"the days counted go from {first} to {last}: more than 6 weeks. Use the picture `days`, or a shorter period.")
        shown["cells"] = [(d.day, d in hits) for d in (first + timedelta(i) for i in range((last - first).days + 1))]
    weeks = round(((last - first).days + 1) / 7)
    values = {"n": len(hits), "total": len(days), "weeks": weeks}
    return [re.sub(r"\{(n|total|weeks)\}", lambda m: str(values[m.group(1)]), text) for text in texts]


def _text(text: str, say, most: int, facts: list, year: int) -> None:
    words = spoken(text).split()
    if not words:
        return say("a text is empty.")
    if len(words) > most:
        say(f'"{spoken(text)}" has {len(words)} words: at most {most}.')
    if text.count("*") not in (0, 2):
        say(f'"{text}": mark one group of strong words only, between two *.')
    if re.search(r"[!%—–;]", text) or any(unicodedata.category(c) == "So" for c in text):
        say(f'"{spoken(text)}": no exclamation mark, percentage, dash, semicolon or emoji.')
    known = " ".join(plain(str(fact.get("quote", ""))) for fact in facts)
    for quoted in re.findall(r'["“«](.+?)["”»]', spoken(text)):
        if plain(quoted).strip(" .,") not in known:
            say(f'"{quoted}" is between quotation marks, but no fact has these exact words.')


def _facts(facts: list | None, say) -> None:
    if not facts:
        return say("it has no fact with the note and the quote that prove it.")
    root = config.VAULT.resolve()
    for fact in facts:
        path, quote = (config.VAULT / str(fact.get("note", ""))).resolve(), plain(str(fact.get("quote", "")))
        if not path.is_relative_to(root) or not path.is_file():
            say(f"the note `{fact.get('note')}` does not exist.")
        elif len(quote) < 8 or quote not in plain(path.read_text(encoding="utf-8")):
            say(f"the quote \"{fact.get('quote')}\" is not in `{Path(str(fact.get('note'))).name}`. Copy the exact words.")


# ---- writing ----------------------------------------------------------------------------------------------

def length(script: dict) -> float:
    from .film import Film
    return Film(script, {"opening": "", "missed": "", "goodbye": "", "months": [""] * 12}).total


def write(year: int) -> dict:
    """The checked script of the year. The model gets the problems of its answer, twice at most."""
    text, session = llm.prompt("year", year=year, next_year=year + 1, visuals=pictures()), None
    for attempt in range(TRIES):
        answer = llm.run(text, "year", session=session, max_turns=80, timeout=900)
        if answer.error:
            raise RuntimeError(f"the script of the year failed: {answer.text[:200]}")
        try:
            script = check(read(answer.text), year)
            seconds = length(script)
            if seconds > LONGEST:
                raise Problems([f"The film lasts {seconds:.0f} seconds, and the longest is {LONGEST}. Cut the weakest scene, or the texts that only prepare."])
            return script
        except Problems as problems:
            log.info("year: answer %d has %d problems: %s", attempt + 1, len(problems.found), problems)
            last, session = problems, answer.session
            text = ("Code checked the script and found these problems:\n- " + "\n- ".join(problems.found) +
                    "\nFix them, keep the rest, and answer with the whole JSON inside <answer> tags.")
    raise last
