import unittest
from unittest.mock import patch

from core.reactions import ReactionEngine


class CrowdTests(unittest.TestCase):

    def engine(self):
        return ReactionEngine()

    def flood(self, engine, peer="2000000009", count=12):
        import time
        now = time.time()
        for index in range(count):
            engine.peer_traffic[peer].append(now - index)

    def test_private_and_mention_still_answer_in_a_crowd(self):
        engine = self.engine()
        self.flood(engine)
        private = engine.evaluate("просто сижу", user_id=1, peer_id=1, is_direct_message=True)
        mentioned = engine.evaluate(
            "Флаттершай, ты тут?",
            user_id=2,
            peer_id="2000000009",
            is_direct_message=False,
        )
        self.assertTrue(private.should_reply)
        self.assertTrue(mentioned.should_reply)
        self.assertEqual(mentioned.reason, "direct_address")

    def test_crowd_small_talk_stays_quiet_even_when_dice_is_low(self):
        engine = self.engine()
        peer = "2000000009"
        self.flood(engine, peer)
        with patch("core.reactions.random.random", return_value=0.12):
            decision = engine.evaluate(
                "люблю котиков",
                user_id=3,
                peer_id=peer,
            )
        self.assertFalse(decision.should_reply)
        self.assertEqual(decision.intent, "animal")

    def test_after_speaking_she_waits_before_joining_again(self):
        engine = self.engine()
        peer = "2000000008"
        engine.peer_last_reply[peer] = engine_now = __import__("time").time()
        decision = engine.evaluate(
            "мне очень грустно и одиноко",
            user_id=4,
            peer_id=peer,
        )
        self.assertFalse(decision.should_reply)
        self.assertEqual(decision.reason, "peer_just_spoke")
        self.assertTrue(engine_now)

    def test_she_can_interject_with_a_correction_in_an_active_group_chat(self):
        import time

        engine = self.engine()
        peer = "active-interjection-room"
        now = time.time()
        current = "Пауки — это насекомые."
        history = [
            {"name": "Алексей", "text": "Я вчера смотрел передачу о животных.", "is_bot": False, "timestamp": now - 6},
            {"name": "Евгений", "text": "А я кое-что помню про пауков.", "is_bot": False, "timestamp": now - 3},
            {"name": "Алексей", "text": current, "is_bot": False, "timestamp": now},
        ]

        with patch("core.reactions.random.random", return_value=0.0):
            decision = engine.evaluate(
                current,
                user_id=71,
                peer_id=peer,
                chat_history=history,
            )

        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.reason, "group_interjection")

    def test_she_does_not_interject_when_only_one_person_is_talking(self):
        import time

        engine = self.engine()
        peer = "one-speaker-room"
        now = time.time()
        current = "Пауки — это насекомые."
        history = [
            {"name": "Алексей", "text": "Люблю животных.", "is_bot": False, "timestamp": now - 6},
            {"name": "Алексей", "text": "Читаю про пауков.", "is_bot": False, "timestamp": now - 3},
            {"name": "Алексей", "text": current, "is_bot": False, "timestamp": now},
        ]

        with patch("core.reactions.random.random", return_value=1.0):
            decision = engine.evaluate(
                current,
                user_id=72,
                peer_id=peer,
                chat_history=history,
            )

        self.assertFalse(decision.should_reply)
        self.assertNotEqual(decision.reason, "group_interjection")

    def test_group_interjection_has_a_peer_wide_cooldown(self):
        import time

        engine = self.engine()
        peer = "interjection-cooldown-room"
        now = time.time()
        current = "Пауки — это насекомые."
        history = [
            {"name": "Алексей", "text": "Животные интересны.", "is_bot": False, "timestamp": now - 6},
            {"name": "Евгений", "text": "Особенно пауки.", "is_bot": False, "timestamp": now - 3},
            {"name": "Алексей", "text": current, "is_bot": False, "timestamp": now},
        ]
        engine.peer_interjection_time[peer] = now - 30

        with patch("core.reactions.random.random", return_value=1.0):
            decision = engine.evaluate(
                current,
                user_id=73,
                peer_id=peer,
                chat_history=history,
            )

        self.assertFalse(decision.should_reply)
        self.assertNotEqual(decision.reason, "group_interjection")

    def test_sadness_can_still_draw_her_in_when_the_room_is_quiet(self):
        engine = self.engine()
        with patch("core.reactions.random.random", return_value=0.0):
            decision = engine.evaluate(
                "мне грустно и одиноко",
                user_id=5,
                peer_id="slow-room",
            )
        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.intent, "sadness")

    def test_private_message_uses_private_message_reason(self):
        decision = self.engine().evaluate(
            "привет",
            user_id=101,
            peer_id=101,
            is_direct_message=True,
        )
        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.reason, "private_message")


if __name__ == "__main__":
    unittest.main()



def test_passive_reply_chance_config_controls_base_probability(monkeypatch):
    from core import reactions
    from core.reactions import ReactionEngine

    monkeypatch.setattr(reactions, "PASSIVE_REPLY_CHANCE", 0.10)
    engine_a = ReactionEngine()
    monkeypatch.setattr(engine_a, "detect_intent", lambda _text: ("unknown", 1.0))
    monkeypatch.setattr(engine_a, "detect_emotion", lambda _text: "neutral")
    monkeypatch.setattr(engine_a, "is_quiet_hours", lambda: False)
    monkeypatch.setattr(reactions.random, "random", lambda: 1.0)
    first = engine_a.evaluate(
        "обычное сообщение для проверки вероятности",
        user_id="passive-a",
        peer_id="passive-peer-a",
        chat_history=[],
    ).priority

    monkeypatch.setattr(reactions, "PASSIVE_REPLY_CHANCE", 0.20)
    engine_b = ReactionEngine()
    monkeypatch.setattr(engine_b, "detect_intent", lambda _text: ("unknown", 1.0))
    monkeypatch.setattr(engine_b, "detect_emotion", lambda _text: "neutral")
    monkeypatch.setattr(engine_b, "is_quiet_hours", lambda: False)
    second = engine_b.evaluate(
        "обычное сообщение для проверки вероятности",
        user_id="passive-b",
        peer_id="passive-peer-b",
        chat_history=[],
    ).priority

    assert first > 0
    assert second == first * 2
