import unittest
from unittest.mock import patch

from core.voice import SPECIAL_REPLIES, VoiceEngine


class FluttershyVoiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = VoiceEngine()

    def test_personal_question_gets_a_personal_fluttershy_reply(self):
        response = self.engine.enhance(
            response="Я слушаю.",
            text="А ты?",
            intent="question",
            user_id="test-user",
        )
        self.assertIn(response, SPECIAL_REPLIES["а ты"])

    def test_personal_intro_question_is_recognized(self):
        self.assertTrue(self.engine._is_personal_question("Расскажи о себе"))
        self.assertTrue(self.engine._is_personal_question("А ты как?"))

    def test_animal_cruelty_triggers_fluttershys_firm_side(self):
        note = self.engine._contextual_character_note(
            "Кто-то издевается над собакой",
            "Это звучит очень печально.",
        )
        self.assertIn("беззащитных животных", note)

    def test_character_note_is_not_added_to_unrelated_topics(self):
        note = self.engine._contextual_character_note(
            "Я сегодня обновлял проект на Python",
            "Здорово, что получилось!",
        )
        self.assertEqual(note, "")

    def test_mood_changes_the_opening_without_discarding_the_main_answer(self):
        from core.voice import MOOD_OPENERS

        with patch("core.voice.random.random", return_value=0.0):
            response = self.engine.enhance(
                response="Это действительно хорошая новость.",
                text="Я наконец закончил свой проект!",
                intent="positive_statement",
                user_id="bright-user",
                style={"mood_state": "bright"},
            )

        self.assertIn("Это действительно хорошая новость.", response)
        self.assertTrue(any(
            response.startswith(phrase)
            for phrase in MOOD_OPENERS["bright"]["positive_statement"]
        ))

    def test_repeated_reply_gets_a_different_lead_in_after_restart(self):
        from core.voice import REPEAT_OPENERS, VoiceEngine

        first = self.engine.enhance(
            response="Привет!",
            text="Привет",
            intent="greeting",
            user_id="repeat-user",
            peer_id="repeat-chat",
        )
        restarted_engine = VoiceEngine()
        second = restarted_engine.enhance(
            response="Привет!",
            text="Привет",
            intent="greeting",
            user_id="repeat-user",
            peer_id="repeat-chat",
            recent_responses=[first],
        )

        self.assertNotEqual(first, second)
        self.assertTrue(second.endswith("Привет!"))
        self.assertTrue(any(
            second.startswith(opener)
            for opener in REPEAT_OPENERS["greeting"]
        ))

    def test_existing_question_inside_response_does_not_get_a_second_question(self):
        with patch("core.voice.random.random", return_value=0.0):
            response = self.engine.enhance(
                response="Коты такие милые? Мне нравится наблюдать за ними.",
                text="У меня дома живёт кот.",
                intent="animal",
                user_id="one-question",
            )

        self.assertEqual(response.count("?"), 1)

    def test_short_answer_to_previous_question_is_not_followed_by_another_question(self):
        with patch("core.voice.random.random", return_value=0.0):
            response = self.engine.enhance(
                response="О, это хорошо.",
                text="Нормально, спасибо.",
                intent="positive_statement",
                user_id="one-question-short",
                recent_responses=["Как прошёл твой день?"],
            )

        self.assertNotIn("?", response)

    def test_existing_strong_animal_response_is_not_repeated(self):
        note = self.engine._contextual_character_note(
            "Кто-то издевается над собакой",
            "Это жестоко и неправильно.",
        )
        self.assertEqual(note, "")


if __name__ == "__main__":
    unittest.main()
