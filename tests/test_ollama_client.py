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


    def test_corrupted_mixed_language_reply_is_rejected(self):
        self.assertTrue(ollama_client._is_corrupted_reply("О, это z supepo! В лесу всегда много нового."))
        self.assertTrue(ollama_client._is_corrupted_reply("КАК ТЫ РАЗГОВАРИВАЕШЬ: отвечай мягко"))
        self.assertFalse(ollama_client._is_corrupted_reply("О, Дискорд опять что-то задумал."))

    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post")
    def test_retries_corrupted_generation_with_clean_prompt(self, post):
        bad = Mock()
        bad.json.return_value = {"message": {"content": "О, это z supepo!"}}
        good = Mock()
        good.json.return_value = {"message": {"content": "В лесу сегодня было тихо, и зверята наконец выспались."}}
        post.side_effect = [bad, good]

        result = ollama_client.generate_ollama_response(text="Как дела в лесу?")

        self.assertEqual(result, "В лесу сегодня было тихо, и зверята наконец выспались.")
        self.assertEqual(post.call_count, 2)
        messages = post.call_args_list[0].kwargs["json"]["messages"]
        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertIn("<CURRENT_MESSAGE>", messages[-1]["content"])

    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post")
    def test_rejects_corrupted_reply_after_retry(self, post):
        bad1 = Mock()
        bad1.json.return_value = {"message": {"content": "О, это z supepo!"}}
        bad2 = Mock()
        bad2.json.return_value = {"message": {"content": "Ответ: x qwerty blah"}}
        post.side_effect = [bad1, bad2]

        self.assertIsNone(ollama_client.generate_ollama_response(text="Привет"))
        self.assertEqual(post.call_count, 2)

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
