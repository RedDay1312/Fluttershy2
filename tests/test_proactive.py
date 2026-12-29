import unittest

from core.proactive import ProactiveEngine, TOPIC_STARTERS


class ProactiveEngineTests(unittest.TestCase):

    def test_only_group_peer_ids_are_group_chats(self):
        self.assertTrue(ProactiveEngine.is_group_peer(2_000_000_003))
        self.assertFalse(ProactiveEngine.is_group_peer(123456))
        self.assertFalse(ProactiveEngine.is_group_peer("not-an-id"))

    def test_idle_delay_must_pass_before_first_message(self):
        engine = ProactiveEngine(
            min_idle_minutes=1,
            max_idle_minutes=1,
            daily_limit=3,
        )
        peer = 2_000_000_003
        engine.register_activity(peer, now=1_800_000_000)

        self.assertFalse(engine.is_due(peer, now=1_800_000_059))
        self.assertTrue(engine.is_due(peer, now=1_800_000_060))

    def test_mood_modifier_changes_proactive_idle_threshold(self):
        engine = ProactiveEngine(1, 1, 3)
        peer = 2_000_000_012
        start = 1_800_000_000
        engine.register_activity(peer, now=start)
        engine._idle_seconds[str(peer)] = 100.0

        self.assertFalse(
            engine.is_due(peer, now=start + 80, initiative_modifier=0.65)
        )
        self.assertTrue(
            engine.is_due(peer, now=start + 80, initiative_modifier=1.35)
        )

    def test_new_user_message_restarts_idle_timer(self):
        engine = ProactiveEngine(1, 1, 3)
        peer = 2_000_000_004
        engine.register_activity(peer, now=1_800_000_000)
        engine.register_activity(peer, now=1_800_000_050)

        self.assertFalse(engine.is_due(peer, now=1_800_000_109))
        self.assertTrue(engine.is_due(peer, now=1_800_000_110))

    def test_private_messages_and_quiet_hours_never_trigger_proactive_chat(self):
        engine = ProactiveEngine(1, 1, 3)
        peer = 2_000_000_005
        engine.register_activity(peer, now=1_800_000_000)

        self.assertFalse(
            engine.is_due(peer, now=1_800_000_060, is_group=False)
        )
        self.assertFalse(
            engine.is_due(peer, now=1_800_000_060, quiet_hours=True)
        )
        self.assertFalse(engine.is_due(12345, now=1_800_000_060))

    def test_daily_limit_is_enforced(self):
        engine = ProactiveEngine(1, 1, 2)
        peer = 2_000_000_006
        start = 1_800_000_000
        engine.register_activity(peer, now=start)

        self.assertTrue(engine.is_due(peer, now=start + 60))
        engine.mark_sent(peer, now=start + 60)

        engine.register_activity(peer, now=start + 120)
        self.assertTrue(engine.is_due(peer, now=start + 180))
        engine.mark_sent(peer, now=start + 180)

        engine.register_activity(peer, now=start + 240)
        self.assertFalse(engine.is_due(peer, now=start + 300))
        self.assertEqual(engine.daily_count(peer, now=start + 300), 2)

    def test_does_not_send_another_proactive_message_until_a_person_replies(self):
        engine = ProactiveEngine(1, 1, 6)
        peer = 2_000_000_010
        start = 1_800_000_000
        engine.register_activity(peer, now=start)

        self.assertTrue(engine.is_due(peer, now=start + 60))
        engine.mark_sent(peer, now=start + 60)

        # Даже после новой паузы она ждёт ответ человека, а не пишет второй раз.
        self.assertFalse(engine.is_due(peer, now=start + 60 * 60))

        engine.register_activity(peer, now=start + 60 * 60)
        self.assertFalse(engine.is_due(peer, now=start + 60 * 60 + 59))
        self.assertTrue(engine.is_due(peer, now=start + 60 * 60 + 60))

    def test_contextual_prompt_uses_recent_topic(self):
        engine = ProactiveEngine()
        history = [
            {"name": "Аня", "text": "Вчера пересматривала аниме", "is_bot": False},
            {"name": "Флаттершай", "text": "Мне тоже нравятся хорошие истории.", "is_bot": True},
        ]

        message = engine.build_message(2_000_000_007, history)
        self.assertIn(message.removeprefix(next(
            opener for opener in (
                "Кстати, пока здесь немного тихо, хочу спросить:",
                "О, у меня появилась одна мысль:",
                "Можно я задам вам небольшой вопрос?",
                "Мне стало любопытно, как вы думаете:",
                "Давайте немного сменим тему. Вот что мне интересно:",
                "Я тут кое-что придумала:",
                "Хи-хи... А можно необычный вопрос?",
                "Пока все отдыхают, спрошу кое-что:",
            ) if message.startswith(opener)
        )).strip(), TOPIC_STARTERS["anime"])

    def test_recent_prompts_are_not_repeated_immediately(self):
        engine = ProactiveEngine()
        peer = 2_000_000_008
        first = engine.build_message(peer)
        second = engine.build_message(peer)
        self.assertNotEqual(first, second)

    def test_equestria_context_uses_dedicated_proactive_questions(self):
        engine = ProactiveEngine()
        history = [
            {"name": "Аня", "text": "Я хочу однажды побывать в Кантерлоте.", "is_bot": False},
        ]
        message = engine.build_message(2_000_000_011, history)
        self.assertIn(message.removeprefix(next(
            opener for opener in (
                "Кстати, пока здесь немного тихо, хочу спросить:",
                "О, у меня появилась одна мысль:",
                "Можно я задам вам небольшой вопрос?",
                "Мне стало любопытно, как вы думаете:",
                "Давайте немного сменим тему. Вот что мне интересно:",
                "Я тут кое-что придумала:",
                "Хи-хи... А можно необычный вопрос?",
                "Пока все отдыхают, спрошу кое-что:",
            ) if message.startswith(opener)
        )).strip(), TOPIC_STARTERS["equestria"])

    def test_unusual_proactive_categories_are_available(self):
        for category in (
            "equestria", "mysteries", "absurd", "strange_science",
            "paranormal", "deep_ocean", "what_if",
        ):
            self.assertIn(category, TOPIC_STARTERS)
            self.assertGreaterEqual(len(TOPIC_STARTERS[category]), 4)

    def test_activity_tracking_starts_only_after_a_chat_message(self):
        engine = ProactiveEngine()
        self.assertEqual(engine.tracked_peers(), [])
        engine.register_activity(2_000_000_009, now=1_800_000_000)
        self.assertEqual(engine.tracked_peers(), ["2000000009"])


if __name__ == "__main__":
    unittest.main()
