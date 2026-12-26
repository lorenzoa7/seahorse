# Changelog

Each version is also a GitHub release. The bot sends these notes when a new version is out.

## 1.7.0

New:
- **The film of your year.** On January 1, at noon, Seahorse sends you a short film of your year, with music and motion: what changed, the stories that you would tell, who was with you, what did not happen and what comes next. Every moment comes from your notes, with a quote that proves it.
- **You see the moments first.** On December 30 you get the list. Tap the button to make the film, or reply in text or voice to change something, such as "take out the trip". With no answer, the film arrives anyway.
- **A letter that only you read.** It comes with the film: what changed in you, what repeated, one thing to do better, and at most three goals for the new year.
- `/retro 2026` sends the film and the letter of that year again.

## 1.6.2

Better:
- **Your questions use less of your plan.** The middle model answers them again, now with more thought than before 1.6.1. With the rules of 1.6.1, its answers are about as good as those of the deepest model, for less.

## 1.6.1

Better:
- **Short answers that choose.** When you ask for something that needs judgment, such as "what happened that I can tell my family?" or "what can I do tonight?", Seahorse compares what it found and sends only the best, three at most, each with the detail that makes it worth it. A list that you ask for, such as your movies, still comes complete.
- **The deepest model answers your questions**, in place of the middle one. To go back, or to save the limits of your plan, set `deep` in `[ai.models]`.
- **The newest models.** Seahorse now keeps the Claude Code on its machine up to date, once a day and at each start, because an old one stays on old models. `/status` shows the models that ran last.

Fixed:
- An answer no longer comes with a note such as "I am reading your journal", or with only that note.

## 1.6.0

New:
- **The plan follows your life.** Every morning Seahorse looks at how your life is now: where you are, what is going on, how your days are and what you can really do. Then it decides which tasks make sense today and in the next days, and which ones wait. It keeps what it understood in the new note `Situation` in Identity, which you can read and edit.
- **It reacts when something changes.** Tell Seahorse that you are ill, that you have guests, that the car broke or that you are away, and it makes the plan again at once and tells you what moved and why.
- **Points in place of hours.** A task can have an effort from 1 to 3 points, and a day holds a few points, 4 by default. Tell Seahorse "count tasks in points, 4 a day", or stay with hours, as before. The setup asks it too, and `/settings` shows it.

Better:
- **No more tasks pushed from day to day.** A task that you did not do no longer moves to the next day at midnight only because there is room. A day can have less room than the others, down to none.
- **A task that slips three times leaves the week.** Seahorse asks whether it is done, still wanted, or cancelled.
- `/now` does not suggest a task that you cannot do where you are.

## 1.5.2

Fixed:
- **No wrong count above a list.** A list no longer starts with the number of its items. The model wrote the number before the list, so the number was sometimes wrong.
- **Lists always have "•".** When a model writes a list with "*" or "-", Seahorse changes it to "•" before it sends the message, and removes "**".

## 1.5.1

Better:
- **Messages that are easy to read.** Every message that a model writes for you follows the same rules: one idea per line, a list with "•" for two or more things, and a blank line between the parts. A list of movies, tasks or options no longer comes as one long sentence with commas. The summary of a research can have line breaks too.

## 1.5.0

New:
- **Questions get an answer at once.** A fast model reads each text and voice message first, while Telegram shows "typing…". A question, such as "send my list of movies", gets its answer with no "Saved" message. A message that tells something and also asks, such as "I went to the dentist today, when is the next one?", is saved and answered. When the fast model fails, the message is saved, as before.
- **Appointments.** A dentist appointment, a flight, a show or a meeting is an event, not a deadline. Its reminder says only the day, such as "It is Monday, 11/09", with no Done or Later buttons, and Seahorse closes it when the day passes. The nightly Reviewer marks the appointments that you have already.
- **Pause.** After a week with no message from you, Seahorse asks once whether to pause. While it is paused, it starts nothing: no morning summary, reminders, conversations, weekly plan or retro. It still saves and answers what you send. Send `/pause` and `/resume` at any time. After "Continue", it does not ask again for 30 days.

Better:
- **Fix shows what was saved.** ✏️ Fix asks what is wrong in what Seahorse saved, not in your words. When you correct a name, Seahorse renames its note and every link to it, and keeps the old spelling as an alias.
- **A title alone goes to your Wishlist.** Send only "Nippon Sangoku" or "Hades 2", with no opinion and no past tense, and it goes to the Wishlist with no question. If you watched or played it, tap ✏️ Fix.
- **People in the morning summary.** The separate message about a person that you meet today is gone. Now the morning summary has one line about each person that you really meet or talk to today, under 👥 PEOPLE.
- **No birthday message to copy.** On a birthday, Seahorse reminds you, and a week before it brings the gift idea. It no longer writes a message for you to send.
- **One emoji for each kind of message.** Each message that comes back on a schedule starts with its own emoji: ☀️ summary, ⏰ reminder, 🗓️ week, 🪞 retro, 📔 check-in, 🎂 birthday, 🔎 research. A spontaneous conversation has none.

## 1.4.2

- A question that you ask Seahorse no longer ends in "I could not file 1 capture(s) after 3 tries". Seahorse answers your question at once; then, with some AI models such as Codex, the question stayed waiting to be filed, and after three tries came that alert. Now the Integrator is told that the question was answered, and a question that stays waiting is set aside quietly. Its text stays in your notes.

## 1.4.1

- After an update, the message on Telegram links to the notes of the new version on GitHub. It starts with the update after this one: the version that updates sends the message.

## 1.4.0

New:
- **A question in the moment.** When one missing detail would make your notes much better, such as the day you watched a movie or who a new person is, Seahorse asks it in its answer to your message, while you are still there. Just answer: your next message completes the same notes. It asks at most one thing, only when it matters, and less when you do not answer.
- **Change settings in the chat.** Tell Seahorse "no messages before 9" or "plan my week on Saturday". It shows the change, and makes it when you tap the button. This works for the quiet hours, the morning summary, the weekly plan, the messages a day and the time zone. `/settings` shows them all.

Better:
- When Seahorse is not sure about a message, you can just answer. You do not need to reply to its message.

## 1.3.4

- Every message writes dates in the order of your language: 10/24 in English, 24/10 in Portuguese and Spanish. Before, the reply to a capture and the answer to a question could write 24/10 in English.

## 1.3.3

- In the image of your week, each task, experience and note is an item of its own: a blue square starts it, and a thin line separates it from the next. A long name that needs two lines stays inside its item.

## 1.3.2

- `/retro` shows this week, as it is today. Send `retro last week` (or `/retro last week`) to see the week before.
- The image of your week shows every task, experience and note while it fits one phone screen. Only a very full week shows "+N more".
- "Did" lists every task that you finished, not only the 3 longest.
- "Lived" no longer shows the number of journal days.
- "Learned" shows only notes of knowledge: a project or the main note of a subject is not something you learned.

## 1.3.1

- Your week shows only what the week lived. A movie, a book or a trip counts in a week only when it happened in that week, not when Seahorse filed it. A favorite movie from years ago no longer shows as this week.
- Seahorse writes the day that an experience happened ("last night", "on Saturday"). When you give no date, or it happened long ago, the date stays empty. It never writes the date of today for it.
- The image of your week is simpler: what you did, lived and learned, and the pattern of the week. "Lived" shows up to 10 items.

## 1.3.0

New:
- **People.** Seahorse keeps the stories of the people in your life and brings them back: a week before a birthday (with your gift idea), on the day (with a message you can send), before you meet someone, and when someone you want to keep in touch with has been quiet for too long.
- **`/now`.** Send "I have 30 min", `/now`, or tap 🎲 under the morning summary. Seahorse picks one task that fits, says why, gives a first step, and asks later if you finished.
- **Your week.** Every Sunday, before the plan, one image of the week: what you did, lived and learned, who you met, and one pattern with the change it makes next week. Send `retro` to see it again.
- **Photos and files.** Send a photo, a PDF or a file with a caption: Seahorse keeps it in your notes and reads it. Locations and contacts work too.
- **Edit to correct.** Edit a message that you sent, and Seahorse corrects what it filed.
- **Answers from the web.** A question about the world gets an answer from the web, with its source.
- `/help`, a menu of commands, and `/plan` to plan this week again.

Better:
- Nothing that you say is lost. Every story, feeling and detail goes to a note, and the reply shows each place.
- Research arrives as text that you can read, with a button that opens the note in Obsidian.
- The bot answers at once, also while it works. A message sent during a run no longer waits for 15 minutes.
- The first questions wait for your answer, and a question that you ask meanwhile gets an answer.
- The morning summary tells you which tasks moved to another day, and why.
- Fewer messages: at most 5 a day that you did not ask for, no reminder right after the morning summary, and no more day-before reminders when you always ignore them.
- The week image is made for the phone and uses your language.
- The sync between the server and your phone never stops on a conflict.
- Install and setup: work on a Mac with no developer tools, on servers that ask for a new password or accept only a key, and when GitHub limits requests. An update checks that the bot started again, and goes back to the old version when it did not.

## 1.2.0

- The day check-in moved to the morning: from 45 minutes to 2 hours after the morning summary, Seahorse asks how yesterday was, by name ("How was your Saturday?"). The answer goes to the journal of yesterday. No other conversation comes within an hour of it.
- The rules of the Messenger in your vault say so too: the update changes them by itself.

## 1.1.2

- Fix: when Claude Code stopped on an error in the middle of a run, Seahorse took it as "nothing to do", and the capture waited with no word. Now it counts as a failure, and the bot tells you once.
- Captures that wait for more than 10 minutes get another run by themselves, every 15 minutes.
- Seahorse uses the native Claude Code of its own user. The setup installs it, and never uses an old global install from npm, which can break on an old Node.js.

## 1.1.1

- Update from Telegram: the notice of a new version has an "Update now" button. `/update` also works.
- Fix: an update from the bot installed the new version but never said so, because the restart stopped it. The update now runs as its own short systemd unit, and the bot tells you when it is done.

## 1.1.0

- The first conversation: right after the setup, the bot asks 6 short questions to get to know you, one at a time. Each answer goes to the right place, like any capture. Skip any question, or send `/intro` to answer them again.
- The setup tells you how to give your bot the Seahorse picture.

## 1.0.1

- `seahorse version` shows the version on this computer, on the server, and the newest release.
- The README starts with what Seahorse is for: a living map of your mind. It lists the commands.

## 1.0.0

The first public version.

- Capture by text or voice on Telegram, and by writing notes in Obsidian.
- The Integrator files each capture into Intention, Memory, Knowledge and Identity, and links it to what you already know.
- Tasks as notes, in a table, with a week of day cards. Unfinished tasks move to the next free day by themselves.
- A morning summary, and the week or today as an image: send `week` or `today`.
- The Companion starts conversations at random moments, and asks about your day every night.
- Deadline reminders, a Sunday planner, a weekly Observer of your patterns, and a night Reviewer.
- Claude (subscription or API key) or Codex (subscription or API key).
- English, Brazilian Portuguese and Spanish.
- One-command install on Windows, macOS and Linux. The setup runs on your computer and sets up your server through ssh:
  the login pages open in your browser, and the one-time codes are copied for you.
- Updates with `seahorse update` or `/update`.
