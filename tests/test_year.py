"""The script of the film of the year: what code checks before a film exists. Drawing it needs Skia, and is not tested here."""
import copy
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seahorse import config, llm  # noqa: E402
from seahorse.year import script  # noqa: E402

FACT = [{"note": "2. 📓 Memory/Journal/2026-03-01.md", "quote": "Baked bread with Ana"}]


def scene(picture, texts, **more):
    return {"part": "year", "when": "2026-03", "picture": picture, "texts": texts, "show": {}, "facts": FACT, **more}


GOOD = {"scenes": [
    scene("check", ["You opened *the bakery.*"]),
    scene("days", ["Ana is in *{n} of {total} days.*"], show={"shape": "heart"}, count={"words": ["Ána"], "from": "2026-01-01", "to": "2026-12-31"}),
    scene("sunset", ["You closed *for a week.*"], when="2026-01"),
    scene("page", ["You did not finish *the book.*"], part="missed", show={"title": "Bread"}),
], "next": [{"small": "A second", "big": "oven", "date": "2027-02-01", "facts": FACT}]}


class Script(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        journal = Path(folder.name, "2. 📓 Memory/Journal")
        journal.mkdir(parents=True)
        for day in range(1, 9):
            who = "[[Ana]]" if day <= 5 else "Anabel"
            (journal / f"2026-03-{day:02d}.md").write_text(f"---\ntype: journal\n---\nBaked **bread** with {who}.\n", encoding="utf-8")
        patch = mock.patch.object(config, "VAULT", Path(folder.name))
        patch.start()
        self.addCleanup(patch.stop)

    def problems(self, change):
        data = copy.deepcopy(GOOD)
        change(data)
        with self.assertRaises(script.Problems) as caught:
            script.check(data, 2026)
        return " ".join(caught.exception.found)

    def test_code_counts_the_days_and_orders_the_scenes(self):
        found = script.check(copy.deepcopy(GOOD), 2026)
        self.assertEqual([s["picture"] for s in found["scenes"]], ["sunset", "check", "days", "page"])
        self.assertEqual(found["scenes"][2]["texts"], ["Ana is in *5 of 8 days.*"])
        self.assertEqual(found["scenes"][2]["show"]["marks"], [True] * 5 + [False] * 3)
        self.assertEqual(found["next"], [{"small": "A second", "big": "oven."}])

    def test_a_fact_needs_the_exact_words_of_a_note_of_the_vault(self):
        self.assertIn("is not in", self.problems(lambda d: d["scenes"][0].update(facts=[{**FACT[0], "quote": "Baked bread with Rui"}])))
        self.assertIn("does not exist", self.problems(lambda d: d["scenes"][0].update(facts=[{"note": "../../etc/passwd", "quote": "root root root"}])))
        self.assertIn("no fact", self.problems(lambda d: d["scenes"][0].update(facts=[])))

    def test_a_quotation_must_be_in_a_fact(self):
        self.assertIn("quotation marks", self.problems(lambda d: d["scenes"][0].update(texts=['You said "bread is life".'])))

    def test_texts_are_short_and_plain(self):
        self.assertIn("at most 8", self.problems(lambda d: d["scenes"][0].update(texts=["one two three four five six seven eight nine"])))
        self.assertIn("at most 5", self.problems(lambda d: d["scenes"][0].update(picture="punch", show={"carry": "work"}, texts=["one two three four five six"])))
        self.assertIn("percentage", self.problems(lambda d: d["scenes"][0].update(texts=["You did 99% of it."])))

    def test_pictures_are_used_once_and_get_their_fields(self):
        self.assertIn("used before", self.problems(lambda d: d["scenes"][0].update(picture="sunset")))
        self.assertIn("`show.title` is missing", self.problems(lambda d: d["scenes"][3].update(show={})))
        self.assertIn("not in the list", self.problems(lambda d: d["scenes"][0].update(picture="explosion")))

    def test_numbers_names_and_months_come_from_the_notes(self):
        self.assertIn("number 300", self.problems(lambda d: d["scenes"][0].update(texts=["You baked *300 loaves.*"])))
        self.assertIn("Rui is in", self.problems(lambda d: d["scenes"][0].update(picture="people", show={"names": ["Ana", "Rui"]})))
        with mock.patch.object(script.i18n, "words", return_value=["January", "February", "March", "April"]):
            self.assertIn("says April", self.problems(lambda d: d["scenes"][0].update(texts=["In April you opened."])))

    def test_a_calendar_of_a_few_days_is_refused(self):
        days = next(i for i, scene in enumerate(GOOD["scenes"]) if scene["picture"] == "days")
        self.assertIn("looks empty", self.problems(lambda d: d["scenes"][days].update(picture="calendar", show={})))

    def test_a_number_in_a_name_needs_no_quote(self):
        note = config.VAULT / "2. 📓 Memory/Journal/2026-03-02.md"
        note.write_text(note.read_text(encoding="utf-8") + "We watched [[Rocky 43]].\n", encoding="utf-8")
        data = copy.deepcopy(GOOD)
        fact = {"note": "2. 📓 Memory/Journal/2026-03-02.md", "quote": "Baked **bread** with"}
        data["scenes"][0].update(texts=["You watched *Rocky 43.*"], facts=[fact])
        script.check(data, 2026)
        self.assertIn("the number 44", self.problems(lambda d: d["scenes"][0].update(texts=["You watched Rocky 44."], facts=[fact])))

    def test_the_fields_of_a_picture_are_refused_and_not_changed(self):
        flips = {"times": 0, "label": "dentist", "last": "8"}
        self.assertIn("between 1 and 99", self.problems(lambda d: d["scenes"][3].update(picture="flips", show=flips)))
        self.assertIn("highest", self.problems(lambda d: d["scenes"][0].update(picture="rise", show={"values": [9, 2], "labels": ["a", "b"]})))
        self.assertIn("no percentage in `show`", self.problems(lambda d: d["scenes"][0].update(picture="number", show={"value": "99%"})))
        sides = {"left": "Red", "right": "Blue", "winner": "left", "second": "left"}
        self.assertIn("too soon", self.problems(lambda d: d["scenes"][0].update(picture="versus", show=sides, texts=["Two teams.", "One won."])))
        self.assertIn("at most 12", self.problems(lambda d: d["scenes"][0].update(picture="people", show={"names": [""]})))

    def test_a_doubt_is_a_problem(self):
        self.assertIn("not sure", self.problems(lambda d: d.update(doubts=["The date is not clear."])))

    def test_a_punch_is_the_turn_of_the_scene_before_it(self):
        self.assertIn("same `part` and `when`", self.problems(lambda d: d["scenes"][1].update(picture="punch", when="2026-05", count=None, show={"carry": "work"}, texts=["You went *anyway.*"])))

    def test_a_lonely_old_entry_is_not_the_start_of_the_diary(self):
        (config.VAULT / "2. 📓 Memory/Journal/2026-01-02.md").write_text("Ana", encoding="utf-8")
        self.assertEqual(script.check(copy.deepcopy(GOOD), 2026)["scenes"][2]["texts"], ["Ana is in *5 of 8 days.*"])

    def test_what_comes_next_is_still_ahead(self):
        self.assertIn("already past", self.problems(lambda d: d["next"][0].update(date="2026-12-31")))

    def test_a_calendar_has_six_weeks_at_most(self):
        (config.VAULT / "2. 📓 Memory/Journal/2026-06-01.md").write_text("Ana", encoding="utf-8")
        text = self.problems(lambda d: d["scenes"][1].update(picture="calendar", texts=["{n} days"]))
        self.assertIn("more than 6 weeks", text)

    def test_a_count_of_nothing_is_a_problem(self):
        self.assertEqual(sum(script.count(["Zoe"], date(2026, 1, 1), date(2026, 12, 31)).values()), 0)
        self.assertIn("0 days", self.problems(lambda d: d["scenes"][1]["count"].update(words=["Zoe"])))

    def test_the_model_gets_the_problems_and_corrects_them(self):
        wrong = copy.deepcopy(GOOD)
        wrong["scenes"][0]["texts"] = ["You opened it!"]
        answers = [llm.Answer(f"<answer>{json.dumps(d)}</answer>", "s1", False) for d in (wrong, GOOD)]
        with mock.patch.object(llm, "run", side_effect=answers) as run, mock.patch.object(script.studio, "tried", return_value=[]):
            self.assertEqual(len(script.write(2026)["scenes"]), 4)
        self.assertEqual(run.call_args.kwargs["session"], "s1")
        self.assertIn("no exclamation mark", run.call_args.args[0])

    def test_a_film_that_is_too_long_goes_back(self):
        answer = llm.Answer(f"<answer>{json.dumps(GOOD)}</answer>", "s1", False)
        with mock.patch.object(llm, "run", return_value=answer), mock.patch.object(script.studio, "tried", return_value=["The film lasts 120 seconds."]), \
                self.assertRaises(script.Problems):
            script.write(2026)

    def test_every_picture_of_the_prompt_can_be_drawn(self):
        source = (Path(script.__file__).parent / "visuals.py").read_text(encoding="utf-8")
        for name in script.PICTURES:
            self.assertIn(f'"{name}": ', source.split("VISUALS = ")[1].split("\n")[0])


if __name__ == "__main__":
    unittest.main()
