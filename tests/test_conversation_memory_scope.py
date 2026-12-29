import tempfile
import unittest
from pathlib import Path

from core.conversation_memory import ConversationMemory
from core.memory import Memory


class ConversationMemoryScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = Memory(Path(self.temp_dir.name) / "memory.sqlite3")
        self.memories = ConversationMemory(self.store)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_pinned_group_memory_is_not_shown_in_private_summary(self):
        self.memories.remember(
            "user-1",
            "готовлюсь к турниру",
            peer_id="chat-1",
        )

        private_summary = self.memories.summary("user-1", peer_id="user-1")
        group_summary = self.memories.summary("user-1", peer_id="chat-1")

        self.assertNotIn("турниру", private_summary)
        self.assertIn("турниру", group_summary)

    def test_user_summary_can_limit_history_to_one_chat(self):
        self.store.save_message("user-1", "user", "из лички", peer_id="user-1")
        self.store.save_message("user-1", "user", "из группы", peer_id="chat-1")

        summary = self.store.get_user_summary("user-1", peer_id="chat-1")

        self.assertEqual(
            [message["content"] for message in summary["recent_messages"]],
            ["из группы"],
        )


if __name__ == "__main__":
    unittest.main()
