import time
from unittest.mock import patch

from core.dialogue import DialogueEngine
from core.interjections import (
    InterjectionEngine,
    has_interjection_opportunity,
    interjection_reply,
)


def group_history(current_text, names=("Алексей", "Евгений", "Алексей")):
    now = time.time()
    texts = (
        "Я вообще люблю животных и часто читаю о них.",
        "А я вчера узнал кое-что интересное.",
        current_text,
    )
    return [
        {
            "name": name,
            "text": text,
            "is_bot": False,
            "timestamp": now - (len(names) - index) * 3,
        }
        for index, (name, text) in enumerate(zip(names, texts))
    ]


def test_common_myths_are_detected_for_correction():
    cases = (
        "Пауки — это насекомые.",
        "Летучие мыши совершенно слепые.",
        "У золотой рыбки память всего три секунды.",
        "Страусы прячут голову в песок.",
        "Молния не бьёт дважды в одно место.",
        "Великую Китайскую стену видно из космоса.",
        "Человек использует только 10 процентов мозга.",
        "Быки злятся именно из-за красного цвета.",
        "Киты — это рыбы.",
        "Смена времён года происходит, потому что Земля ближе к Солнцу.",
        "В космосе звук прекрасно распространяется.",
    )
    for text in cases:
        assert has_interjection_opportunity(text), text


def test_known_false_myth_claims_are_not_corrected_again():
    for text in (
        "Пауки не являются насекомыми.",
        "Летучие мыши не слепые.",
        "Киты вообще-то не рыбы.",
        "Это миф, что страусы прячут голову в песок.",
        "Неправда, что Великую Китайскую стену видно из космоса.",
    ):
        # A true correction by another participant should not be interrupted.
        assert not InterjectionEngine.match(text), text


def test_useful_animal_and_nature_details_are_recognized():
    cases = (
        "У нас дома появился кролик.",
        "Мой кот постоянно мурлычет.",
        "Вчера смотрел документалку про осьминогов.",
        "Пчёлы такие интересные.",
        "Совы выглядят очень загадочно.",
        "Вороны довольно умные.",
        "Я впервые увидел аксолотля.",
        "Лисы красивые животные.",
        "Синий кит просто огромный.",
    )
    for text in cases:
        assert has_interjection_opportunity(text), text


def test_unrelated_words_do_not_trigger_animal_facts():
    for text in (
        "Это совершенно обычный день.",
        "С дерева упал лист.",
        "Посмотрел китайский фильм.",
        "Которая из этих книг тебе нравится?",
    ):
        assert InterjectionEngine.match(text) is None, text


def test_fun_facts_are_suppressed_during_distressing_messages():
    for text in (
        "Мой кролик умер вчера.",
        "Кошка сильно заболела.",
        "Собаку покусали во дворе.",
    ):
        assert InterjectionEngine.match(text) is None, text


def test_disagreement_can_receive_a_calm_bridge_reply():
    assert has_interjection_opportunity("Да нет, ты не прав.")
    reply = interjection_reply(
        "Да нет, ты не прав.",
        history=group_history("Да нет, ты не прав."),
        peer_id="debate-room",
    )
    assert reply
    assert any(piece in reply.casefold() for piece in ("по-разному", "спор", "соглас", "взгля"))


def test_interjection_requires_multiple_people_in_an_active_chat():
    text = "Пауки — это насекомые."
    one_person = group_history(text, names=("Алексей", "Алексей", "Алексей"))
    now = time.time()
    two_messages_only = [
        {"name": "Алексей", "text": "Я люблю животных.", "is_bot": False, "timestamp": now - 3},
        {"name": "Евгений", "text": text, "is_bot": False, "timestamp": now},
    ]

    assert interjection_reply(text, history=one_person, peer_id="one-speaker") is None
    assert interjection_reply(text, history=two_messages_only, peer_id="short-chat") is None


def test_interjection_requires_current_message_to_be_the_latest_chat_message():
    text = "Пауки — это насекомые."
    history = group_history("Другая реплика")
    assert interjection_reply(text, history=history, peer_id="stale-current") is None


def test_stale_messages_do_not_form_an_active_discussion():
    text = "Пауки — это насекомые."
    now = time.time()
    history = [
        {"name": "Алексей", "text": "Я люблю животных.", "is_bot": False, "timestamp": now - 600},
        {"name": "Евгений", "text": "Читаю про пауков.", "is_bot": False, "timestamp": now - 500},
        {"name": "Алексей", "text": text, "is_bot": False, "timestamp": now},
    ]
    assert interjection_reply(text, history=history, peer_id="stale-room") is None


def test_bot_messages_do_not_count_as_chat_participants():
    text = "Пауки — это насекомые."
    history = group_history(text)
    history[1]["is_bot"] = True
    assert interjection_reply(text, history=history, peer_id="bot-not-speaker") is None


def test_correction_replies_are_varied_for_the_same_chat():
    engine = InterjectionEngine()
    history = group_history("Пауки — это насекомые.")
    first = engine.respond("Пауки — это насекомые.", history, peer_id="varied-room")
    second = engine.respond("Пауки — это насекомые.", history, peer_id="varied-room")
    assert first
    assert second
    assert first != second


def test_dialogue_engine_uses_interjection_only_when_decision_allows_it():
    text = "Пауки — это насекомые."
    history = group_history(text)
    engine = DialogueEngine()
    reply = engine.respond(
        text,
        user_id="group-interjection-dialogue",
        username="Гость",
        peer_id="interjection-dialogue-room",
        chat_history=history,
        interjection_mode=True,
    )
    assert "паукообраз" in reply.casefold()


def test_dialogue_engine_does_not_inject_into_ordinary_direct_replies():
    text = "Пауки — это насекомые."
    history = group_history(text)
    engine = DialogueEngine()
    reply = engine.respond(
        text,
        user_id="no-group-interjection",
        username="Алексей",
        peer_id="ordinary-reply-room",
        chat_history=history,
        interjection_mode=False,
    )
    assert "паукообраз" not in reply.casefold()
