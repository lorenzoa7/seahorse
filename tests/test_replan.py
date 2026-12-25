"""Tests of the plan that follows the life of the user: the measure of tasks (hours or points), the room of each day,
the answer of the model and the limits that code keeps, the run after a change, and the migration of 1.6.0. They never
call an AI or Telegram."""
from test_seahorse import Base, write, task  # sets up the throwaway vault
from test_week import TestAgents as MorningBase, WeekBase, fields, text

import json
import unittest
from datetime import date, datetime

from seahorse import agents, config, messenger, migrations, notes, now, people, replan, settings, tasks, vault, week, week_image

TZ = config.TIMEZONE
WEDNESDAY = date(2026, 10, 7)
SITUATION = "---\ntype: summary\nupdated: 2026-10-05\n---\n## Now\n- {now}\n## History\n"


def in_points(case, points: int = 4) -> None:
    old = config.MEASURE, config.DAILY_POINTS
    config.MEASURE, config.DAILY_POINTS = "points", points
    case.addCleanup(lambda: (setattr(config, "MEASURE", old[0]), setattr(config, "DAILY_POINTS", old[1])))


def situation(now_line: str) -> None:
    write(replan.situation_path(), SITUATION.format(now=now_line))


def plan(**values) -> str:
    return json.dumps(values, ensure_ascii=False)


class TestPoints(WeekBase):
    def setUp(self):
        super().setUp()
        in_points(self)

    def test_sizes(self):
        self.assertEqual([week.points(x) for x in ("2 pts", "1 pt", "3 pontos?", "2 puntos", "2h", "2")], [2, 1, 3, 2, 0, 0])
        self.assertEqual([week.size(e, p) for e, p in (("15m", ""), ("1h?", ""), ("3h", ""), ("3h", "1"), ("", ""))], [1, 2, 3, 1, 1])

    def test_a_week_in_hours_becomes_a_week_in_points_and_back(self):
        task("Read")
        path = self.week_file(Wed="\n> - [ ] [[Read]] (1h) ⚠️ due Thu\n> - [x] [[Old]] (2h)")
        week.refresh(WEDNESDAY)
        self.assertIn("> [!day] Wed 07/10 · 4 of 4 pts\n> - [ ] [[Read]] (2 pts) ⚠️ due Thu\n> - [x] [[Old]] (2h)", text(path))
        self.assertFalse(week.refresh(WEDNESDAY))
        config.MEASURE = "hours"
        week.refresh(WEDNESDAY)
        self.assertIn("> [!day] Wed 07/10 · 2h15 of 4h\n> - [ ] [[Read]] (15m) ⚠️ due Thu", text(path))

    def test_a_new_week_and_a_planned_task(self):
        note = task("Call the bank")
        notes.set_field(note, "planned", "2026-10-08")
        notes.set_field(note, "points", "3")
        path = week.create_if_missing(self.today)
        self.assertIn("daily_capacity: 4 pts\n", text(path))
        week.place(WEDNESDAY)
        self.assertIn("> [!day] Thu 08/10 · 3 of 4 pts\n> - [ ] [[Call the bank]] (3 pts)\n", text(path))
        self.assertEqual(week.problems(path), [])

    def test_ten_small_tasks_do_not_fit_in_a_day(self):
        for i in range(10):
            task(f"Small {i}")
        self.week_file(Mon="".join(f"\n> - [ ] [[Small {i}]] (10m)" for i in range(10)))
        week.reschedule(WEDNESDAY)
        self.assertEqual([len(d.items) for d in week.read(WEDNESDAY).days], [0, 0, 4, 4, 2, 0, 0])

    def test_the_images(self):
        self.week_file(Wed="\n> - [ ] [[Read]] (3 pts)\n> - [ ] [[Run]] (2 pts)")
        w = week.read(WEDNESDAY)
        self.assertEqual(week_image._hours(w.days[2], set()), ("5/4 pts", True))
        self.assertTrue(week_image.week_png(WEDNESDAY) and week_image.day_png(WEDNESDAY))

    def test_the_time_of_a_task_stays_for_now(self):
        task("Read")
        self.week_file(Wed="\n> - [ ] [[Read]] (2 pts)")
        self.assertEqual([c.minutes for c in now.candidates(WEDNESDAY)], [15])


class TestRoom(WeekBase):
    def test_a_day_with_no_room_takes_nothing(self):
        task("Book the doctor")
        path = self.week_file(Mon="\n> - [ ] [[Book the doctor]] (30m)")
        write(path, text(path).replace("Wed 07/10 · 0h of 4h", "Wed 07/10 · 0h of 0h"))
        self.assertEqual([str(m) for m in week.reschedule(WEDNESDAY)], ["Book the doctor: mon → thu"])
        self.assertIn("Wed 07/10 · 0h of 0h", text(path))  # a title written again keeps the room
        self.assertEqual(people.best_day(WEDNESDAY, WEDNESDAY, "1h"), WEDNESDAY)

    def test_a_task_that_waits_leaves_the_week_and_counts_nothing(self):
        note = task("Fix the car")
        notes.set_field(note, "not_before", "2026-10-20")
        self.week_file(Mon="\n> - [ ] [[Fix the car]] (30m)")
        self.assertEqual([m.reason for m in week.reschedule(WEDNESDAY)], ["not yet"])
        self.assertNotIn("postponed", fields(note))
        self.assertEqual(now.candidates(WEDNESDAY), [])

    def test_the_third_slip_takes_the_task_out(self):
        note = task("Learn Rust")
        notes.set_field(note, "moved", "2")
        self.week_file(Mon="\n> - [ ] [[Learn Rust]] (30m)")
        moves = week.reschedule(WEDNESDAY)
        self.assertEqual([(m.new, m.reason) for m in moves], [(None, "slipped")])
        self.assertIn("ask whether it is done already", week.describe(moves[0], WEDNESDAY))

    def test_the_messenger_leaves_the_open_tasks_for_the_morning(self):
        task("Read")
        path = self.week_file(Mon="\n> - [ ] [[Read]] (30m)")
        before = text(path)
        week.place(WEDNESDAY)
        self.assertEqual(before.count("[[Read]]"), text(path).count("[[Read]]"))
        self.assertEqual([i.name for i in week.read(WEDNESDAY).days[0].items], ["Read"])


class TestApply(WeekBase):
    def setUp(self):
        super().setUp()
        in_points(self)

    def apply(self, **values):
        b = replan.board(WEDNESDAY)
        moves = replan.apply(b, replan.parse(plan(**values)))
        return b, {m.name: m for m in moves}

    def names(self, b) -> dict[int, list[str]]:
        return {d.date.day: [i.name for i in d.items] for d in b.weeks[0].days if d.items}

    def test_an_answer_that_is_not_a_plan(self):
        for bad in ("", "I moved it", "{broken", "[]", '{"why": "x"}'):
            self.assertIsNone(replan.parse(bad))
        found = replan.parse('Here: {"days": [{"date": "soon", "tasks": ["A"]}, 3, {"date": "2026-10-08", "tasks": "A", "room": "lots"}], "out": null}')
        self.assertEqual((found.days, found.rooms), ({date(2026, 10, 8): []}, {}))

    def test_what_waits_comes_back_on_its_day_and_is_no_slip(self):
        note = task("Fix the car")
        self.week_file(Mon="\n> - [ ] [[Fix the car]] (3 pts)")
        b, moves = self.apply(days=[], out=[{"task": "[[Fix the car]]", "why": "the car is at the garage", "not_before": "2026-10-20"}])
        self.assertEqual(self.names(b), {})
        self.assertEqual((fields(note)["not_before"], "moved" in fields(note)), ("2026-10-20", False))
        self.assertEqual(week.describe(moves["Fix the car"], WEDNESDAY),
                         "Fix the car: Monday 05/10 → out of the week until Tuesday 20/10 (the car is at the garage); it waits in the open tasks")

    def test_the_limit_of_a_day_holds_whatever_the_model_says(self):
        for name in ("A", "B", "C"):
            task(name)
        self.week_file(Mon="\n> - [ ] [[A]] (2 pts)\n> - [ ] [[B]] (2 pts)\n> - [ ] [[C]] (2 pts)")
        b, moves = self.apply(days=[{"date": "2026-10-07", "room": "9 pts", "tasks": ["A", "B", "C", "Not a task"]}])
        self.assertEqual(self.names(b), {7: ["A", "B"]})
        self.assertEqual((b.ahead[0].capacity, moves["C"].new, moves["C"].reason), (4, None, "no room"))

    def test_a_day_with_less_room_lets_go_of_what_does_not_fit(self):
        task("Clean the house")
        task("Pay the bill", date(2026, 10, 8))
        task("Write the report", tags="[work]")
        chosen = task("Call mom")
        notes.set_field(chosen, "planned", "2026-10-08")
        self.week_file(Thu="\n> - [ ] [[Clean the house]] (3 pts)\n> - [ ] [[Pay the bill]] (1 pt)\n> - [ ] [[Write the report]] (3 pts)\n> - [ ] [[Call mom]] (1 pt)")
        b, moves = self.apply(days=[{"date": "2026-10-08", "room": "0 pts", "why": "you have a fever", "tasks": []}])
        self.assertEqual(self.names(b), {8: ["Pay the bill", "Write the report", "Call mom"]})  # due, work, chosen
        self.assertEqual({n: m.reason for n, m in moves.items()}, {"Clean the house": "you have a fever"})

    def test_a_day_the_user_chose_is_not_moved(self):
        note = task("Call mom")
        notes.set_field(note, "planned", "2026-10-09")
        self.week_file(Fri="\n> - [ ] [[Call mom]] (1 pt)")
        b, moves = self.apply(days=[{"date": "2026-10-08", "tasks": ["Call mom"]}], out=[{"task": "Call mom"}])
        self.assertEqual((self.names(b), moves), ({9: ["Call mom"]}, {}))

    def test_an_appointment_is_not_moved(self):
        note = task("Graduation of Ana", date(2026, 10, 9))
        notes.set_field(note, "event", "true")
        self.week_file(Fri="\n> - [ ] [[Graduation of Ana]] (2 pts)")
        b, moves = self.apply(days=[{"date": "2026-10-09", "room": "0 pts", "tasks": []}], out=[{"task": "Graduation of Ana", "why": "you are ill"}])
        self.assertEqual((self.names(b), moves), ({9: ["Graduation of Ana"]}, {}))

    def test_a_past_day_a_done_and_a_stuck_task(self):
        task("Done", done=True)
        stuck = task("Stuck")
        notes.set_field(stuck, "moved", "5")
        task("Read")
        self.week_file(Mon="\n> - [ ] [[Read]] (1 pt)")
        b, moves = self.apply(days=[{"date": "2026-10-06", "tasks": ["Read"]}, {"date": "2026-10-08", "tasks": ["Done", "Stuck"]}])
        self.assertEqual((self.names(b), moves), ({5: ["Read"]}, {}))  # only the user brings back a stuck task

    def test_a_task_that_only_works_now_comes_in(self):
        task("Visit the old school")
        self.week_file()
        b, moves = self.apply(days=[{"date": "2026-10-07", "tasks": ["Visit the old school"]}])
        self.assertEqual(self.names(b), {7: ["Visit the old school"]})
        self.assertEqual(week.describe(moves["Visit the old school"], WEDNESDAY), "Visit the old school: the open tasks → today")
        week.record_moves(list(moves.values()))
        self.assertEqual([(m.old, m.new) for m in week.take_moves()], [(None, WEDNESDAY)])


class TestRuns(MorningBase):
    """The runs, with a fake AI and a fake Telegram, on Wednesday 07/10 at 10:30."""

    def setUp(self):
        super().setUp()
        in_points(self)
        replan.STATE.unlink(missing_ok=True)
        old = config.QUIET_FROM, config.QUIET_UNTIL
        config.QUIET_FROM = config.QUIET_UNTIL = 0
        self.addCleanup(lambda: (setattr(config, "QUIET_FROM", old[0]), setattr(config, "QUIET_UNTIL", old[1])))

    def away(self) -> str:
        return plan(why="You are in another city until 12/10 and the fence is at home.",
                    days=[{"date": f"2026-10-{d:02d}", "room": "0 pts", "why": "away", "tasks": []} for d in range(7, 12)],
                    out=[{"task": "Paint the fence", "why": "the fence is at home", "not_before": "2026-10-13"}], question="")

    def test_a_week_away_stays_empty(self):
        """The plan left the days of the trip empty, and the open tasks of the days before must not fill them."""
        for name in ("Paint the fence", "Return the book", "Buy a lamp"):
            task(name)
        path = self.week_file(Tue="\n> - [ ] [[Paint the fence]] (3 pts)\n> - [ ] [[Return the book]] (2 pts)\n> - [ ] [[Buy a lamp]] (1 pt)")
        week.place(WEDNESDAY)  # the Messenger, at midnight
        self.answers = [self.away(), "☀️ Wednesday"]
        self.agents.morning()
        w = week.read(WEDNESDAY)
        self.assertEqual([i.name for d in w.days if d.date >= WEDNESDAY for i in d.items], [])
        self.assertIn("Wed 07/10 · 0 of 0 pts", text(path))
        self.assertEqual([role for role, _ in self.prompts], ["replan", "morning"])
        self.assertIn("Paint the fence: Tuesday 06/10 → out of the week until Tuesday 13/10", self.prompts[1][1])
        self.assertIn("You are in another city until 12/10", self.prompts[1][1])

    def test_a_change_makes_the_plan_again_and_tells_the_user(self):
        task("Clean the house")
        self.week_file(Thu="\n> - [ ] [[Clean the house]] (3 pts)")
        situation("At home, a normal week")
        self.assertIsNone(self.agents.follow_situation())  # before the morning run it is no change
        replan.remember(WEDNESDAY)
        self.assertIsNone(self.agents.follow_situation())
        situation("Ill since 2026-10-07, in bed")
        self.answers = [plan(why="You are ill, so Thursday is for rest.", days=[{"date": "2026-10-08", "room": "0 pts", "why": "you are ill", "tasks": []}])]
        self.agents.follow_situation()
        self.assertEqual(self.sent, ["🗓️ You are ill, so Thursday is for rest.\n\n• Clean the house: out of the week (you are ill)"])
        self.assertIsNone(self.agents.follow_situation())  # once
        self.assertEqual(len(self.prompts), 1)

    def test_in_the_quiet_hours_the_morning_tells_it(self):
        task("Clean the house")
        self.week_file(Thu="\n> - [ ] [[Clean the house]] (3 pts)")
        replan.remember(WEDNESDAY)
        situation("Guests until Sunday")
        config.QUIET_UNTIL = 23 * 60
        self.answers = [plan(days=[], out=[{"task": "Clean the house", "why": "guests"}])]
        self.agents.follow_situation()
        self.assertEqual(self.sent, [])
        self.assertEqual([m["name"] for m in week._load("moves.json", [])], ["Clean the house"])

    def test_the_model_cannot_write_the_week_itself(self):
        task("Read")
        path = self.week_file(Thu="\n> - [ ] [[Read]] (2 pts)")

        def vandal():
            write(path, "nothing left")
            return plan(days=[])
        self.answers = [vandal]
        result = replan.run(WEDNESDAY, "morning")
        self.assertEqual((result.error, result.moves), ("", []))
        self.assertIn("> - [ ] [[Read]] (2 pts)", text(path))

    def test_last_week_changes_only_when_a_task_leaves_it(self):
        task("Read")
        last = self.other_week("2026-W40", [("Mon", "28/09"), ("Tue", "29/09"), ("Wed", "30/09"), ("Thu", "01/10"),
                                            ("Fri", "02/10"), ("Sat", "03/10"), ("Sun", "04/10")], Fri="\n> - [x] [[Read]] (1h)")
        self.week_file()
        before = text(last)
        self.answers = [plan(days=[])]
        replan.run(WEDNESDAY, "morning")
        self.assertEqual(text(last), before)

    def test_when_the_model_fails_code_moves_alone(self):
        task("Read")
        self.week_file(Mon="\n> - [ ] [[Read]] (2 pts)")
        self.answers = [None, "☀️ Wednesday"]
        self.agents.morning()
        self.assertEqual([i.name for i in week.read(WEDNESDAY).day(WEDNESDAY).items], ["Read"])
        self.assertTrue(replan.ran(WEDNESDAY))

    def test_a_morning_that_never_came(self):
        at = lambda h, m: datetime(2026, 10, 7, h, m, tzinfo=TZ)  # noqa: E731
        self.assertEqual([replan.late(at(8, 30)), replan.late(at(9, 30))], [False, True])
        replan.remember(WEDNESDAY)
        self.assertFalse(replan.late(at(12, 0)))

    def test_the_prompt_says_what_the_model_must_know(self):
        note = task("Fix the car", date(2026, 10, 20))
        notes.set_field(note, "needs", "the car")
        notes.set_field(note, "moved", "2")
        self.week_file(Mon="\n> - [ ] [[Fix the car]] (3 pts)")
        self.answers = [plan(days=[])]
        replan.run(WEDNESDAY, "morning")
        prompt = self.prompts[0][1]
        self.assertIn("- Fix the car · it was on Monday 2026-10-05 · 3 pts · due 2026-10-20 · needs: the car · planned and not done 2 times", prompt)
        self.assertIn("points of effort, not in hours", prompt)
        self.assertNotIn("$", prompt.replace("$HOME", ""))


# the tests of the base class run in their own file
for _name in [n for n in dir(MorningBase) if n.startswith("test_")]:
    setattr(TestRuns, _name, None)
del MorningBase


class TestSettings(Base):
    def test_points_in_the_chat(self):
        self.assertEqual(settings.parse("⚙ measure=points; daily_points=5"), {"measure": "points", "daily_points": "5"})
        self.assertEqual(settings.parse("⚙ measure=stars; daily_points=0"), {})
        self.assertEqual(settings.describe({"measure": "points"}), ["Size of tasks: hours, 4h a day → points, 4 a day"])


class TestMigration(Base):
    def test_an_old_vault_gets_the_rules_once(self):
        vault.create(self.today)
        names = ("_AGENTS.md", "_Vocabulary.md")
        read = lambda name: (config.SYSTEM / name).read_text(encoding="utf-8")  # noqa: E731
        fresh = {name: read(name) for name in names}
        fill = lambda s: vault.fill(s, self.today)  # noqa: E731
        old = fresh["_AGENTS.md"].replace(fill(migrations.WEEK_1_6_0[1]), fill(migrations.WEEK_1_6_0[0]))
        for line in (migrations.SITUATION_RULE, migrations.REPLANNER_ROW):
            old = old.replace(fill(line) + "\n", "")
        words = fresh["_Vocabulary.md"].replace(fill(migrations.MOVED_1_6_0[1]), fill(migrations.MOVED_1_6_0[0]))
        for row in migrations.TASK_ROWS_1_6_0:
            words = words.replace(fill(row) + "\n", "")
        self.assertNotIn("not_before", old.replace("`not_before`", "") + words)
        for name, content in zip(names, (old, words)):
            self.assertNotEqual(content, fresh[name])
            write(config.SYSTEM / name, content)
        for _ in range(2):
            migrations._to_1_6_0()
            self.assertEqual({name: read(name) for name in names}, fresh)
        self.assertTrue(replan.situation_path().exists())


if __name__ == "__main__":
    unittest.main()
