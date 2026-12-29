import os
import random
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.everyday import everyday_reply, extra_character_reply
from core.world_knowledge import world_reply


def test_time_is_computed_from_clock():
    assert everyday_reply("который час?", now=datetime(2026, 12, 29, 9, 5)) == "Сейчас 09:05."


def test_date_has_weekday_and_month():
    line = everyday_reply("какой сегодня день?", now=datetime(2026, 12, 29, 9, 5))
    assert "вторник" in line and "29 декабря 2026" in line


def test_love_question_gets_gentle_reply():
    line = everyday_reply("я влюбилась в одноклассника", rng=random.Random(1))
    assert line and "секс" not in line.lower()


def test_breakup_gets_comfort():
    from core.everyday import _LOVE_TRIGGERS
    breakup = next(opts for pat, opts in _LOVE_TRIGGERS if pat.search("расстал"))
    line = everyday_reply("меня бросил парень", rng=random.Random(2))
    assert line in breakup


def test_unrelated_text_gets_no_everyday_reply():
    assert everyday_reply("сколько будет 2+2?") is None


def test_extra_character_identity():
    import re
    pattern = re.compile(r"кто (так(ой|ая|ое)|это)|что (так(ое|ой|ая)|за)|расскажи (про|о)\b")
    line = extra_character_reply("кто такой Дискорд?", pattern)
    assert line.startswith("Дискорд")


def test_extra_character_reachable_through_world_reply():
    assert world_reply("кто такая Зекора?").startswith("Зекора")


def test_facts_do_not_repeat_twice_in_a_row():
    rng = random.Random(9)
    first = extra_character_reply("расскажи про Трикси", __import__("re").compile("nomatch"), rng=rng)
    second = extra_character_reply("расскажи про Трикси", __import__("re").compile("nomatch"), rng=rng)
    assert first != second
