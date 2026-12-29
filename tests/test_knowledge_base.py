import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.live_info as live
from core.knowledge_base import knowledge_reply, _items


def test_knowledge_base_loads_items():
    assert len(_items()) >= 40


def test_capital_question_is_answered():
    assert knowledge_reply("столица Японии?") == "Столица Японии — Токио."


def test_term_definition_matches_by_term():
    assert knowledge_reply("что такое инфляция").startswith("Инфляция")


def test_all_keywords_must_match():
    assert knowledge_reply("столица") is None


def test_unrelated_text_returns_none():
    assert knowledge_reply("сколько будет 2+2") is None


def test_weather_without_coordinates_is_honest(monkeypatch):
    monkeypatch.delenv("FLUTTERSHY_LAT", raising=False)
    monkeypatch.delenv("FLUTTERSHY_LON", raising=False)
    line = live.weather_reply("какая погода?")
    assert "не могу" in line


def test_weather_with_coordinates_uses_fetch(monkeypatch):
    monkeypatch.setenv("FLUTTERSHY_LAT", "60.17")
    monkeypatch.setenv("FLUTTERSHY_LON", "24.94")
    if live._weather_cache is not None:
        live._weather_cache.clear()
    fake = lambda lat, lon: {"temperature_2m": -3.4, "weather_code": 71, "wind_speed_10m": 4.2}
    line = live.weather_reply("какая погода сейчас?", fetch=fake)
    assert "-3°" in line and "снег" in line


def test_weather_fetch_failure_is_honest(monkeypatch):
    monkeypatch.setenv("FLUTTERSHY_LAT", "60.17")
    monkeypatch.setenv("FLUTTERSHY_LON", "24.94")
    if live._weather_cache is not None:
        live._weather_cache.clear()
    line = live.weather_reply("какая погода?", fetch=lambda lat, lon: None)
    assert "не получается" in line


def test_holiday_reply_without_package_is_honest(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "holidays":
            raise ImportError
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert "календарь" in live.holiday_reply("какой сегодня праздник?", today=date(2026, 1, 1))


def test_unrelated_text_gets_no_live_info():
    assert live.weather_reply("сколько будет 2+2") is None
    assert live.holiday_reply("сколько будет 2+2") is None


def test_numbers_are_spelled_in_words():
    from core.reply_guard import simple_math_reply
    assert "четыре" in simple_math_reply("сколько будет 2+2?")


def test_future_date_uses_dateparser():
    from datetime import datetime
    from core.everyday import future_date_reply
    line = future_date_reply("какая дата будет через неделю?", now=datetime(2026, 12, 29, 10, 0))
    assert "5 января 2027" in line


def test_laugh_emoji_gets_reaction():
    import random
    from core.liveliness import liveliness_reply
    line = liveliness_reply("😂😂", "emoji-laugh", random.Random(1), chance=1.0, now=1000)
    assert line and "смешно" in line



def test_weather_tomorrow_uses_daily_forecast(monkeypatch):
    monkeypatch.setenv("FLUTTERSHY_LAT", "60.17")
    monkeypatch.setenv("FLUTTERSHY_LON", "24.94")
    if live._weather_cache is not None:
        live._weather_cache.clear()

    payload = {
        "current": {
            "temperature_2m": -3.4,
            "weather_code": 71,
            "wind_speed_10m": 4.2,
        },
        "daily": {
            "temperature_2m_min": [-4.0, -8.0],
            "temperature_2m_max": [1.0, -2.0],
            "precipitation_probability_max": [25, 80],
            "weather_code": [71, 71],
        },
    }

    line = live.weather_reply("какая погода завтра?", fetch=lambda lat, lon: payload)
    assert "Завтра" in line
    assert "от -8 до -2°" in line
    assert "80%" in line


def test_weather_invalid_coordinates_do_not_crash(monkeypatch):
    monkeypatch.setenv("FLUTTERSHY_LAT", "not-a-number")
    monkeypatch.setenv("FLUTTERSHY_LON", "24.94")

    line = live.weather_reply("какая погода сейчас?")
    assert "некорректны" in line


def test_weather_out_of_range_coordinates_are_rejected(monkeypatch):
    monkeypatch.setenv("FLUTTERSHY_LAT", "120")
    monkeypatch.setenv("FLUTTERSHY_LON", "24.94")

    line = live.weather_reply("какая погода сейчас?")
    assert "допустимые пределы" in line
