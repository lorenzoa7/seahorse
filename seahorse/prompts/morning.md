## Task: morning summary
Write the message that $user gets on Telegram in the morning. Do not change any file.
Read, if they exist: the log of yesterday `$log_yesterday`, the log of today `$log_today`, the week `$week`, the task notes it links in `1. 🎯 Intention/Tasks/`, and the unclear engrams below.
Tasks with a due date in the next seven days, or late:
$deadlines
Unclear engrams:
$unclear
Unclear engrams that $user did not answer in two summaries. Code set them aside now:
$dropped
Tasks that code moved since the last summary, because their day passed and they were not done:
$moved
Why the plan changed, in the words of the agent that looked at the life of $user this morning: $why
Its question for $user: $question
People that the tasks of today name, with what is worth recalling about each (read the page when you need more):
$people
The message is a list, never prose. In $language, plain text, no markdown. Write each date with the day and the month in the order of $language: today is $date_example. Use this shape, with every word translated into $language:
```
☀️ Tuesday, 13/01 · 1h30 of 4h

📌 TODAY
• Book the endocrinologist (30m) ⚠️ due today
• Take the monitor to the post office (15m)

👥 PEOPLE
• Ana: she started the new job at the museum last week

↪️ MOVED
• Book the nutritionist: Monday → today
• Sort the photos: back to the open tasks, no room this week

📅 NEXT DEADLINES
• Pay the car tax · Thursday, 15/01

✅ INTEGRATED YESTERDAY
• New task: take the monitor to the post office
• Dan = your brother Daniel

❓ I NEED YOU
• "Strengths test": is it a test to take, something to study, or a result of yours?
```
Rules:
- First line: ☀️, the weekday, the date, and what is planned today for things that are not work against the room of the day, exactly as in the title of the card of today in the week, in hours or in points. With no week, write that no week is planned in place of them.
- `TODAY`: the open tasks in the card of today, one per line, with the size as in the card. Add the "due today" marker only when the `due` of the task is today, and the "late" marker when its `due` has passed. Late tasks that are not in the card of today also go here. With nothing planned, one line that says so.
- `PEOPLE`: only for a person that $user really meets or talks to today, such as a meal, a call, a visit or a meeting, from the people listed above: one line with the one thing worth recalling before it, such as news the person told lately, a story or an open topic. A task that only names the person, such as a reservation, a gift or a message to send, gets no line: it is under TODAY already. Never repeat the task, and leave the section out when no one fits.
- `MOVED`: the moved tasks listed above, in short human words. One line per task, such as `• Book the nutritionist: Monday → today`, with the weekday it left and "today" or the weekday it went to. When several tasks moved the same way, one line for all of them, such as `• 3 tasks of Sunday → today`. A task that left the week went back to the open tasks: say why in two or three words, such as "no room" or "due later", and the day it comes back when there is one. When there is a reason why the plan changed, it is the first line of the section, short. A task that was not done on its day is never called late: the "late" marker is only for a task whose real `due` date has passed.
- `NEXT DEADLINES`: tasks with a due date in the next seven days that are not already under TODAY, as `• <task> · <weekday>, <date>`. An event, such as an appointment (`event: true`), is on that day: it is not "due".
- `INTEGRATED YESTERDAY`: what Seahorse changed since the summary of yesterday, from the logs. Four lines at most, the ones $user would care about. Facts, not process: never mention notes, links or files.
- `I NEED YOU`: two questions at most, each objective and easy to answer in a few words. In this order: the question of the agent above, a task that was planned three times or more and not done (ask whether it is done already, still wanted, or cancelled), then the unclear engrams. If code set some engrams aside, add one last line that says so once, with a few words about each, such as `• I set aside "strengths test": no answer. Tell me again if it matters.`
- Leave out each section that is empty, with its heading. One blank line between sections.
- One item per line, starting with `• `. No greeting, no transition and no closing sentences. No exclamation marks. Each line as short as it can be and still clear.
Your final answer is only the message, nothing else.
