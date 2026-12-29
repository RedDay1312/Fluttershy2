from core.intents import classify_intent


def test_new_common_topics_have_specific_intents():
    cases = [
        ("Сегодня играю в Minecraft.", "gaming"),
        ("Начал читать новую мангу.", "anime"),
        ("Слушаю новый альбом.", "music"),
        ("Я делаю видеомонтаж.", "creative"),
        ("Собираю компьютер и выбираю видеокарту.", "technology"),
        ("У меня сегодня тяжёлая смена.", "work_study"),
        ("За окном сильная гроза.", "weather"),
        ("Планирую путешествие.", "travel"),
        ("В интернете опять спорят из-за мема.", "internet"),
        ("Мне скучно.", "boredom"),
        ("А что если время остановится?", "hypothetical"),
        ("Расскажи про Эквестрию.", "equestria"),
    ]
    for text, expected in cases:
        result = classify_intent(text)
        assert result.name == expected, (text, result.name, expected)
