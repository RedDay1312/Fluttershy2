import tempfile
import unittest
from pathlib import Path

from core.learning import LearningEngine
from core.memory import Memory


class ParticipantMemoryScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Memory(Path(self.temp_dir.name) / "memory.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_group_facts_are_isolated_by_peer(self):
        self.store.add_chat_fact("user-1", "chat-1", "interest", "кошки")
        self.store.add_chat_fact("user-1", "chat-2", "interest", "собаки")

        chat_one = self.store.get_chat_facts("user-1", "chat-1")
        chat_two = self.store.get_chat_facts("user-1", "chat-2")

        self.assertEqual([item["fact"] for item in chat_one], ["кошки"])
        self.assertEqual([item["fact"] for item in chat_two], ["собаки"])

    def test_group_facts_do_not_enter_global_profile(self):
        self.store.add_chat_fact("user-1", "chat-1", "interest", "кошки")

        self.assertEqual(self.store.get_facts("user-1"), [])
        self.assertEqual(len(self.store.get_chat_facts("user-1", "chat-1")), 1)

    def test_learning_saves_group_facts_to_chat_scope(self):
        learner = LearningEngine(self.store)
        learner.learn(
            user_id="user-1",
            username="Алекс",
            text="Я люблю кошек",
            peer_id="chat-1",
        )

        self.assertEqual(self.store.get_facts("user-1"), [])
        self.assertEqual(
            [item["fact"] for item in self.store.get_chat_facts("user-1", "chat-1")],
            ["кошек"],
        )

    def test_private_facts_remain_in_global_profile(self):
        learner = LearningEngine(self.store)
        learner.learn(
            user_id="user-1",
            username="Алекс",
            text="Я люблю кошек",
            peer_id="user-1",
        )

        self.assertEqual(
            [item["fact"] for item in self.store.get_facts("user-1")],
            ["кошек"],
        )


if __name__ == "__main__":
    unittest.main()
