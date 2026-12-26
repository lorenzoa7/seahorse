from test_seahorse import Base, write  # sets up the throwaway vault
# Tests of the gift of January 1: when each step runs, what stays on the machine, and what happens when a step fails. They never
# call an AI or Telegram, and they never draw.
from datetime import date, datetime, timedelta
from unittest import mock

from seahorse import config, i18n, llm, telegram_api, vault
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
                                   (telegram_api, "send_video", mock.Mock(side_effect=lambda path: self.sent.append("film") or "film-id")),
                                   (script, "write", mock.Mock(return_value=SCRIPT)),
                                   (llm, "run", mock.Mock(return_value=llm.Answer("Hi. <answer>The letter.</answer>", None, False)))):
            patch = mock.patch.object(target, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def test_most_of_the_year_nothing_happens(self):
        for moment in (at(7, 1), at(12, 26), at(1, 8)):
            self.assertIsNone(gift.tick(moment))
        self.assertFalse(gift.STATE.exists())

    def test_it_is_a_surprise_and_arrives_once(self):
        gift.tick(at(12, 27))
        studio.prepare.assert_called_once()
        gift.tick(at(12, 31, 11))
        script.write.assert_not_called()
        gift.tick(at(12, 31, 12))
        self.assertEqual(len(self.films), 1)
        gift.tick(at(1, 1, 11))
        self.assertEqual(self.sent, [])  # not a word before the day
        gift.tick(at(1, 1, 12))
        gift.tick(at(1, 1, 13))
        self.assertEqual(self.sent, ["film", "The letter."])

    def test_the_film_and_the_studio_leave_the_machine_once_sent(self):
        studio.PLACE.mkdir(parents=True)
        gift.tick(at(12, 31))
        self.assertTrue(gift.film_path(2026).exists())
        gift.tick(at(1, 1))
        self.assertFalse(gift.FILMS.exists() or studio.PLACE.exists())
        self.assertTrue(gift.again(2026))
        self.assertEqual(telegram_api.send_video.call_args.args, ("film-id",))  # from Telegram, not from the disk
        self.assertFalse(gift.again(2025))

    def test_a_gift_that_never_went_out_does_not_stay_on_the_disk(self):
        gift.tick(at(12, 31))
        gift.tick(at(1, 8))
        self.assertFalse(gift.FILMS.exists())

    def test_a_machine_that_cannot_draw_sends_the_letter_and_says_why(self):
        studio.prepare.side_effect = studio.Closed("no room")
        for hour in range(12, 18):
            gift.tick(at(12, 27, hour))
        self.assertEqual(self.sent, [i18n.t("year.trouble", detail="no room")])  # once
        gift.tick(at(12, 31))
        for hour in range(8, 16):
            gift.tick(at(1, 1, hour))
        self.assertEqual(self.sent[1:], ["The letter."])

    def test_a_bot_that_was_off_in_december_makes_it_in_january(self):
        gift.tick(at(1, 2))
        self.assertEqual(self.sent, ["film", "The letter."])

    def test_a_new_diary_gets_no_film(self):
        with mock.patch.object(gift, "LEAST_DAYS", 40):
            gift.tick(at(12, 31))
            gift.tick(at(1, 1))
        self.assertEqual(self.sent, [])

    def test_telegram_down_keeps_the_gift(self):
        gift.tick(at(12, 31))
        with mock.patch.object(telegram_api, "send_video", return_value=None):
            gift.tick(at(1, 1, 12))
        self.assertFalse(gift.known(2026).get("sent"))
        with mock.patch.object(telegram_api, "send", return_value=None):
            gift.tick(at(1, 1, 13))  # the film goes out, the letter does not
        self.assertFalse(gift.known(2026).get("sent"))
        gift.tick(at(1, 1, 14))
        self.assertTrue(gift.known(2026)["sent"])
        self.assertEqual(self.sent, ["film", "The letter."])


if __name__ == "__main__":
    import unittest
    unittest.main()
