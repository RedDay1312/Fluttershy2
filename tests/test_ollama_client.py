import unittest
from unittest.mock import Mock, patch

import httpx

from core import ollama_client


class OllamaClientTests(unittest.TestCase):
    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post")
    def test_sends_fluttershy_persona_and_returns_model_reply(self, post):
        response = Mock()
        response.json.return_value = {"message": {"content": "Ой, конечно! ♡"}}
        post.return_value = response

        result = ollama_client.generate_ollama_response(
            text="Как поживают твои зверята?",
            username="Алекс",
            chat_history=[
                {"name": "Алекс", "text": "Привет", "is_bot": False},
                {"name": "Флаттершай", "text": "Здравствуй!", "is_bot": True},
            ],
        )

        self.assertEqual(result, "Ой, конечно! ♡")
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["json"]["model"], ollama_client.OLLAMA_MODEL)
        self.assertFalse(kwargs["json"]["stream"])
        self.assertIn("Флаттершай", kwargs["json"]["messages"][0]["content"])
        self.assertIn("не отвечай встречным вопросом", kwargs["json"]["messages"][0]["content"].lower())

    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post")
    def test_includes_persisted_participant_facts_in_context(self, post):
        response = Mock()
        response.json.return_value = {"message": {"content": "Я помню, ты любишь кошек."}}
        post.return_value = response

        ollama_client.generate_ollama_response(
            text="Чем мы вчера занимались?",
            username="Алекс",
            new_facts=[{"category": "interest", "value": "кошек"}],
        )

        context = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("ПОДТВЕРЖДЁННЫЕ ВОСПОМИНАНИЯ", context)
        self.assertIn("кошек", context)

    def test_character_reference_uses_pony_context_and_followups(self):
        history = [
            {"name": "Алекс", "text": "Мне нравится Рэйнбоу Дэш", "is_bot": False},
            {"name": "Флаттершай", "text": "Она очень преданная подруга.", "is_bot": True},
        ]
        reference = ollama_client._character_reference(
            "Почему она так любит соревнования?", history
        )
        self.assertIn("Рэйнбоу", reference)
        self.assertIn("соревн", reference.lower())
        self.assertIn("фактические заметки", reference)

    def test_generic_tail_question_is_removed(self):
        self.assertEqual(
            ollama_client._remove_generic_tail_question(
                "Рэйнбоу много тренировалась ради своей мечты. А ты любишь соревнования?"
            ),
            "Рэйнбоу много тренировалась ради своей мечты.",
        )

    def test_non_generic_question_is_not_removed(self):
        answer = "Я не уверена, что правильно поняла. Ты имеешь в виду её поступок или слова?"
        self.assertEqual(ollama_client._remove_generic_tail_question(answer), answer)

    def test_long_model_reply_is_limited_at_sentence_boundary(self):
        source = "Первое предложение. " + ("Очень длинное продолжение " * 40)
        result = ollama_client._limit_answer(source, max_chars=100)
        self.assertLessEqual(len(result), 101)
        self.assertTrue(result.endswith(".") or result.endswith("…"))

    @patch.object(ollama_client, "OLLAMA_ENABLED", False)
    @patch.object(ollama_client.httpx, "post")
    def test_disabled_returns_none_without_http_request(self, post):
        self.assertIsNone(ollama_client.generate_ollama_response(text="Привет"))
        post.assert_not_called()

    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post", side_effect=httpx.ConnectError("offline"))
    def test_connection_error_returns_none_without_template_fallback(self, post):
        self.assertIsNone(ollama_client.generate_ollama_response(text="Привет"))
        post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
