import unittest
import io
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from core.console import run_console


class FakeMemory:
    def __init__(self):
        self.cleared = []
        self.history = []

    def get_history(self, user_id, limit=30, peer_id=None):
        return self.history[-limit:]

    def get_user_summary(self, user_id):
        return {"user": {"user_id": user_id}, "facts": []}

    def clear_history(self, user_id, peer_id=None):
        self.cleared.append((user_id, peer_id))


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.memory = FakeMemory()
        self.chat = []

        def consider(text, user_id, peer_id, username, private=False,
                     addressed_extra=False, reply_to=None):
            self.calls.append({
                "text": text,
                "user_id": user_id,
                "peer_id": peer_id,
                "username": username,
                "private": private,
                "addressed_extra": addressed_extra,
                "reply_to": reply_to,
            })
            self.chat.append({
                "name": username,
                "text": text,
                "is_bot": False,
            })
            decision = SimpleNamespace(
                should_reply=bool(private or addressed_extra),
                reason="private_message" if private else "direct_address" if addressed_extra else "no_reason_to_intervene",
                intent="question",
                emotion="neutral",
                priority=1.0 if private or addressed_extra else 0.1,
                delay=1.2,
            )
            return ("Тестовый ответ" if decision.should_reply else None), decision

        self.consider = consider

    def run_script(self, commands, diagnostics=None):
        def clear_chat(peer_id, user_id):
            self.chat.clear()
            self.memory.clear_history(user_id, peer_id=peer_id)

        with patch("builtins.input", side_effect=commands):
            run_console(
                consider_message=self.consider,
                get_bot_statistics=lambda: {"messages": 4},
                recent_chat=lambda peer_id, limit=20: self.chat[-limit:],
                clear_chat=clear_chat,
                memory=self.memory,
                bot_name="Флаттершай",
                max_message_length=3500,
                diagnostics=diagnostics,
            )

    def test_manual_message_is_sent_to_dialogue_engine(self):
        self.run_script(["Привет, Флаттершай!", "/quit"])
        self.assertEqual(self.calls[0]["text"], "Привет, Флаттершай!")
        self.assertTrue(self.calls[0]["private"])

    def test_group_mode_allows_testing_silence_decisions(self):
        self.run_script(["/mode group", "/address off", "Просто сообщение", "/quit"])
        self.assertFalse(self.calls[0]["private"])
        self.assertFalse(self.calls[0]["addressed_extra"])

    def test_reply_command_marks_next_message_as_reply_to_bot(self):
        self.run_script(["/mode group", "/reply Ты любишь животных?", "А каких?", "И ещё вопрос", "/quit"])
        self.assertTrue(self.calls[0]["addressed_extra"])
        self.assertEqual(self.calls[0]["reply_to"], {
            "text": "Ты любишь животных?",
            "from_bot": True,
        })
        self.assertFalse(self.calls[1]["addressed_extra"])
        self.assertIsNone(self.calls[1]["reply_to"])

    def test_user_peer_and_name_can_be_changed(self):
        self.run_script([
            "/user 123",
            "/peer 2000000003",
            "/name Александр",
            "Тест",
            "/quit",
        ])
        self.assertEqual(self.calls[0]["user_id"], "123")
        self.assertEqual(self.calls[0]["peer_id"], "2000000003")
        self.assertEqual(self.calls[0]["username"], "Александр")

    def test_clear_removes_chat_and_database_history(self):
        self.run_script(["/clear", "/quit"])
        self.assertEqual(self.memory.cleared, [("console", "console")])

    def test_lasttrace_prints_pipeline_events(self):
        class FakeDiagnostics:
            def latest(self, limit):
                return [{
                    "id": 7,
                    "started_at": 1700000000,
                    "duration_ms": 3.5,
                    "result": "response_ready",
                    "username": "Александр",
                    "user_id": "123",
                    "peer_id": "2000000003",
                    "input_length": 12,
                    "events": [{
                        "time": 1700000000,
                        "stage": "dialogue_router",
                        "status": "selected",
                        "details": {"route": "topic_reactions"},
                    }],
                }]

        output = io.StringIO()
        with redirect_stdout(output):
            self.run_script(["/lasttrace", "/quit"], diagnostics=FakeDiagnostics())
        self.assertIn("TRACE #7", output.getvalue())
        self.assertIn("dialogue_router", output.getvalue())
        self.assertIn("topic_reactions", output.getvalue())

    def test_debug_toggle_changes_environment(self):
        import os
        with patch.dict(os.environ, {}, clear=True):
            self.run_script(["/debug on", "/quit"])
            self.assertEqual(os.environ.get("FLUTTERSHY_DEBUG"), "1")


if __name__ == "__main__":
    unittest.main()
