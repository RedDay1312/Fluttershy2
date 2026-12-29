import unittest

from core.nlp import analyze_sentiment
from core.reactions import ReactionEngine, is_profanity_only


class ProfanityReactionTests(unittest.TestCase):
    def test_profanity_only_messages_do_not_trigger_group_replies(self):
        engine = ReactionEngine()
        for message in ("блять", "пиздец", "сука", "ну вот это блядь"):
            with self.subTest(message=message):
                decision = engine.evaluate(
                    text=message,
                    user_id="123",
                    peer_id="2000000003",
                )
                self.assertFalse(decision.should_reply)
                self.assertEqual(decision.reason, "profanity_only")

    def test_profanity_does_not_count_as_negative_emotion_by_itself(self):
        self.assertEqual(analyze_sentiment("пиздец")["emotion"], "neutral")

    def test_meaningful_message_with_profanity_is_not_suppressed(self):
        self.assertFalse(is_profanity_only("вот это пиздец, как красиво"))

    def test_direct_message_with_profanity_is_still_answered(self):
        engine = ReactionEngine()
        decision = engine.evaluate(
            text="блять",
            user_id="123",
            peer_id="123",
            is_direct_message=True,
        )
        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.reason, "private_message")


if __name__ == "__main__":
    unittest.main()
