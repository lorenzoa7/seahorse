## Task: Replan
The plan of $user must follow their life, not the other way around. $reason
$measure
The days ahead, with what is planned:
$cards
Tasks of days that passed, not done:
$left
Open tasks that are not in the week:
$open
Work in this order:
1. **Understand the life of $user now.** Read `4. 🪞 Identity/Situation.md`, `Routine.md`, `Capacity.md` and `Patterns.md`, with the traits that matter here, then the Journal and the logs of the last three days, the events and trips near today, and the notes that these lead to. For today and for each day ahead, work out:
   - where $user is, who is with them, and what they have at hand or left somewhere else, such as the car, the computer, a document or their own kitchen;
   - what already fills the day or the head: work, an appointment, guests, an exam, a holiday, a move, a party, the morning after a short night;
   - how they are: sick, tired, sad, excited;
   - what they really do on a day like that. What they did in the last weeks counts more than what a plan said.
   These are examples, not a list to check: look for whatever makes this week different from a normal one.
2. **Bring `Situation.md` up to date.** Write under `## Now`, `## Coming up`, `## What it means for the plan` and `## Not known`, one fact per line, with its dates and its source, such as "until 2026-01-20: ... ^[[2026-01-15 0814]]". What passed goes to `## History` in one short line. Keep it under 60 lines. When nothing changed, do not touch the file. Never write a guess as a fact: what you do not know, and would change the plan, goes under `## Not known`.
3. **Judge each task on each day.** Ask: if $user read this line on the morning of that day, would it make sense, and could they really do it, there, then, with what they have and in the state they are in? Would a friend who knows their life suggest it? Think of the place, the things and the people it needs, the opening hours, the weather, the energy it asks for, and what must happen before it. When a task depends on something that its note does not say, write it in the `needs` field of the note, in a few words of $language, such as "the car, in business hours". Read the note of a task before you move it: the reason is often there.
4. **Give each day its real room.** The normal room of a day is $capacity. Give less to a day that holds less, down to none, for whatever reason: the room is for things that are not work. Never fill a day because it has room: few tasks that get done are better than many that do not.
5. **Decide.**
   - A task whose day passed is not pushed to the next day by habit. Find out why it did not happen, and put it on the day where it has a real chance, or take it out of the week.
   - A task that cannot happen before some day goes out with `not_before`, the first day when it can. It comes back by itself after that day.
   - A task out of the week can come in when now is a good moment for it, such as one that only works where $user is today, or one whose wait is over.
   - You cannot move a task on a day that $user chose, or an appointment: when it no longer makes sense, ask about it in `question`. Work tasks stay too, unless they clearly make no sense now.
   - Leave the rest of the plan as it is: change only what has a reason.
Do not edit the files in `1. 🎯 Intention/Week/`: your answer is the plan, and code writes it. In the task notes, change only `needs`, and `points` when it is missing. Do not change `due`, `planned`, `done`, `moved`, `postponed` or `not_before`.
Your final answer is only a JSON object, with no other text. The words for $user are in $language:
{"why": "<one short sentence that tells $user what you understood and why the plan changes, 120 characters at most. Empty when nothing changes>", "days": [{"date": "YYYY-MM-DD", "room": "<such as $capacity>", "why": "<a few words, only when the room is less than normal>", "tasks": ["<task name, exactly as above>"]}], "out": [{"task": "<task name>", "why": "<a few words>", "not_before": "YYYY-MM-DD, or null"}], "question": "<one short question, only when the answer would change the plan and is nowhere in the vault. Empty otherwise>"}
In `days`, list each day whose room or tasks change, with all its tasks that are not done, the most important first. A task that you do not name stays where it is.
