from test_seahorse import Base, write  # sets up the throwaway vault
# Tests of the gift of January 1: when each step runs, the approval, and what happens when a step fails. They never
# call an AI or Telegram, and they never draw.
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from test_telegram import FakeMessage, FakeQuery, TelegramBase, context, update

from seahorse import bot, config, i18n, llm, telegram_api, vault
from seahorse.year import gift, script, studio

SCRIPT = {"year": 2026, "scenes": [{"part": "year", "texts": ["You moved to *Porto.*"]}, {"part": "missed", "texts": ["You did not learn *to swim.*"]}],
          "next": [{"small": "In March,", "big": "the marathon."}], "source": "{}"}


def at(month: int, day: int, hour: int = 13) -> datetime:
    return datetime(2027 if month == 1 else 2026, month, day, hour, 5, tzinfo=config.TIMEZONE)


class TestGift(Base):
    def setUp(self):
        super().setUp()
        gift.STATE.unlink(missing_ok=True)
        for i in range(20):
            day = date(2026, 11, 1) + timedelta(days=i)
            write(config.VAULT / f"2. 📓 Memory/Journal/2026/{day}.md", "A day.")
        self.sent, self.films = [], []
        def film(made, out):
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"film")
            self.films.append(made)
        def send(text, buttons=None, chat_id=None):
            self.sent.append(text)
            return 100 + len(self.sent)
        for target, name, fake in ((studio, "prepare", mock.Mock()), (studio, "film", film), (telegram_api, "send", send), (vault, "pull", mock.Mock()), (vault, "publish", mock.Mock()),
                                   (telegram_api, "send_video", mock.Mock(side_effect=lambda path: self.sent.append("film") or 7)),
                                   (script, "write", mock.Mock(return_value=SCRIPT)),
                                   (llm, "run", mock.Mock(return_value=llm.Answer("Hi. <answer>The letter.</answer>", None, False)))):
            patch = mock.patch.object(target, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def test_most_of_the_year_nothing_happens(self):
        for moment in (at(7, 1), at(12, 26), at(1, 8)):
            self.assertIsNone(gift.tick(moment))
        self.assertFalse(gift.STATE.exists())

    def test_with_no_answer_the_gift_still_arrives_once(self):
        gift.tick(at(12, 27))
        gift.tick(at(12, 30, 11))
        script.write.assert_not_called()
        gift.tick(at(12, 30))
        self.assertIn("• You moved to Porto.", self.sent[0])
        self.assertIn("• In March, the marathon.", self.sent[0])
        gift.tick(at(12, 31, 12))
        self.assertEqual(self.films, [])
        gift.tick(at(12, 31, 18))
        self.assertEqual(len(self.films), 1)
        gift.tick(at(1, 1, 11))
        self.assertEqual(len(self.sent), 1)
        gift.tick(at(1, 1, 12))
        gift.tick(at(1, 1, 13))
        self.assertEqual(self.sent[1:], ["film", "The letter."])

    def test_a_change_writes_a_new_list_and_an_approval_makes_the_film(self):
        gift.tick(at(12, 30))
        self.assertEqual(gift.list_of(101), 2026)
        self.assertIsNone(gift.list_of(55))
        gift.ask(2026, "take out Porto")
        gift.tick(at(12, 30, 14))
        self.assertEqual(script.write.call_args.args, (2026, "take out Porto", SCRIPT))
        self.assertEqual((len(self.sent), self.films), (2, []))
        gift.approve(2026)
        gift.tick(at(12, 30, 15))
        self.assertEqual(len(self.films), 1)
        gift.tick(at(12, 30, 16))
        self.assertEqual(len(self.films), 1)

    def test_a_change_during_the_drawing_makes_the_film_again(self):
        gift.tick(at(12, 30))
        gift.approve(2026)
        def film(made, out):
            gift.ask(2026, "no")
        with mock.patch.object(studio, "film", film):
            gift.tick(at(12, 30, 14))
        self.assertNotIn("film", gift.known(2026))
        self.assertEqual(gift.known(2026)["asks"], ["no"])

    def test_a_machine_that_cannot_draw_sends_the_letter_and_says_why(self):
        studio.prepare.side_effect = studio.Closed("no room")
        for hour in range(12, 18):
            gift.tick(at(12, 30, hour))
        self.assertEqual(self.sent, [i18n.t("year.trouble", detail="no room")])  # once
        gift.tick(at(12, 31, 18))
        for hour in range(8, 16):
            gift.tick(at(1, 1, hour))
        self.assertEqual(self.sent[1:], ["The letter."])

    def test_a_bot_that_was_off_in_december_makes_it_in_january(self):
        gift.tick(at(1, 2))
        self.assertEqual(self.sent, ["film", "The letter."])

    def test_a_new_diary_gets_no_film(self):
        with mock.patch.object(gift, "LEAST_DAYS", 40):
            gift.tick(at(12, 30))
            gift.tick(at(1, 1))
        self.assertEqual(self.sent, [])

    def test_telegram_down_keeps_the_gift(self):
        gift.tick(at(12, 31, 18))
        with mock.patch.object(telegram_api, "send_video", return_value=None):
            gift.tick(at(1, 1, 12))
        self.assertFalse(gift.known(2026).get("sent"))
        gift.tick(at(1, 1, 13))
        self.assertTrue(gift.known(2026)["sent"])


class TestGiftOnTelegram(TelegramBase):
    def setUp(self):
        super().setUp()
        gift.STATE.unlink(missing_ok=True)
        gift._set(2026, script=SCRIPT, lists=[41, 42])

    async def test_a_reply_to_the_list_is_a_change_and_not_a_capture(self):
        message = FakeMessage(text="take out Porto", reply_to_message=FakeMessage(42))
        await bot.on_text(update(message), context())
        self.assertEqual(gift.known(2026)["asks"], ["take out Porto"])
        self.assertEqual(self.engrams(), [])

    async def test_the_button_counts_on_the_newest_list_only(self):
        for message_id, approved in ((41, None), (42, True)):
            query = FakeQuery("yr|2026|ok", FakeMessage(message_id))
            await bot.on_year_button(SimpleNamespace(callback_query=query), context())
            self.assertEqual(gift.known(2026).get("approved"), approved)


if __name__ == "__main__":
    import unittest
    unittest.main()
