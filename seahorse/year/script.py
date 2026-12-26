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

from .. import config, i18n, llm, notes
from . import studio

log = logging.getLogger(__name__)

WORDS = 8  # of one text, at most
TRIES = 3  # the first answer and two corrections
SCENES = (4, 10)  # of the year and of what did not happen
LANDS = ("hills", "beach", "country", "city")
# What each picture is for, and what goes in it: name -> (use, {field: kind}). A kind with "?" can be left out.
PICTURES = {
    "journey": ("from one place to another. A move, a change of city", {"from": LANDS, "to": LANDS, "sign": "24?"}),
    "window": ("a plane window. A trip by plane", {}),
    "number": ("one giant number, that comes in with the last text. Years together, a record", {"value": "6"}),
    "days": ("one mark for each day of the diary, lit on the days counted. A person or a habit. Needs `count`", {"shape": ("heart", "dot")}),
    "calendar": ("up to 6 weeks, the days counted lit. Something intense for a short time. Needs `count`", {}),
    "stage": ("a stage with lights. A concert, a bar, a talk", {}),
    "versus": ("two sides. The first text shows both, the second is about the side that loses, the last one says who won. `second` is the side of the second text. A surprise result, a choice", {"left": "16", "right": "16", "winner": ("left", "right"), "second": ("left", "right", "both")}),
    "sunset": ("a big sun between palm trees. A day off, a holiday, a launch", {}),
    "paper": ("a document. A contract, a diploma, a permission", {"title": "12", "stamp": "8?"}),
    "clock": ("the hours of one long day, with up to 4 people around it. `about` when the note gives no exact time", {"hours": "int", "start": "int", "about": "bool", "names": "list"}),
    "voice": ("a voice wave that dies at the last text, or wakes up with `grow`", {"grow": "bool?"}),
    "bubbles": ("the same words said by many people, then big. What others say about the user", {"text": "22"}),
    "page": ("pages being written, that go on at the second text. A book, a study", {"title": "24"}),
    "flips": ("a calendar that flips once for each time, then shows the last page at the last text. Something postponed", {"times": "int", "label": "16", "last": "6", "last_label": "16?"}),
    "people": ("the user with names around", {"names": "list"}),
    "rise": ("values that grow. An evolution with numbers. A text says what they are", {"values": "numbers", "labels": "list"}),
    "check": ("a big check mark, at the last text. A goal met", {}),
    "party": ("confetti. A party, a graduation", {}),
    "finish": ("a finish line, crossed at the last text. A race, a long project", {}),
    "heart": ("a big heart. Love, a birth", {}),
    "punch": ("only words, filling the screen: one text of at most 5 words. The turn of the scene before it, of the same month", {"carry": ("work", "nothing")}),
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


def _steady(first: date, last: date) -> date:
    """The day when the diary really starts: one entry alone, months before the others, is not a diary."""
    days = list(journal(first, last))
    for i, day in enumerate(days):
        if len([d for d in days[i:] if (d - day).days < 30]) >= 5:
            return day
    return first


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
    bad, seen, scenes, before = [], set(), [], {}
    bad += [f"You are not sure of this: {doubt} Cut or rewrite that moment, and leave `doubts` empty." for doubt in script.get("doubts") or []]
    for number, scene in enumerate(script["scenes"], 1):
        where = f"Scene {number} ({scene.get('picture')})"
        try:
            scenes.append(_scene(scene, year, seen, lambda text: bad.append(f"{where}: {text}")))
            if scene["picture"] == "punch" and (before.get("part"), before.get("when")) != (scene.get("part"), scene.get("when")):
                bad.append(f"{where}: it is the turn of the scene before it, so it needs the same `part` and `when`.")
            before = scene
        except (TypeError, ValueError, AttributeError, KeyError) as error:
            bad.append(f"{where}: a field has the wrong form ({error}).")
    coming = script.get("next") or []
    for number, item in enumerate(coming, 1):
        def say(text, n=number):
            bad.append(f"Next {n}: {text}")
        for part, most in (("small", 4), ("big", 4)):
            _text(str(item.get(part) or ""), say, most, item.get("facts") or [], year)
        _numbers([item.get("small"), item.get("big")], item.get("facts") or [], year, say)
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
    last = f"{year}-01"
    for scene in scenes:  # a scene with no month stays after the one before it
        scene["order"] = last = scene["when"] or last
    scenes.sort(key=lambda s: (s["part"] == "missed", s.pop("order") if s["part"] == "year" else ""))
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
    when = scene.get("when")
    if when and not re.fullmatch(rf"{year}-(0[1-9]|1[0-2])", str(when)):
        say(f"`when` is not a month of {year}.")
    most = 1 if picture == "punch" else 3
    if not 1 <= len(texts) <= most:
        say(f"it needs 1 to {most} texts." if most > 1 else "it takes one text only.")
    if picture == "versus" and len(texts) < 2:
        say("it needs at least 2 texts: the last one says who won.")
    shown = _show(PICTURES[picture][1], show, say)
    facts = scene.get("facts") or []
    _numbers([*texts, *(shown.get(k) for k in ("value", "values", "times", "last", "stamp", "title", "text")), *([] if shown.get("about") else [shown.get("hours")])], facts, year, say)
    if plain(str(shown.get("sign", "-"))) in plain(" ".join(texts)):
        shown.pop("sign", None)
    if when and scene.get("part") == "year":
        _month(texts, int(str(when)[5:7]), say)
    cited = " ".join(plain(path.read_text(encoding="utf-8")) for path in filter(None, (_note(fact) for fact in facts)))
    for name in shown.get("names", []):
        if plain(name) not in cited:
            say(f"{name} is in `show.names`, but in no note of `facts`.")
    if picture == "clock" and len(shown.get("names", [])) > 4:
        say("`show.names` takes 4 names at most.")
    if "%" in " ".join(str(value) for value in shown.values()):
        say("no percentage in `show` either: tell the story, not the progress.")
    if picture == "versus" and shown.get("second") == shown.get("winner"):
        say("`second` is the side that wins, so the end is known too soon. The second text is about the other side, or about both.")
    texts = _count(scene.get("count"), picture, texts, shown, year, say)
    for text in texts:
        _text(text, say, 5 if picture == "punch" else WORDS, facts, year)
    _facts(facts, say)
    if picture == "number" and str(shown.get("value", "")) in re.findall(r"\d+", " ".join(texts)):
        say("the picture already shows the number: take it out of the text.")
    return {"part": scene.get("part"), "when": str(when) if when else None, "picture": picture, "texts": texts, "show": shown}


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
            found[name], most = int(value), 99 if name == "times" else 24
            if not (0 if name == "start" else 1) <= found[name] <= most:
                say(f"`show.{name}` must be between 1 and {most}.")
        elif kind == "bool":
            found[name] = bool(value)
        elif kind == "numbers":
            found[name] = [float(v) if float(v) % 1 else int(v) for v in value]
            if not 2 <= len(value) <= 6 or min(found[name]) < 0 or not max(found[name]):
                say(f"`show.{name}` needs 2 to 6 numbers, none below zero.")
            elif found[name][-1] < max(found[name]):
                say(f"`show.{name}` must end with its highest number: this picture is about something that grows.")
        elif kind == "list":
            found[name] = [str(v).strip() for v in value if str(v).strip()][:6]
            if max(map(len, found[name]), default=99) > 12:
                say(f"`show.{name}` needs names of at most 12 characters.")
        else:
            found[name] = str(value).strip()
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
    first = max(first, _steady(first, last))
    days = count(asked.get("words") or [], first, last)
    hits = [day for day, on in days.items() if on]
    if len(hits) < 3:
        say(f"code found the words of `count` in {len(hits)} days of the diary only. Use other words, or tell it without a count.")
        return texts
    if picture == "days" and "{total}" not in " ".join(texts):
        say("{n} says little without {total}: write both.")
    if picture == "days":
        shown["marks"], shown["span"] = list(days.values()), [min(days).month, max(days).month]
    if picture == "calendar":
        first, last = hits[0], hits[-1]
        if (last - first).days >= 42:
            say(f"the days counted go from {first} to {last}: more than 6 weeks. Use the picture `days`, or a shorter period.")
        shown["cells"] = [(d.day, d in hits) for d in (first + timedelta(i) for i in range((last - first).days + 1))]
    shown["at"] = next((i for i, text in enumerate(texts) if "{n}" in text), 0)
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


def _numbers(places: list, facts: list, year: int, say) -> None:
    """Each number that the film shows is in a quote. The ones that code counts are still {n} here."""
    known = {int(n) for fact in facts for n in re.findall(r"\d+", str(fact.get("quote", "")))} | {year, year + 1}
    cited = " ".join(plain(path.read_text(encoding="utf-8")) for path in filter(None, (_note(fact) for fact in facts)))
    for before, n in re.findall(r"(?:([^\W\d]+) )?(\d+)", plain(" ".join(spoken(str(p)) for p in places if p is not None))):
        named = before and re.search(rf"\b{before} {n}\b", cited)  # a name with a number, such as "Rocky 3"
        if int(n) not in known and int(n) > len(facts) and not named:  # five changes can have five facts
            say(f"the number {n} is in no quote of `facts`. Add the quote that has it, or take it out.")


def _month(texts: list[str], month: int, say) -> None:
    said = plain(" ".join(texts)).split()
    for i, name in enumerate(i18n.words("year.months"), 1):
        if i != month and any(word.strip(".,:") == plain(name) for word in said):
            say(f"a text says {name}, but `when` is another month.")


def _note(fact: dict) -> Path | None:
    path = (config.VAULT / str(fact.get("note", ""))).resolve()
    return path if path.is_relative_to(config.VAULT.resolve()) and path.is_file() else None


def _facts(facts: list | None, say) -> None:
    if not facts:
        return say("it has no fact with the note and the quote that prove it.")
    for fact in facts:
        path, quote = _note(fact), plain(str(fact.get("quote", "")))
        if not path:
            say(f"the note `{fact.get('note')}` does not exist.")
        elif len(quote) < 8 or quote not in plain(path.read_text(encoding="utf-8")):
            say(f"the quote \"{fact.get('quote')}\" is not in `{Path(str(fact.get('note'))).name}`. Copy the exact words.")


# ---- writing ----------------------------------------------------------------------------------------------

def write(year: int, asked: str = "", now: dict | None = None) -> dict:
    """The checked script of the year. The model gets the problems of its answer, twice at most.
    `asked`: what the user wants in the film or out of it, in their own words. `now`: the script that the user saw,
    when only what they asked for changes."""
    text, session = llm.prompt("year", year=year, next_year=year + 1, visuals=pictures(), asked=asked.strip() or "nothing"), None
    if now:
        text += ("\n### The script of now\n$user read this script and asked for the change above. Change only what they asked for and what "
                 "depends on it, and keep every other text as it is.\n").replace("$user", config.USER_NAME) + str(now.get("source", ""))
    for attempt in range(TRIES):
        answer = llm.run(text, "year", session=session, max_turns=80, timeout=900)
        if answer.error:
            raise RuntimeError(f"the script of the year failed: {answer.text[:200]}")
        try:
            raw = read(answer.text)
            script = check(raw, year) | {"source": json.dumps(raw, ensure_ascii=False)}
            if found := studio.tried(script):
                raise Problems(found)
            return script
        except Problems as problems:
            log.info("year: answer %d has %d problems: %s", attempt + 1, len(problems.found), problems)
            last, session = problems, answer.session
            text = ("Code checked the script and found these problems:\n- " + "\n- ".join(problems.found) +
                    "\nFix them, keep the rest, and answer with the whole JSON inside <answer> tags.")
    raise last
