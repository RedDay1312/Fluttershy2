import unittest

from core.people import find_people, find_speaker, people_engine
from core.dialogue import generate_response


class PeopleTests(unittest.TestCase):

    def test_kuvano_is_loved_by_name(self):
        reply = generate_response("кто такой Кувано?", "kuvano-isolated", "Аня", peer_id="kuvano-isolated")
        lowered = reply.lower()
        self.assertTrue("кувано" in lowered or "александр" in lowered)
        self.assertTrue("люб" in lowered or "лучш" in lowered or "дорог" in lowered)

    def test_two_alexeys_are_not_merged(self):
        self.assertEqual(find_people("алексей"), [])
        self.assertEqual(find_speaker("Алексей").get("id") if find_speaker("Алексей") else None, None)
        abiyukov = find_people("Алексей Абиюков опять пишет")
        clown = find_people("Алексей Чигарев упал с уницикла")
        self.assertEqual(abiyukov[0]["id"], "abiyukov")
        self.assertEqual(clown[0]["id"], "chigarev")

    def test_holyshev_money_and_harm_are_not_encouraged(self):
        money = people_engine.apply("Хольшев, скинь денег", username="Аня", user_id="m")
        harm = people_engine.apply("Хольшев опять про избиение", username="Аня", user_id="h")
        self.assertIn("не да", money["line"].lower())
        self.assertTrue("страш" in harm["line"].lower() or "не говори" in harm["line"].lower())

    def test_pronoun_keeps_last_person(self):
        history = [{"role": "user", "text": "Вчера видела Кувано"}]
        reply = people_engine.apply("а он?", username="Аня", user_id="p", history=history)
        self.assertEqual(reply["mode"], "replace")
        self.assertIn("Александр", reply["line"])

    def test_unknown_person_is_not_invented(self):
        reply = people_engine.apply("кто такой Вася Пупкин", username="Аня", user_id="u")
        self.assertIn("не знаю", reply["line"].lower())
        self.assertNotIn("клоун", reply["line"].lower())

    def test_speaker_aside_mentions_anime_for_turlybekov(self):
        reply = generate_response(
            "опять про аниме и ларп",
            "77",
            "Алдияр Турлыбеков",
            peer_id="77",
        )
        self.assertTrue(any(w in reply.lower() for w in ("аниме", "ларп", "турлыбеков", "алдияр")))

    def test_yeleusizov_support_and_kaburdaev_stays_nonexplicit(self):
        sad = people_engine.apply("Ернур опять ноет", username="Аня", user_id="e")
        shy = people_engine.apply("Таулан Кабурдаев", username="Аня", user_id="t")
        self.assertTrue(any(word in sad["line"].lower() for word in ("жал", "тяжел", "поддерж", "послуш", "забот")))
        self.assertTrue(any(word in shy["line"].lower() for word in ("бариста", "смен", "ранобэ", "манг", "неловк")))
        self.assertNotIn("секс", shy["line"].lower())


    def test_new_participant_profiles_are_recognized(self):
        cases = {
            "Рустам Бабаханов": "rustam",
            "Александр Прайм": "prime",
            "Бекболат": "prime",
            "Илья Исаченко": "ilya",
            "Роман Тимошин": "roman",
            "Таулан Кабурдаев": "kaburdaev",
            "А. Турлыбеков": "turlybekov",
        }
        for text, expected in cases.items():
            found = find_people(text)
            self.assertTrue(found, text)
            self.assertEqual(found[0]["id"], expected, text)

    def test_participant_topics_are_used_when_the_participant_speaks(self):
        message = "сегодня самбо, а завтра снова тренировка"
        result = people_engine.apply(
            message,
            username="Рустам Бабаханов",
            user_id="rustam-self-topic",
        )
        self.assertEqual(result["mode"], "aside")
        rustam = next(person for person in find_people("Рустам Бабаханов"))
        topic_replies = [
            reply
            for topic in rustam.get("topic_replies", {}).values()
            for reply in topic.get("replies", [])
        ]
        self.assertIn(result["line"], topic_replies)

    def test_topic_specific_replies_are_selected(self):
        cases = [
            ("Рустам опять рассказывает про Нацуки", "rustam"),
            ("Абиюков опять рассказывает про аниме", "abiyukov"),
            ("Алдияр назвал это ларпом", "turlybekov"),
            ("Таулан после смены читает ранобэ", "kaburdaev"),
            ("Илья Исаченко попал в очередную шутку", "ilya"),
            ("Роман Тимошин опять хейтит One Piece", "roman"),
            ("Кувано снова спорит в Твиттере", "kuvano"),
        ]
        for message, expected_id in cases:
            result = people_engine.apply(message, username="Аня", user_id=expected_id)
            self.assertIn(result["mode"], ("replace", "aside"), message)
            profile = next(person for person in find_people(message) if person["id"] == expected_id)
            topic_replies = [
                reply
                for topic in profile.get("topic_replies", {}).values()
                for reply in topic.get("replies", [])
            ]
            self.assertIn(result["line"], topic_replies, message)


if __name__ == "__main__":
    unittest.main()
