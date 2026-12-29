import unittest
from unittest.mock import patch

from core.dialogue import generate_response
from core.actions import ActionEngine, handle_action_command
from core.learning import learn_from_message
from core.personality import personality_engine
from core.reactions import reaction_engine
from core.voice import VoiceEngine
from core.mlp_conversations import MLPConversationEngine
from core.signature_lines import SignatureLineEngine
from core.episode_quotes import EpisodeQuoteEngine, EPISODE_QUOTES


class BrainTests(unittest.TestCase):

    def test_direct_greeting_is_recognized(self):
        decision = reaction_engine.evaluate(
            "Привет, Флаттершай!",
            user_id="1",
            peer_id="1",
            is_direct_message=True,
        )

        self.assertTrue(decision.should_reply)
        self.assertEqual(decision.intent, "greeting")

        reply = generate_response(
            "Привет, Флаттершай!",
            "1",
            "Аня",
            peer_id="1",
        )

        self.assertTrue(reply.strip())

    def test_sadness_does_not_crash_personality(self):
        personality_engine.update_from_interaction(
            "9",
            "мне грустно",
            "sadness",
            "negative",
        )

        reply = generate_response(
            "мне очень грустно",
            "9",
            "друг",
            peer_id="9",
        )

        self.assertTrue(reply.strip())

    def test_name_is_learned_and_recalled(self):
        facts = learn_from_message("42", "меня зовут Маша")

        self.assertTrue(any(fact["category"] == "name" for fact in facts))

        reply = generate_response(
            "как меня зовут?",
            "42",
            "друг",
            peer_id="42",
        )

        self.assertIn("Маша", reply)

    def test_animal_intent_is_not_unknown(self):
        decision = reaction_engine.evaluate(
            "люблю котиков",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertEqual(decision.intent, "animal")

    def test_how_are_you_is_mood_not_a_bare_question(self):
        decision = reaction_engine.evaluate(
            "Как дела?",
            user_id="1",
            peer_id="1",
            is_direct_message=True,
        )

        self.assertEqual(decision.intent, "mood")

    def test_group_message_can_stay_quiet(self):
        decision = reaction_engine.evaluate(
            "сегодня просто сижу",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertIn(decision.intent, ("unknown", "positive_statement", "negative_statement"))
        self.assertIsInstance(decision.should_reply, bool)
        decision = reaction_engine.evaluate(
            "сегодня просто сижу",
            user_id="3",
            peer_id="2000000001",
            is_direct_message=False,
        )

        self.assertIn(decision.intent, ("unknown", "positive_statement", "negative_statement"))
        self.assertIsInstance(decision.should_reply, bool)



    def test_voice_engine_changes_repeated_replies(self):
        voice = VoiceEngine()
        with patch("core.voice.random.random", return_value=1.0):
            first = voice.enhance(
                response="Хм, я тебя слушаю.",
                text="Расскажу тебе одну историю.",
                intent="unknown",
                user_id="voice-test",
            )
            second = voice.enhance(
                response="Хм, я тебя слушаю.",
                text="Расскажу тебе одну историю.",
                intent="unknown",
                user_id="voice-test",
            )
        self.assertNotEqual(first, second)

    def test_voice_engine_has_topic_specific_followups(self):
        voice = VoiceEngine()
        voice._topic_question = lambda _text: ("Как его зовут?",)
        with patch("core.voice.random.random", return_value=0.0):
            reply = voice.enhance(
                response="Они такие замечательные.",
                text="У меня дома живёт кот.",
                intent="animal",
                user_id="topic-test",
            )
        self.assertIn("Как его зовут?", reply)

    def test_action_commands_return_fluttershy_replies(self):
        action_engine = ActionEngine()
        hug = handle_action_command("!обнять Флаттершай", user_id="action-test")
        kiss = handle_action_command("!поцеловать флаттершай", user_id="action-test")

        self.assertIsNotNone(hug)
        self.assertIsNotNone(kiss)
        self.assertTrue(hug.strip())
        self.assertTrue(kiss.strip())

    def test_action_engine_avoids_recent_repeats(self):
        action_engine = ActionEngine()
        replies = [action_engine.respond("hug", "repeat-test") for _ in range(5)]

        self.assertEqual(len(set(replies)), 5)


    def test_action_commands_require_fluttershy_name(self):
        missing_name = handle_action_command("!чай", user_id="name-required")
        self.assertIsNotNone(missing_name)
        self.assertIn("Флаттершай", missing_name)

        help_without_name = handle_action_command("!команды", user_id="name-required")
        self.assertIsNotNone(help_without_name)
        self.assertIn("Флаттершай", help_without_name)

        self.assertTrue(handle_action_command("!чай Флаттершай", user_id="name-required"))
        self.assertIn(
            "Флаттершай",
            handle_action_command("!команды Флаттершай", user_id="name-required"),
        )

    def test_action_commands_reject_another_character_name(self):
        reply = handle_action_command("!обнять Пинки Пай", user_id="wrong-target")
        self.assertIsNotNone(reply)
        self.assertIn("Флаттершай", reply)


    def test_explicit_mlp_character_mention_gets_a_character_reply(self):
        engine = MLPConversationEngine()
        reply = engine.respond("Мне нравится Твайлайт, она такая умная.", user_id="mlp-explicit")

        self.assertIsNotNone(reply)
        self.assertIn("Твайлайт", reply)

    def test_mlp_followup_uses_the_previous_pony_context(self):
        engine = MLPConversationEngine()
        history = [
            {"role": "user", "text": "Я недавно пересматривал серию про Рэйнбоу Дэш."}
        ]
        reply = engine.respond(
            "А почему она так любит соревнования?",
            history=history,
            user_id="mlp-followup",
        )

        self.assertIsNotNone(reply)
        self.assertIn("Рэйнбоу", reply)

    def test_mlp_theme_can_trigger_an_occasional_story(self):
        engine = MLPConversationEngine()
        with patch("core.mlp_conversations.random.random", return_value=0.0):
            reply = engine.respond("Сегодня пересматривал MLP и вспомнил Эквестрию.", user_id="mlp-theme")

        self.assertIsNotNone(reply)
        self.assertTrue(reply.strip())

    def test_mlp_context_does_not_match_the_word_ponimayu(self):
        engine = MLPConversationEngine()
        reply = engine.respond("Я понимаю, что ты имеешь в виду.", user_id="mlp-false-positive")

        self.assertIsNone(reply)

    def test_ordinary_theme_only_mentions_mlp_rarely(self):
        engine = MLPConversationEngine()
        with patch("core.mlp_conversations.random.random", return_value=0.0):
            reply = engine.respond("Сегодня кормила соседских котят.", user_id="mlp-animal-theme")

        self.assertIsNotNone(reply)
        self.assertTrue(reply.strip())

    def test_mlp_story_cooldown_prevents_constant_insertions(self):
        engine = MLPConversationEngine()
        explicit = engine.respond("Расскажи о Твайлайт.", user_id="mlp-cooldown")
        self.assertIsNotNone(explicit)

        with patch("core.mlp_conversations.random.random", return_value=0.0):
            reply = engine.respond("Я люблю спорт и соревнования.", user_id="mlp-cooldown")

        self.assertIsNone(reply)

    def test_unknown_action_is_not_consumed(self):
        self.assertIsNone(handle_action_command("!несуществующаякоманда", user_id="x"))

    def test_signature_protects_animals_from_cruelty(self):
        engine = SignatureLineEngine()
        reply = engine.apply(
            response="Я тебя слушаю.",
            text="Кто-то издевается над котёнком.",
            intent="negative_statement",
            user_id="signature-protection",
            emotion="negative",
        )

        self.assertIn("живот", reply.lower())
        self.assertNotEqual(reply, "Я тебя слушаю.")

    def test_signature_line_can_trigger_on_compliment(self):
        engine = SignatureLineEngine()
        with patch("core.signature_lines.random.random", return_value=0.0):
            reply = engine.apply(
                response="Спасибо тебе.",
                text="Ты очень милая, Флаттершай.",
                intent="compliment",
                user_id="signature-shy",
            )

        self.assertNotEqual(reply, "Спасибо тебе.")

    def test_signature_line_cooldown_prevents_spam(self):
        engine = SignatureLineEngine()
        with patch("core.signature_lines.random.random", return_value=0.0):
            first = engine.apply(
                response="Первый ответ.",
                text="Я люблю котиков.",
                intent="animal",
                user_id="signature-cooldown",
            )
            second = engine.apply(
                response="Второй ответ.",
                text="Я люблю собак.",
                intent="animal",
                user_id="signature-cooldown",
            )

        self.assertNotEqual(first, "Первый ответ.")
        self.assertEqual(second, "Второй ответ.")


    def test_signature_does_not_mistake_general_animal_kindness_for_cruelty(self):
        engine = SignatureLineEngine()
        with patch("core.signature_lines.random.random", return_value=1.0):
            reply = engine.apply(
                response="Согласна, животных нужно беречь.",
                text="Животных нельзя обижать.",
                intent="agreement",
                user_id="signature-general-kindness",
            )

        self.assertEqual(reply, "Согласна, животных нужно беречь.")

    def test_signature_does_not_trigger_on_negated_abuse(self):
        engine = SignatureLineEngine()
        with patch("core.signature_lines.random.random", return_value=1.0):
            reply = engine.apply(
                response="Хорошо, я тебя поняла.",
                text="Никто не обижает котёнка.",
                intent="unknown",
                user_id="signature-negated-abuse",
            )

        self.assertEqual(reply, "Хорошо, я тебя поняла.")

    def test_signature_line_ignores_unrelated_messages(self):
        engine = SignatureLineEngine()
        reply = engine.apply(
            response="Хорошо, я тебя слушаю.",
            text="Какой сегодня день?",
            intent="question",
            user_id="signature-neutral",
        )

        self.assertEqual(reply, "Хорошо, я тебя слушаю.")

    def test_episode_quote_matches_context_without_episode_label(self):
        engine = EpisodeQuoteEngine()
        with patch("core.episode_quotes.random.random", return_value=0.0):
            reply = engine.apply(
                response="Я тебя понимаю.",
                text="Мне кажется, я бесполезен и ничего не могу изменить.",
                user_id="episode-hurricane",
            )

        self.assertIn("Порой мне кажется", reply)
        self.assertFalse(any(item["episode"] in reply for item in EPISODE_QUOTES))


    def test_episode_quote_matches_stare_master_childcare_context(self):
        engine = EpisodeQuoteEngine()
        with patch("core.episode_quotes.random.random", return_value=0.0):
            reply = engine.apply(
                response="Похоже, день был непростым.",
                text="Я согласился присматривать за детьми, но не справляюсь.",
                user_id="episode-stare-master",
            )

        self.assertIn("Я решила, что могу быть настолько же хорошей", reply)
        self.assertFalse(any(item["episode"] in reply for item in EPISODE_QUOTES))

    def test_episode_quote_uses_lesson_zero_for_dismissed_feelings(self):
        engine = EpisodeQuoteEngine()
        with patch("core.episode_quotes.random.random", return_value=0.0):
            reply = engine.apply(
                response="Это неприятно.",
                text="Другие не воспринимают мои переживания всерьёз.",
                user_id="episode-lesson-zero",
            )

        self.assertIn("переживаниям друга", reply)
        self.assertFalse(any(item["episode"] in reply for item in EPISODE_QUOTES))

    def test_episode_quote_can_be_requested_directly(self):
        engine = EpisodeQuoteEngine()
        reply = engine.apply(
            response="Конечно, вот одна из моих любимых фраз:",
            text="Флаттершай, скажи цитату из серии.",
            user_id="episode-quote-request",
        )

        self.assertIn("«", reply)
        self.assertIn("»", reply)
        self.assertFalse(any(item["episode"] in reply for item in EPISODE_QUOTES))

    def test_episode_quote_cooldown_prevents_repeated_quotes(self):
        engine = EpisodeQuoteEngine()
        with patch("core.episode_quotes.random.random", return_value=0.0):
            first = engine.apply(
                response="Первый ответ.",
                text="Я бесполезен и ничего не могу изменить.",
                user_id="episode-quote-cooldown",
            )
            second = engine.apply(
                response="Второй ответ.",
                text="Я ничего не значу.",
                user_id="episode-quote-cooldown",
            )

        self.assertNotEqual(first, "Первый ответ.")
        self.assertEqual(second, "Второй ответ.")


class SituationTests(unittest.TestCase):

    def setUp(self):
        import random
        random.seed(7)  # ответы выбираются случайно; фиксируем выбор для стабильности

    def test_echo_keeps_the_previous_topic(self):
        import random
        random.seed(7)  # ответ выбирается случайно; фиксируем, чтобы тест был стабилен
        user = "situation-echo"
        generate_response("Я обожаю енотов, они смешные.", user, "Аня", peer_id=user)
        reply = generate_response("а ты?", user, "Аня", peer_id=user).lower()
        self.assertTrue("енот" in reply or "живот" in reply)

    def test_why_refers_to_the_previous_line(self):
        user = "situation-why"
        generate_response("Мне нравится чай с мятой.", user, "Аня", peer_id=user)
        reply = generate_response("почему?", user, "Аня", peer_id=user)
        self.assertTrue(reply.strip())
        self.assertNotIn("потерял мысль", reply.lower())
        self.assertTrue("«" in reply or "раньше" in reply.lower() or "реплик" in reply.lower())

    def test_opinion_names_the_subject(self):
        reply = generate_response(
            "что думаешь о енотах?",
            "situation-opinion",
            "Аня",
            peer_id="situation-opinion",
        ).lower()
        self.assertIn("енот", reply)
        self.assertNotIn("дай мне немного подумать", reply)
        self.assertNotIn("потерял мысль", reply)

    def test_choice_mentions_both_options(self):
        reply = generate_response(
            "чай или кофе?",
            "situation-choice",
            "Аня",
            peer_id="situation-choice",
        ).lower()
        self.assertIn("чай", reply)
        self.assertIn("кофе", reply)

    def test_correction_drops_the_wrong_thread(self):
        user = "situation-correction"
        generate_response("Расскажи про котиков", user, "Аня", peer_id=user)
        reply = generate_response("не, я не про это", user, "Аня", peer_id=user).lower()
        self.assertTrue(
            "не туда" in reply or "не та нитка" in reply or "додумала" in reply
        )

    def test_boredom_illness_and_question_do_not_stall(self):
        banned = ("потерял мысль", "дай мне немного подумать", "задумался")
        samples = [
            ("мне скучно", "situation-bored"),
            ("я простыл и температура", "situation-ill"),
            ("какой сегодня день недели?", "situation-day"),
        ]
        generate_response(
            "Вчера гулял в парке и видел белку.",
            "situation-next",
            "Аня",
            peer_id="situation-next",
        )
        for text, user in samples:
            reply = generate_response(text, user, "Аня", peer_id=user).lower()
            self.assertTrue(reply.strip())
            for phrase in banned:
                self.assertNotIn(phrase, reply)
        continued = generate_response(
            "и что дальше",
            "situation-next",
            "Аня",
            peer_id="situation-next",
        ).lower()
        self.assertTrue("парк" in continued or "белк" in continued or "дальше" in continued)


if __name__ == "__main__":
    unittest.main()
