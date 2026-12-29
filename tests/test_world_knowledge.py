import os
import random
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.world_knowledge import status_reply, world_reply


def test_status_depends_on_hour():
    morning = status_reply("как дела?", now=datetime(2026, 12, 29, 10, 0), rng=random.Random(1))
    evening = status_reply("как дела?", now=datetime(2026, 12, 29, 20, 0), rng=random.Random(1))
    assert "сад" in morning or "зверят" in morning
    assert "ужин" in evening or "вечер" in evening


def test_what_are_you_doing_answers_activity():
    line = status_reply("что делаешь?", now=datetime(2026, 12, 29, 15, 0))
    assert "окну" in line or "птичек" in line
    assert line.endswith("А ты чем занимаешься?")


def test_status_ignores_unrelated_text():
    assert status_reply("сколько будет 2+2?") is None


def test_identity_question_returns_identity():
    line = world_reply("кто такая Твайлайт?")
    assert line.startswith("Твайлайт Спаркл")


def test_equestria_definition():
    assert world_reply("что такое Эквестрия?").startswith("Эквестрия")


def test_fact_does_not_repeat_twice_in_a_row():
    rng = random.Random(5)
    first = world_reply("Рарити любит шить?", rng=rng)
    second = world_reply("Рарити любит шить?", rng=rng)
    assert first != second


def test_unrelated_text_gets_no_world_reply():
    assert world_reply("какая погода завтра?") is None
