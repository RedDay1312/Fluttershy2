from core.dialogue import DialogueEngine

from core.topic_reactions import (
    EQUESTRIA_RULES,
    GENERAL_RULES,
    WEIRD_RULES,
    TopicReactionEngine,
    topic_reply,
)


def test_equestria_has_a_broad_world_topic_catalog():
    keys = {key for key, _patterns, _replies in EQUESTRIA_RULES}
    expected = {
        "ponyville", "canterlot", "everfree", "crystal_empire",
        "cloudsdale", "manehattan", "cutie_marks", "elements",
        "school_of_friendship", "changelings", "griffons", "dragons",
        "hippogriffs", "alicorns", "villains", "wonderbolts",
        "history", "royalty",
    }
    assert expected <= keys
    assert len(EQUESTRIA_RULES) >= 18
    assert all(len(replies) >= 2 for _key, _patterns, replies in EQUESTRIA_RULES)


def test_equestria_places_and_lore_get_distinct_responses():
    cases = [
        ("Расскажи про Вечнодикий лес.", "Вечнодикий лес"),
        ("Что такое Кристальное сердце?", "кристальн"),
        ("Чем интересен Клаудсдейл?", "Клаудсдейл"),
        ("Что думаешь о Понивилле?", "понивилл"),
        ("Зачем нужны знаки отличия?", "знак"),
        ("Что такое Элементы гармонии?", "Элементы гармонии"),
        ("Расскажи про чейнджлингов.", ("чейнджлинг", "кризалис", "торакс")),
        ("Кто такие гиппогрифы?", ("гиппогриф", "сиквестрия", "маунт-арис")),
        ("Расскажи о Чудо-молниях.", "Чудо-молнии"),
    ]
    engine = TopicReactionEngine()
    for index, (text, expected) in enumerate(cases):
        reply = engine.respond(text, user_id=f"equestria-{index}")
        assert reply is not None, text
        if isinstance(expected, tuple):
            assert any(item in reply.casefold() for item in expected), (text, reply)
        else:
            assert expected.casefold() in reply.casefold(), (text, reply)


def test_equestria_followup_uses_recent_world_topic():
    engine = TopicReactionEngine()
    history = [
        {"role": "user", "text": "Я хочу однажды побывать в Кристальной империи."},
        {"role": "assistant", "text": "Это удивительное место."},
    ]
    reply = engine.respond("А как там?", history=history, user_id="equestria-follow")
    assert reply is not None
    assert "Кристальн" in reply


def test_unusual_hypotheticals_get_playful_reactions():
    cases = [
        "Что если у каждого человека была бы вторая тень?",
        "Представь, что холодильник умеет разговаривать.",
        "Если бы можно было остановить время на час, что бы ты сделала?",
        "Как думаешь, существуют ли привидения?",
        "А если бы мы нашли динозавра?",
        "Что скрывается в глубинах океана?",
    ]
    for index, text in enumerate(cases):
        reply = topic_reply(text, user_id=f"weird-{index}")
        assert reply, text


def test_everyday_interest_topics_are_not_left_as_unknown():
    cases = [
        "Я весь вечер играл в Майнкрафт.",
        "Сегодня досмотрел новое аниме.",
        "Слушаю один и тот же альбом уже неделю.",
        "Я занимаюсь видеомонтажом.",
        "Собираю новый компьютер.",
        "Сегодня была тяжёлая смена.",
        "За окном сильная гроза.",
        "Я собираюсь в путешествие.",
        "Мне скучно, не знаю чем заняться.",
    ]
    for index, text in enumerate(cases):
        reply = topic_reply(text, user_id=f"general-{index}")
        assert reply, text


def test_unrelated_text_does_not_receive_a_forced_topic_reply():
    assert topic_reply("Сегодня я купил хлеб и вернулся домой.") is None
    assert topic_reply("Сколько будет 17 умножить на 23?") is None
    assert topic_reply("Я написал комплимент другу.") is None
    assert topic_reply("Я единственный сын в семье.") is None
    assert topic_reply("Хочу есть, но не знаю что приготовить.") is not None


def test_topic_replies_avoid_recent_exact_repeats():
    engine = TopicReactionEngine()
    replies = [
        engine.respond("Расскажи про Понивилль.", user_id="repeat-equestria")
        for _ in range(4)
    ]
    assert len(set(replies)) == len(replies)


def test_dialogue_engine_uses_the_new_equestria_topic_replies():
    engine = DialogueEngine()
    reply = engine.respond(
        "Расскажи про Кристальную империю.",
        user_id="dialogue-equestria-topic",
        username="Аня",
    )
    assert "Кристальн" in reply


def test_dialogue_engine_uses_unusual_hypothetical_replies():
    engine = DialogueEngine()
    reply = engine.respond(
        "А что если у каждого человека была бы вторая тень?",
        user_id="dialogue-weird-topic",
        username="Аня",
    )
    assert reply
    assert any(piece in reply.lower() for piece in ("стран", "необыч", "представ", "мысл"))


def test_new_reaction_library_has_many_independent_topics():
    assert len(GENERAL_RULES) >= 10
    assert len(WEIRD_RULES) >= 10

def test_ambiguous_everyday_words_do_not_trigger_unrelated_topics():
    samples = (
        "Я видел это вчера",
        "Как-то странно получилось",
        "В холодильнике пусто",
        "Я поставил",
    )
    for index, text in enumerate(samples):
        assert topic_reply(text, user_id=f"ambiguous-{index}") is None


def test_specific_words_still_trigger_their_intended_topics():
    samples = (
        "Смотрю новое видео",
        "Хочу посетить другую страну",
        "На улице холодно",
        "Опубликовал пост",
    )
    for index, text in enumerate(samples):
        assert topic_reply(text, user_id=f"specific-{index}") is not None
