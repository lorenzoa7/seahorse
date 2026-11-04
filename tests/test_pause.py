from test_seahorse import Base, write  # sets up the throwaway vault
# Tests of the pause: when Seahorse asks, what stops while it is paused, and the commands and buttons. They never
# call an AI or Telegram.
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from test_messenger import Fakes, plain_task
from test_telegram import FakeMessage, FakeQuery, Patch, TelegramBase, context, update

from seahorse import bot, config, i18n, messenger, pause, telegram_api

TZ = config.TIMEZONE
NOW = datetime(2026, 10, 5, 10, 0, tzinfo=TZ)


def state() -> dict:
    return json.loads(pause.STATE.read_text(encoding="utf-8"))


class TestWhenToAsk(Base):
    def setUp(self):
        super().setUp()
        pause._written = None

    def test_the_first_check_only_starts_the_count(self):
        self.assertFalse(pause.offer_due(NOW))  # nobody gets the question on the day of the update
        self.assertFalse(pause.offer_due(NOW + timedelta(days=6, hours=23)))
        self.assertTrue(pause.offer_due(NOW + timedelta(days=7)))

    def test_once_in_a_silence(self):
        pause.seen(NOW)
        later, sent = NOW + timedelta(days=8), []
        with Patch(telegram_api, send=lambda text, buttons=None, chat_id=None: sent.append((text, buttons)) or 9):
            self.assertTrue(pause.offer_due(later) and pause.offer(later))
        self.assertEqual(sent, [(i18n.t("pause.offer"), [("⏸️ Pause", "pau|pause"), ("Continue", "pau|go")])])
        self.assertFalse(pause.offer_due(later + timedelta(days=3)))  # asked already in this silence
        pause.seen(later + timedelta(days=4))  # the user came back
        self.assertFalse(pause.offer_due(later + timedelta(days=10)))
        self.assertTrue(pause.offer_due(later + timedelta(days=11)))  # a new week of silence

    def test_continue_keeps_it_quiet_for_30_days(self):
        pause.keep_going(NOW)
        self.assertFalse(pause.offer_due(NOW + timedelta(days=29)))
        self.assertTrue(pause.offer_due(NOW + timedelta(days=30)))

    def test_the_last_message_is_written_at_most_every_ten_minutes(self):
        pause.seen(NOW)
        pause.seen(NOW + timedelta(minutes=5))
        self.assertEqual(state()["seen"], NOW.isoformat())
        pause.seen(NOW + timedelta(minutes=11))
        self.assertEqual(state()["seen"], (NOW + timedelta(minutes=11)).isoformat())

    def test_pause_and_resume(self):
        self.assertTrue(pause.set_paused(True, NOW))
        self.assertFalse(pause.set_paused(True, NOW))  # it was paused already
        self.assertTrue(pause.paused())
        self.assertFalse(pause.offer_due(NOW + timedelta(days=10)))  # paused: no question
        self.assertTrue(pause.set_paused(False, NOW))
        self.assertFalse(pause.paused())


class TestPausedMessenger(Fakes):
    def setUp(self):
        super().setUp()
        pause._written = None

    def test_after_a_week_of_silence_it_asks(self):
        pause.seen(self.moment - timedelta(days=8))
        self.assertEqual(messenger.run(), "the question whether to pause")
        self.assertEqual(self.sent[-1]["text"], i18n.t("pause.offer"))
        buttons = [b["callback_data"] for row in self.sent[-1]["reply_markup"]["inline_keyboard"] for b in row]
        self.assertEqual(buttons, ["pau|pause", "pau|go"])

    def test_never_in_the_quiet_hours(self):
        pause.seen(self.moment - timedelta(days=8))
        self.moment = self.moment.replace(hour=3)
        self.assertEqual(messenger.run(), "silence")
        self.assertEqual(self.sent, [])

    def test_while_paused_only_a_delivery_goes_out(self):
        plain_task("Pay the bill", self.today + timedelta(days=1))
        pause.set_paused(True, self.moment)
        self.assertEqual(messenger.run(), "silence")
        self.assertEqual((self.sent, self.calls), ([], []))
        write(config.VAULT / "3. 📚 Knowledge" / "Salaries.md", "---\ntype: knowledge\n---\nThree salary ranges.\n")
        write(config.QUEUE, "---\ntype: log\n---\n- [ ] 2026-10-05 10:00 · delivery · high · Found three ranges. · [[Salaries]]\n")
        self.assertEqual(messenger.run(), "delivery about [[Salaries]]")  # the user asked for it
        pause.set_paused(False, self.moment)
        self.assertEqual(messenger._remind(self.moment), "reminder about [[Pay the bill]]")


class TestPauseInTheChat(TelegramBase):
    def setUp(self):
        super().setUp()
        pause._written = None

    def offer(self) -> FakeMessage:
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("⏸️ Pause", callback_data="pau|pause"),
                                        InlineKeyboardButton("Continue", callback_data="pau|go")]])
        return FakeMessage(90, i18n.t("pause.offer"), reply_markup=markup, from_user=SimpleNamespace(is_bot=True))

    async def test_the_commands(self):
        msg = FakeMessage(text="/pause")
        await bot.on_pause(update(msg), context())
        await bot.on_pause(update(msg), context())
        self.assertEqual(msg.texts(), [i18n.t("pause.paused"), i18n.t("pause.already")])
        self.assertTrue(pause.paused())
        msg = FakeMessage(text="/resume")
        await bot.on_resume(update(msg), context())
        await bot.on_resume(update(msg), context())
        self.assertEqual(msg.texts(), [i18n.t("pause.resumed"), i18n.t("pause.not_paused")])
        self.assertFalse(pause.paused())
        self.assertIn("pause", bot.COMMANDS)
        self.assertIn("/pause", i18n.t("chat.help"))

    async def test_the_scheduled_runs_stop_while_paused(self):
        runs = []
        pause.set_paused(True, NOW)
        for name in ("morning", "reviewer", "weekly", "retro", "update check", "notes", "messenger"):
            await bot._job(name, lambda name=name: runs.append(name))(context())
        self.assertEqual(runs, ["notes", "messenger"])  # the Messenger still sends what the user asked for

    async def test_pause_from_the_question(self):
        msg = self.offer()
        query = FakeQuery("pau|pause", msg)
        await bot.on_pause_button(SimpleNamespace(callback_query=query), context())
        self.assertTrue(pause.paused())
        self.assertEqual(query.edits[0][0], f"{i18n.t('pause.offer')}\n\n→ ⏸️ Pause")
        self.assertEqual(msg.texts(), [i18n.t("pause.paused")])
        await bot.on_pause_button(SimpleNamespace(callback_query=FakeQuery("pau|pause", msg)), context())
        self.assertEqual(msg.texts(), [i18n.t("pause.paused")])  # a double tap does it once

    async def test_continue_from_the_question(self):
        msg = self.offer()
        await bot.on_pause_button(SimpleNamespace(callback_query=FakeQuery("pau|go", msg)), context())
        self.assertFalse(pause.paused())
        self.assertEqual(msg.texts(), [])
        self.assertFalse(pause.offer_due(datetime.now(TZ) + timedelta(days=20)))

    async def test_every_update_of_the_user_counts(self):
        await bot.on_activity(update(FakeMessage(text="hi")), context())
        self.assertIn("seen", state())
        pause.STATE.unlink()
        pause._written = None
        await bot.on_activity(SimpleNamespace(effective_user=SimpleNamespace(id=config.USER_ID + 1)), context())
        self.assertFalse(pause.STATE.exists())


if __name__ == "__main__":
    import unittest
    unittest.main()
