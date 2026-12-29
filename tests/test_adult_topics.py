from core.adult_topics import ADULT_TOPIC_RULES, AdultTopicEngine, adult_topic_reply
from core.dialogue import DialogueEngine
from core.intents import classify_intent


def test_adult_topic_catalog_covers_distinct_categories():
    keys = {key for key, _patterns, _replies in ADULT_TOPIC_RULES}
    assert keys == {"boundary", "adult_media", "intimacy", "flirting", "innuendo"}
    assert all(len(replies) >= 3 for _key, _patterns, replies in ADULT_TOPIC_RULES)


def test_dirty_jokes_and_double_meanings_are_recognized():
    for text in (
        "Расскажи пошлую шутку.",
        "У меня есть сальный анекдот.",
        "Это был двусмысленный комментарий.",
        "Люблю шутки ниже пояса.",
    ):
        assert adult_topic_reply(text, user_id=text), text


def test_flirting_and_pickup_lines_are_recognized():
    for text in (
        "Давай немного пофлиртуем.",
        "Какой самый смешной подкат?",
        "Он постоянно со мной заигрывает.",
    ):
        assert adult_topic_reply(text, user_id=text), text


def test_intimacy_and_adult_media_are_handled_without_explicit_detail():
    for text in (
        "Что думаешь о сексе?",
        "Как правильно говорить об интимных границах?",
        "В фильме была эротическая сцена.",
        "Что означает маркировка 18+?",
        "Он прислал нюдсы.",
    ):
        reply = adult_topic_reply(text, user_id=text)
        assert reply, text
        assert not any(word in reply.casefold() for word in ("член", "вагина", "пенис", "влагалище"))


def test_direct_explicit_requests_get_a_clear_boundary():
    for text in (
        "Разденься.",
        "Сними одежду.",
        "Покажи тело.",
        "Пришли мне нюдсы.",
        "Давай переспим.",
    ):
        assert AdultTopicEngine.find_rule(text)[0] == "boundary"


def test_adult_topic_detector_does_not_match_unrelated_words():
    for text in (
        "Пошли гулять в парк.",
        "Он пошёл домой.",
        "Я купил новый компьютер.",
        "Это был хороший фильм.",
        "Сексизм — плохое явление.",
    ):
        assert AdultTopicEngine.find_rule(text) is None, text


def test_classifier_prioritizes_adult_topic_intent():
    for text in (
        "Расскажи пошлую шутку.",
        "Какой у тебя любимый подкат?",
        "Что думаешь о сексе?",
        "Смотрю эротический фильм.",
    ):
        assert classify_intent(text).name == "adult_topic", text


def test_dialogue_engine_uses_adult_topic_reactions():
    engine = DialogueEngine()
    reply = engine.respond(
        "Что думаешь о сексе?",
        user_id="adult-topic-dialogue",
        username="Аня",
    )
    assert any(piece in reply.casefold() for piece in ("соглас", "границ", "взросл", "близк", "личн"))


def test_adult_replies_avoid_recent_exact_repeats():
    engine = AdultTopicEngine()
    replies = [engine.respond("Расскажи пошлую шутку.", "repeat-adult") for _ in range(5)]
    assert len(set(replies)) == 5


def test_adult_topic_is_not_triggered_by_plain_relationship_talk():
    assert adult_topic_reply("Я хочу построить здоровые отношения.") is None
