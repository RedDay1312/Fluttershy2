import unittest
from unittest.mock import patch

from core.conversation_memory import ConversationMemory


class FakeMemoryStore:
    def __init__(self):
        self.events = {}
        self.facts = {}
        self.preferences = {}

    def add_event(self, user_id, description, importance=1, metadata=None):
        items = self.events.setdefault(str(user_id), [])
        items.insert(0, {
            "id": len(items) + 1,
            "user_id": str(user_id),
            "description": description,
            "importance": importance,
            "created_at": 1_800_000_000.0,
            "metadata": metadata or {},
        })

    def get_events(self, user_id, limit=30):
        return list(self.events.get(str(user_id), []))[:limit]

    def get_facts(self, user_id, limit=50):
        return list(self.facts.get(str(user_id), []))[:limit]

    def get_preference(self, user_id, key, default=None):
        return self.preferences.get((str(user_id), key), default)

    def set_preference(self, user_id, key, value):
        self.preferences[(str(user_id), key)] = value


class ConversationMemoryTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeMemoryStore()
        self.engine = ConversationMemory(self.store)

    def test_explicit_memory_request_is_persisted(self):
        reply = self.engine.handle_request(
            "Запомни: мой кота зовут Барсик.",
            "user-1",
            peer_id="user-1",
        )

        self.assertIn("Барсик", reply)
        self.assertEqual(len(self.store.events["user-1"]), 1)
        event = self.store.events["user-1"][0]
        self.assertEqual(event["metadata"]["kind"], "pinned_memory")
        self.assertEqual(event["importance"], 5)

    def test_duplicate_memory_is_not_saved_twice(self):
        self.engine.remember("user-2", "мне нравится тихая музыка")
        reply = self.engine.remember("user-2", "Мне нравится тихая музыка!")

        self.assertIn("уже записано", reply)
        self.assertEqual(len(self.store.events["user-2"]), 1)

    def test_memory_summary_uses_known_facts_and_pinned_memories(self):
        self.store.facts["user-3"] = [
            {"id": 1, "category": "interest", "fact": "создавать игры"},
            {"id": 2, "category": "pet", "fact": "мой кот: Барсик"},
        ]
        self.store.add_event(
            "user-3",
            "я готовлюсь к новому проекту",
            importance=5,
            metadata={"kind": "pinned_memory"},
        )

        reply = self.engine.summary("user-3")
        self.assertIn("создавать игры", reply)
        self.assertIn("Барсик", reply)
        self.assertIn("новому проекту", reply)

    def test_memory_query_does_not_capture_questions_about_other_subjects(self):
        self.assertFalse(ConversationMemory._is_memory_question("Ты помнишь эту сцену?"))
        self.assertFalse(ConversationMemory._is_memory_question("Что ты помнишь про Эквестрию?"))
        self.assertTrue(ConversationMemory._is_memory_question("Что ты помнишь?"))

    def test_memory_summary_does_not_expose_personal_details_in_group(self):
        reply = self.engine.handle_request(
            "Что ты помнишь обо мне?",
            "user-4",
            peer_id="2000000004",
        )

        self.assertIn("личные детали", reply)
        self.assertNotIn("Барсик", reply)

    def test_old_pinned_memory_is_recalled_once_in_private_greeting(self):
        import time
        from unittest.mock import patch

        user_id = "user-5"
        peer_id = user_id
        self.store.add_event(
            user_id,
            "я начал делать собственную игру",
            importance=5,
            metadata={"kind": "pinned_memory"},
        )
        self.store.events[user_id][0]["created_at"] = 1_800_000_000.0 + 8 * 3600

        with patch("core.conversation_memory.time.time", return_value=1_800_000_000.0 + 30 * 3600):
            first = self.engine.maybe_callback(user_id, peer_id, intent="greeting")
            second = self.engine.maybe_callback(user_id, peer_id, intent="greeting")

        self.assertIsNotNone(first)
        self.assertIn("собственную игру", first)
        self.assertIsNone(second)

    def test_callback_never_reveals_memory_in_group(self):
        from unittest.mock import patch

        self.store.add_event(
            "user-6",
            "личный факт",
            importance=5,
            metadata={"kind": "pinned_memory"},
        )
        with patch("core.conversation_memory.time.time", return_value=1_800_000_000.0 + 30 * 3600):
            reply = self.engine.maybe_callback("user-6", "2000000006", intent="greeting")

        self.assertIsNone(reply)

    def test_plan_is_revisited_after_enough_time(self):
        from unittest.mock import patch

        now = 1_800_000_000.0
        self.store.facts["user-7"] = [{
            "id": 9,
            "category": "plan",
            "fact": "собирался закончить проект",
            "created_at": now - 12 * 3600,
        }]

        with patch("core.conversation_memory.time.time", return_value=now):
            reply = self.engine.maybe_callback("user-7", "user-7", intent="greeting")

        self.assertIn("Удалось уже продвинуться", reply)
        self.assertIn("закончить проект", reply)
        self.assertNotIn("собирался собирался", reply)

    def test_only_greetings_can_trigger_callbacks(self):
        with patch("core.conversation_memory.time.time", return_value=1_900_000_000.0):
            reply = self.engine.maybe_callback("user-8", "user-8", intent="question")
        self.assertIsNone(reply)

    def test_dialogue_engine_handles_save_and_recall_requests(self):
        from core.dialogue import DialogueEngine

        service = ConversationMemory(self.store)
        dialogue = DialogueEngine(conversation_memory=service)

        saved = dialogue.respond(
            "Запомни: я работаю над игрой про пони.",
            user_id="user-9",
            peer_id="user-9",
        )
        recalled = dialogue.respond(
            "Что ты помнишь обо мне?",
            user_id="user-9",
            peer_id="user-9",
        )

        self.assertIn("не забыть", saved)
        self.assertIn("игрой про пони", recalled)


if __name__ == "__main__":
    unittest.main()
