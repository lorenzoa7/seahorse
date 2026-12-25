## Task: Reviewer
Validator output:
```text
$lint
```
Notes changed in the last 24 hours:
$changed
Do these steps, in this order:
1. Fix the validator errors.
2. Compare each changed note with the engrams it cites in `source` or in `^[[...]]`. If the note claims something the engrams do not say, fix the note. Concrete details from the engrams, such as numbers, dates and names, must stay.
3. Check the other way too: read each engram integrated in the last 24 hours, and check that every fact, memory, story, feeling, opinion and plan in it is in at least one note. File what is missing, as Principle 2 of _AGENTS.md says.
4. Merge duplicate People pages, and combine their aliases, stories and appearances.
5. Create a People page for each real person who has no page yet, as Principle 5 of _AGENTS.md says: a person with a relationship to $user, a story, a date such as a birthday, or a mention in an answer to Seahorse gets one at once, and any other real person when they appear in two or more engrams or notes. Fictional characters never get People pages.
6. People fields. These People pages tell a birthday in their text but have no `birthday` field:
$people
   For each one, read the page and set `birthday` when it gives a day and a month: `YYYY-MM-DD`, or `--MM-DD` when the year is unknown. Set `keep_in_touch` and `last_contact` too when the page says them, as _Vocabulary.md says. On the own notes of $user, change only these frontmatter fields, never the text. Never guess a date.
7. Open tasks with a `due` date that are things that happen on that day, such as an appointment, a flight, a show or a meeting, and have no `event` field: set `event: true`, as _Vocabulary.md says. A bill, a document or a renewal is a deadline: leave it as it is.
8. Split notes over 200 lines.
9. Add missing links between notes about the same subject.
10. Update `6. ⚙️ System/_Messenger/Calibration.md` from the reactions in `6. ⚙️ System/_Messenger/Messages.md`. Leave its `## Stopped reminders` section as code wrote it: code owns that section.
11. Rewrite the area summaries and `_Seahorse.md` where they are out of date. Only the Reviewer rewrites them.
Create no content that does not come from engrams or from the own notes of $user. At night, prefer to remove and reorganize.
The notes of $user, marked `written_by: owner`, are sources, not something to review: never split, merge, rewrite or reformat them. Check the other notes against them.
Lists: a wish in `1. 🎯 Intention/Wishlist/` with `done: true` moves to the same subfolder under `2. 📓 Memory/Experiences/`, with `type: experience`. Purchases are the exception: they stay in Shopping.
$measure
Tasks: fill in the missing `tags`, `estimate` and `subject`, and `points` when $user measures the week in points, of the task notes in `1. 🎯 Intention/Tasks/`, and reuse the tags that exist. Merge duplicate tasks. Never rename or delete a task that $user created.
