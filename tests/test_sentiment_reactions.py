import unittest
from unittest.mock import patch

from core.nlp import analyze_sentiment
from core.reactions import ReactionEngine


class SentimentTests(unittest.TestCase):
    def test_positive_colloquial_phrases_are_detected(self):
        for text in (
            "Мне очень нравится эта идея!",
            "Я в восторге",
            "Сегодня реально круто",
            "Я так рад",
        ):
            with self.subTest(text=text):
                self.assertEqual(analyze_sentiment(text)["emotion"], "positive")

    def test_negative_colloquial_phrases_are_detected(self):
        for text in (
            "Меня это бесит",
            "Мне очень грустно",
            "Я устал",
            "Ничего не получается",
            "Мне тревожно",
        ):
            with self.subTest(text=text):
                self.assertEqual(analyze_sentiment(text)["emotion"], "negative")

    def test_negation_flips_simple_sentiment(self):
        self.assertEqual(analyze_sentiment("Это не хорошо")["emotion"], "negative")
        self.assertEqual(analyze_sentiment("Я не грущу")["emotion"], "positive")

    def test_plain_neutral_statement_stays_neutral(self):
        self.assertEqual(analyze_sentiment("Надо новых строить")["emotion"], "neutral")


class ReactionCooldownTests(unittest.TestCase):
    def test_user_is_not_silenced_by_a_90_second_cooldown(self):
        engine = ReactionEngine()
        with patch("core.reactions.time.time", side_effect=[1000.0, 1030.0]):
            first = engine.evaluate(
                "Флаттершай, привет!",
                user_id="same-user",
                peer_id="same-chat",
            )
            second = engine.evaluate(
                "Сегодня построил новый дом",
                user_id="same-user",
                peer_id="same-chat",
            )

        self.assertTrue(first.should_reply)
        self.assertNotEqual(second.reason, "user_cooldown")
        self.assertNotEqual(second.reason, "peer_just_spoke")


if __name__ == "__main__":
    unittest.main()
