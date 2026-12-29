from unittest.mock import patch

from core.dialogue import DialogueEngine
from core.episode_quotes import EPISODE_QUOTES, EpisodeQuoteEngine
from core.topic_reactions import FLUTTERSHY_RULES, TopicReactionEngine


def quote_ids_for(text):
    engine = EpisodeQuoteEngine()
    return {item["id"] for item in engine._matching_quotes(engine._normalize(text))}


def test_fluttershy_profile_has_distinct_character_topics():
    keys = {key for key, _patterns, _replies in FLUTTERSHY_RULES}
    expected = {
        "fluttershy_identity",
        "shyness",
        "fluttershy_home",
        "angel_bunny",
        "spike_affection",
        "protective_kindness",
        "flight_confidence",
        "talkative_when_comfortable",
        "sewing_and_fashion",
    }
    assert expected <= keys
    assert all(len(replies) >= 2 for _key, _patterns, replies in FLUTTERSHY_RULES)


def test_fluttershy_profile_topics_are_recognized_separately():
    cases = (
        ("Почему Флаттершай стесняется при знакомстве?", "shyness"),
        ("Где находится домик Флаттершай?", "fluttershy_home"),
        ("Расскажи про Энджела.", "angel_bunny"),
        ("Спайк — такой милый маленький дракон.", "spike_affection"),
        ("Элемент доброты — это слабость?", "protective_kindness"),
        ("Флаттершай боится летать?", "flight_confidence"),
        ("Флаттершай, ты такая болтушка!", "talkative_when_comfortable"),
        ("Рукава слишком узкие, а воротник не подходит.", "sewing_and_fashion"),
    )
    engine = TopicReactionEngine()
    for index, (text, expected) in enumerate(cases):
        matched = engine._find_rule(text, FLUTTERSHY_RULES)
        assert matched and matched[0] == expected, (text, matched)
        reply = engine.respond_fluttershy(text, user_id=f"profile-{index}")
        assert reply in matched[1], (text, reply)


def test_fluttershy_profile_followup_uses_recent_character_topic():
    engine = TopicReactionEngine()
    history = [
        {"role": "user", "text": "Расскажи про Энджела."},
        {"role": "assistant", "text": "Энджел — кролик Флаттершай."},
    ]
    reply = engine.respond_fluttershy(
        "А какой он?",
        history=history,
        user_id="angel-follow-up",
    )
    assert reply
    assert "энджел" in reply.casefold() or "кролик" in reply.casefold()


def test_dialogue_engine_prioritizes_fluttershy_profile_over_generic_mlp_reply():
    engine = DialogueEngine()
    reply = engine.respond(
        "Расскажи о Флаттершай. Какая она?",
        user_id="profile-dialogue",
        username="Аня",
    )
    assert any(piece in reply.casefold() for piece in ("пегас", "живот", "застен", "добр"))


def test_new_quote_collection_contains_the_user_supplied_scenes():
    ids = {item["id"] for item in EPISODE_QUOTES}
    expected = {
        "magic_friendship_polite_correction",
        "magic_friendship_baby_dragon",
        "ticket_master_second_ticket",
        "ticket_master_best_friend_angel",
        "griffon_one_year_older",
        "dragonshy_protect_friends",
        "suited_for_success_sewing_critique",
        "stare_master_animal_gift",
        "stare_master_rescue_please_wait",
        "stare_master_scold_bully",
        "best_night_ever_talkative",
        "best_night_ever_animal_trap",
        "best_night_ever_love_me",
        "return_of_harmony_wet_twilight",
        "hurricane_fluttershy_confidence",
        "discord_home_full_of_events",
        "discord_see_him_more_kindly",
        "scare_master_nightmare_night",
        "huffields_mc_colts_stop_shouting",
        "zephyr_breeze_do_not_focus_on_result",
        "mean_fluttershy_alternate_persona",
        "opposite_fluttershy_tired_of_being_shy",
    }
    assert expected <= ids
    assert len(EPISODE_QUOTES) >= 25


def test_new_episode_quotes_match_their_context():
    cases = (
        ("Сэр, вы звучите не совсем складно.", "magic_friendship_polite_correction"),
        ("Ах, малютка дракон!", "magic_friendship_baby_dragon"),
        ("Ты ещё никому не отдала второй билет?", "ticket_master_second_ticket"),
        ("Мы делаем это ради билета.", "ticket_master_best_friend_angel"),
        ("Я на год старше тебя.", "griffon_one_year_older"),
        ("Вы не можете обижать моих друзей.", "dragonshy_protect_friends"),
        ("Рукава слишком узкие, воротник не подходит к вуали.", "suited_for_success_sewing_critique"),
        ("Я умею ладить с животными. Это мой дар.", "stare_master_animal_gift"),
        ("Не двигайся, я вернусь за тобой.", "stare_master_rescue_please_wait"),
        ("Кем ты себя возомнил?", "stare_master_scold_bully"),
        ("Ты такая болтушка.", "best_night_ever_talkative"),
        ("Я вас поймаю, мои дорогие.", "best_night_ever_animal_trap"),
        ("ВЫ МЕНЯ ПОЛЮБИТЕ-Е-Е!!!", "best_night_ever_love_me"),
        ("Искорка, угадай, что здесь такое мокрое?", "return_of_harmony_wet_twilight"),
        ("Я не должна сдаваться, поверю в себя и докажу что умею летать.", "hurricane_fluttershy_confidence"),
        ("Не припомню, чтобы в моём доме столько событий.", "discord_home_full_of_events"),
        ("Стоит узнать его поближе, и увидите, он очень милый.", "discord_see_him_more_kindly"),
        ("Идеальная Ночь кошмаров.", "scare_master_nightmare_night"),
        ("Не могли бы вы не кричать и не разговаривать одновременно?", "huffields_mc_colts_stop_shouting"),
        ("Я всегда боялась, что не справлюсь.", "zephyr_breeze_do_not_focus_on_result"),
        ("Самые глупые пони Понивилля пытаются втолковать новой Флаттершай, как ей жить.", "mean_fluttershy_alternate_persona"),
        ("Надоело быть милашкой и тихоней.", "opposite_fluttershy_tired_of_being_shy"),
    )
    for text, expected_id in cases:
        assert expected_id in quote_ids_for(text), (text, expected_id)


def test_new_quote_can_be_added_to_a_contextual_reply():
    engine = EpisodeQuoteEngine()
    with patch("core.episode_quotes.random.random", return_value=0.0):
        reply = engine.apply(
            response="Ты можешь поверить в себя.",
            text="Я не должна сдаваться. Поверю в себя и докажу, что умею летать.",
            user_id="new-fluttershy-quote",
        )
    assert "Вы все правы!" in reply
    assert not any(item["episode"] in reply for item in EPISODE_QUOTES)


def test_new_quotes_are_selected_without_immediate_repetition():
    engine = EpisodeQuoteEngine()
    with patch("core.episode_quotes.random.random", return_value=0.0):
        first = engine.apply(
            "Ответ один.",
            "Я умею ладить с животными. Это мой дар.",
            "varied-character-quotes",
        )
        second = engine.apply(
            "Ответ два.",
            "Я умею ладить с животными. Это мой дар.",
            "varied-character-quotes",
        )
    assert first != "Ответ один."
    assert second == "Ответ два."
