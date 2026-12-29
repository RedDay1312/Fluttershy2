import random

from core import lore
from core.liveliness import liveliness_reply


def test_sglypa_mention_gets_a_local_answer():
    line = lore.lore_reply("Как там Сглыпа поживает?", rng=random.Random(3))
    assert line in lore.ANSWERS["sglypa"]["unknown"]


def test_spoiler_chat_is_explained_without_promising_a_cure():
    line = lore.lore_reply("Что такое Спойлерная?", rng=random.Random(3))
    assert line in lore.ANSWERS["spoiler"]["identity"]


def test_medical_question_gets_a_clear_limit():
    line = lore.lore_reply("В Спойлерной мне плохо, нужен врач", rng=random.Random(1))
    assert line in lore.ANSWERS["spoiler"]["medical"]


def test_colloquial_spoilerna_alias_is_recognized():
    line = lore.lore_reply("Что обычно происходит в конфе?", rng=random.Random(4))
    assert line in lore.ANSWERS["spoiler"]["unknown"]


def test_specific_sglypa_question_is_not_a_generic_reply():
    line = lore.lore_reply("Почему Сглыпа такой шумный?", rng=random.Random(5))
    assert line in lore.ANSWERS["sglypa"]["noise"]


def test_unknown_sglypa_details_are_not_fabricated():
    line = lore.lore_reply("Какого цвета Сглыпа?", rng=random.Random(2))
    assert line == lore.KNOWLEDGE_BASE["sglypa"]["unknown"]["appearance"]


def test_no_lore_for_unrelated_text():
    assert lore.lore_reply("Сколько будет 2+2?") is None


def test_liveliness_respects_cooldown():
    first = liveliness_reply("ахахаха", "t-key", random.Random(1), chance=1.0, now=1000)
    second = liveliness_reply("ахахаха", "t-key", random.Random(1), chance=1.0, now=1010)
    assert first is not None
    assert second is None


def test_liveliness_ignores_plain_text():
    assert liveliness_reply("какая погода завтра", "t-plain", random.Random(1), chance=1.0, now=1) is None


def test_conference_does_not_trigger_spoilerna_lore():
    assert lore.lore_reply("На конференции обсуждали чат-ботов.") is None
