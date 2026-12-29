from core.chat_log import clear, record, recent
from core.dialogue import DialogueEngine
from core.lore import ANSWERS, KNOWLEDGE_BASE, lore_reply


def test_sglypa_identity_home_and_hobbies():
    identity = lore_reply("Кто такой Сглыпа?")
    home = lore_reply("Где живёт Сглыпа?")
    hobbies = lore_reply("Что Сглыпа любит делать?")

    assert identity in ANSWERS["sglypa"]["identity"]
    assert "лягушка" in identity.lower()
    assert home in ANSWERS["sglypa"]["home"]
    assert hobbies in ANSWERS["sglypa"]["hobbies"]


def test_spoilerna_description_and_health_boundary():
    description = lore_reply("Что такое Спойлерная?")
    health = lore_reply("В Спойлерной у меня высокая температура")

    assert description in ANSWERS["spoiler"]["identity"]
    assert health in ANSWERS["spoiler"]["medical"]


def test_reply_to_fluttershy_is_used_by_local_dialogue():
    engine = DialogueEngine()
    reply = engine.respond(
        "почему?",
        user_id="quoted-bot-user",
        username="Аня",
        reply_to={"text": "Коты очень милые.", "from_bot": True},
    )

    assert "Коты очень милые." in reply


def test_reply_to_another_participant_is_not_attributed_to_fluttershy():
    engine = DialogueEngine()
    reply = engine.respond(
        "почему?",
        user_id="quoted-user-user",
        username="Аня",
        reply_to={"text": "Я считаю, что коты очень милые.", "from_bot": False},
    )

    assert "Я считаю, что коты очень милые." in reply
    assert "чужие мотивы" in reply or "не хочу додумывать" in reply


def test_chat_log_is_shared_by_all_speakers():
    peer = "test-peer-shared-local"
    clear(peer)
    record(peer, "Алексей", "вопрос про котов")
    record(peer, "Настя", "а что ты думаешь?")
    record(peer, "Флаттершай", "Коты милые!", is_bot=True)

    items = recent(peer)
    assert [item["name"] for item in items] == ["Алексей", "Настя", "Флаттершай"]
    assert items[-1]["is_bot"] is True
    clear(peer)


def test_chat_log_ignores_empty_messages():
    peer = "test-peer-empty-local"
    clear(peer)
    record(peer, "Настя", "   ")
    assert recent(peer) == []
    clear(peer)


def test_sglypa_has_topic_specific_answers():
    assert len(KNOWLEDGE_BASE["sglypa"]["facts"]) >= 8
    cases = [
        ("Почему Сглыпа такой шумный?", "noise"),
        ("Почему Сглыпа квакает?", "croak"),
        ("Что Сглыпа любит делать?", "hobbies"),
        ("Как вы со Сглыпой познакомились?", "meeting"),
        ("Расскажи историю про Сглыпу", "story"),
        ("Сглыпа правда чат-бот?", "chatbot"),
        ("А он добрый?", "kindness"),
    ]
    for question, category in cases:
        history = [
            {"role": "user", "text": "Расскажи про Сглыпу."},
            {"role": "assistant", "text": "Сглыпа — мой давний друг."},
        ] if question == "А он добрый?" else None
        answer = lore_reply(question, history=history)
        assert answer in ANSWERS["sglypa"][category], (question, answer, category)


def test_unknown_sglypa_personal_facts_are_not_invented():
    unknown = KNOWLEDGE_BASE["sglypa"]["unknown"]
    cases = [
        ("Сколько Сглыпе лет?", "age"),
        ("Какого цвета Сглыпа?", "appearance"),
        ("Кто родители Сглыпы?", "family"),
    ]
    for question, category in cases:
        assert lore_reply(question) == unknown[category]


def test_spoilerna_has_dedicated_answers_for_common_questions():
    cases = [
        ("Для чего нужна Спойлерная?", "purpose"),
        ("Какие правила в Спойлерной?", "rules"),
        ("Можно ли рассказать секрет в Спойлерной?", "privacy"),
        ("Спойлерная — это настоящая лечебница?", "healing"),
        ("Кто создал Спойлерную?", "creator"),
        ("Кто администратор Спойлерной?", "admins"),
        ("Почему в Спойлерной такая атмосфера?", "atmosphere"),
        ("Что обычно обсуждают в Спойлерной?", "topics"),
        ("Можно ли вступить в Спойлерную?", "welcome"),
        ("Что делать, если участники Спойлерной поссорились?", "conflict"),
        ("Кто там обычно общается в Спойлерной?", "members"),
    ]
    for question, category in cases:
        assert lore_reply(question) in ANSWERS["spoiler"][category], (question, category)


def test_short_followup_about_sglypa_uses_previous_topic():
    history = [
        {"role": "user", "text": "Расскажи про Сглыпу."},
        {"role": "assistant", "text": "Сглыпа — мой давний друг-лягушка."},
    ]
    assert lore_reply("А он добрый?", history=history) in ANSWERS["sglypa"]["kindness"]


def test_short_followup_about_spoilerna_uses_previous_topic():
    history = [
        {"role": "user", "text": "Что такое Спойлерная?"},
        {"role": "assistant", "text": "Это наша общая беседа."},
    ]
    assert lore_reply("А какая там атмосфера?", history=history) in ANSWERS["spoiler"]["atmosphere"]


def test_unrelated_message_does_not_inherit_old_lore_topic():
    history = [{"role": "assistant", "text": "Сглыпа — мой друг-лягушка."}]
    assert lore_reply("Сегодня я купил новый компьютер.", history=history) is None


def test_latest_explicit_entity_wins():
    history = [
        {"role": "assistant", "text": "Сглыпа — мой друг."},
        {"role": "assistant", "text": "Спойлерная — наша общая беседа."},
    ]
    assert lore_reply("А что там происходит?", history=history) in ANSWERS["spoiler"]["atmosphere"]


def test_dialogue_engine_carries_sglypa_topic_into_followup():
    engine = DialogueEngine()
    engine.respond("Расскажи про Сглыпу.", user_id="lore-followup-sglypa", username="Аня")
    answer = engine.respond("А почему он такой шумный?", user_id="lore-followup-sglypa", username="Аня")
    assert any(answer.startswith(line) for line in ANSWERS["sglypa"]["noise"])


def test_dialogue_engine_carries_spoilerna_topic_into_followup():
    engine = DialogueEngine()
    engine.respond("Что такое Спойлерная?", user_id="lore-followup-spoiler", username="Аня")
    answer = engine.respond("А кто там обычно общается?", user_id="lore-followup-spoiler", username="Аня")
    assert answer in ANSWERS["spoiler"]["members"]


def test_colloquial_spoilerna_alias_is_recognized():
    assert lore_reply("Что обычно происходит в конфе?") in ANSWERS["spoiler"]["unknown"]


def test_conference_word_does_not_trigger_spoilerna():
    assert lore_reply("На конференции обсуждали чат-ботов.") is None


def test_lore_does_not_match_unrelated_text():
    assert lore_reply("Сколько будет 2+2?") is None


def test_spoilerna_clinic_question_has_a_specific_answer():
    answer = lore_reply("Спойлерная — это настоящая лечебница?")
    assert answer in ANSWERS["spoiler"]["healing"]


def test_dialogue_history_is_isolated_between_chats_for_same_user():
    engine = DialogueEngine()
    engine.respond(
        "Я люблю котов.",
        user_id="same-user-multiple-chats",
        username="Аня",
        peer_id="room-one",
    )

    first_chat = engine.get_history("same-user-multiple-chats", peer_id="room-one")
    second_chat = engine.get_history("same-user-multiple-chats", peer_id="room-two")

    assert any(item["text"] == "Я люблю котов." for item in first_chat)
    assert second_chat == []
