# =====================================================
# FLUTTERSHY AI — NATURAL LANGUAGE PROCESSING
# =====================================================

import re

from functools import lru_cache
from difflib import SequenceMatcher

try:
    from config import USE_MORPHOLOGY
except ImportError:
    USE_MORPHOLOGY = True

# Ленивая инициализация: MorphAnalyzer тяжёлый и блокировал импорт.
_morph = None


def _get_morph():
    global _morph

    if _morph is None:
        import pymorphy3

        _morph = pymorphy3.MorphAnalyzer()

    return _morph


# =====================================================
# ОЧИСТКА ТЕКСТА
# =====================================================

def clean_text(text: str) -> str:
    """
    Удаляет лишние символы и нормализует пробелы.
    """

    if not text:
        return ""

    text = text.lower().strip()

    text = re.sub(r"https?://\S+", " URL ", text)
    text = re.sub(r"@\w+", " USER ", text)
    text = re.sub(r"\s+", " ", text)

    return text


# =====================================================
# РАЗБИЕНИЕ НА СЛОВА
# =====================================================

def tokenize(text: str) -> list[str]:
    """
    Разбивает текст на слова.
    Сохраняет русские и английские буквы.
    """

    text = clean_text(text)

    return re.findall(
        r"[а-яёa-z0-9]+",
        text,
        flags=re.IGNORECASE,
    )


# =====================================================
# ЛЕММАТИЗАЦИЯ
# =====================================================

@lru_cache(maxsize=20000)
def get_lemma(word: str) -> str:
    """
    Приводит слово к начальной форме.
    """

    word = word.lower()

    if not USE_MORPHOLOGY:
        return word

    try:
        parsed = _get_morph().parse(word)[0]
        return parsed.normal_form

    except Exception:
        return word


def lemmatize(text: str) -> list[str]:
    """
    Преобразует все слова предложения
    в начальные формы.
    """

    words = tokenize(text)

    return [
        get_lemma(word)
        for word in words
    ]


# =====================================================
# ЧАСТИ РЕЧИ
# =====================================================

def get_part_of_speech(word: str) -> str:
    """
    Определяет часть речи.
    """

    if not USE_MORPHOLOGY:
        return "UNKNOWN"

    try:
        parsed = _get_morph().parse(word)[0]
        return parsed.tag.POS or "UNKNOWN"

    except Exception:
        return "UNKNOWN"


def analyze_words(text: str) -> list[dict]:
    """
    Возвращает подробный анализ каждого слова.
    """

    result = []

    if not USE_MORPHOLOGY:
        for word in tokenize(text):
            result.append({
                "word": word,
                "lemma": word,
                "pos": "UNKNOWN",
                "score": 1.0,
            })
        return result

    morph = _get_morph()

    for word in tokenize(text):
        parsed = morph.parse(word)[0]

        result.append({
            "word": word,
            "lemma": parsed.normal_form,
            "pos": parsed.tag.POS or "UNKNOWN",
            "score": parsed.score,
        })

    return result


# =====================================================
# ПОИСК КЛЮЧЕВЫХ СЛОВ
# =====================================================

def extract_keywords(text: str) -> list[str]:
    """
    Извлекает существительные, прилагательные
    и значимые глаголы.
    """

    keywords = []

    for item in analyze_words(text):
        if item["pos"] in ("NOUN", "ADJF", "VERB", "INFN"):
            keywords.append(item["lemma"])

    return keywords


# =====================================================
# СРАВНЕНИЕ СЛОВ
# =====================================================

def similarity(a: str, b: str) -> float:
    """
    Возвращает сходство двух строк от 0 до 1.
    """

    return SequenceMatcher(
        None,
        a.lower(),
        b.lower(),
    ).ratio()


def find_similar_word(
    word: str,
    vocabulary: list[str],
    threshold: float = 0.84,
) -> str | None:
    """
    Ищет наиболее похожее слово в словаре.
    """

    best_word = None
    best_score = 0.0

    for candidate in vocabulary:
        score = similarity(word, candidate)

        if score > best_score:
            best_score = score
            best_word = candidate

    if best_score >= threshold:
        return best_word

    return None


# =====================================================
# ПОИСК ФРАЗ
# =====================================================

def contains_phrase(text: str, phrase: str) -> bool:
    """
    Проверяет наличие фразы с учётом
    начальных форм слов.
    """

    text_words = lemmatize(text)
    phrase_words = lemmatize(phrase)

    if not phrase_words:
        return False

    for i in range(len(text_words) - len(phrase_words) + 1):
        fragment = text_words[
            i:i + len(phrase_words)
        ]

        if fragment == phrase_words:
            return True

    return False


# =====================================================
# ОПРЕДЕЛЕНИЕ ТОНАЛЬНОСТИ
# =====================================================

POSITIVE_WORDS = {
    "хороший", "хорошо", "прекрасный", "милый", "добрый", "радостный",
    "счастливый", "весёлый", "любить", "обожать", "спасибо",
    "красивый", "замечательный", "отличный", "классный", "крутой",
    "восхитительный", "удивительный", "довольный", "гордый",
    "рад", "смешной", "забавный", "уютный", "приятный",
    "нравиться", "кайф", "супер", "класс", "круто",
    "здорово", "офигенно", "шикарно", "великолепно",
    "счастье", "радость", "улыбаться", "смеяться", "облегчение",
    "вдохновлять", "интересный", "восторг",
}

NEGATIVE_WORDS = {
    "плохой", "ужасный", "грустный", "печальный", "злой",
    "ненавидеть", "страшный", "отвратительный", "одинокий",
    "устать", "обидеть", "раздражать", "бесить", "беситься",
    "злиться", "злость", "тревожный", "тревожно", "страшно",
    "грустно", "грустить", "плохо", "тоскливо", "скучно", "больно",
    "обидно", "обида", "разочаровать", "разочарование",
    "кошмар", "кошмарный", "ужас", "ужасно", "мерзкий",
    "отвратительно", "ненависть", "депрессивный", "бесполезный",
    "выгореть", "выгорание", "плакать", "слёзы", "провал",
    "провалиться", "достать", "доставать", "достал",
    "сломать", "сломаться", "проблема",
}

NEGATIONS = {"не", "ни", "нет", "без", "никогда", "ничуть", "вовсе"}
INTENSIFIERS = {"очень", "ужасно", "безумно", "невероятно", "крайне", "настолько", "реально", "чертовски"}

POSITIVE_PHRASES = (
    r"\bмне\s+(?:очень\s+)?хорошо\b",
    r"\bя\s+(?:очень\s+)?рад[аы]?\b",
    r"\bмне\s+нравится\b",
    r"\bв\s+восторге\b",
    r"\bнастроение\s+(?:отличное|прекрасное|замечательное)\b",
    r"\bвсе\s+получилось\b",
    r"\bполучилось\s+отлично\b",
)

NEGATIVE_PHRASES = (
    r"\bмне\s+(?:очень\s+)?плохо\b",
    r"\bмне\s+грустно\b",
    r"\bмне\s+одиноко\b",
    r"\bмне\s+тоскливо\b",
    r"\bменя\s+бесит\b",
    r"\bя\s+устал[а]?\b",
    r"\bнет\s+настроения\b",
    r"\bвсе\s+надоело\b",
    r"\bя\s+в\s+ярости\b",
    r"\bничего\s+не\s+получается\b",
)

def analyze_sentiment(text: str) -> dict:
    """
    Локальная оценка тональности: словарь, устойчивые фразы,
    отрицания, усилители и базовые эмоциональные эмодзи.
    Это не психологическая диагностика и не пытается угадывать
    настроение по нейтральным сообщениям.
    """
    original = str(text or "").lower().replace("ё", "е")
    lemmas = lemmatize(original)
    positive = 0.0
    negative = 0.0
    positive_hits = 0
    negative_hits = 0

    for index, lemma in enumerate(lemmas):
        if lemma not in POSITIVE_WORDS and lemma not in NEGATIVE_WORDS:
            continue

        previous = lemmas[max(0, index - 3):index]
        negated = any(word in NEGATIONS for word in previous)
        intensified = any(word in INTENSIFIERS for word in previous[-2:])
        weight = 1.5 if intensified else 1.0

        if lemma in POSITIVE_WORDS:
            if negated:
                negative += weight
                negative_hits += 1
            else:
                positive += weight
                positive_hits += 1
        else:
            if negated:
                positive += weight
                positive_hits += 1
            else:
                negative += weight
                negative_hits += 1

    for pattern in POSITIVE_PHRASES:
        if re.search(pattern, original):
            positive += 1.5
            positive_hits += 1

    for pattern in NEGATIVE_PHRASES:
        if re.search(pattern, original):
            negative += 1.5
            negative_hits += 1

    if re.search(r"[❤💖💕💗😍🥰😊😄😁😂🤣]", original):
        positive += 1.0
        positive_hits += 1
    if re.search(r"[😢😭😞😔😡🤬💔]", original):
        negative += 1.0
        negative_hits += 1

    # Восклицание усиливает уже найденную эмоцию, но само по себе
    # не превращает сообщение в позитивное или негативное.
    if "!" in original or "！" in original:
        if positive > negative:
            positive += 0.25
        elif negative > positive:
            negative += 0.25

    score = round(positive - negative, 2)
    if score > 0.25:
        emotion = "positive"
    elif score < -0.25:
        emotion = "negative"
    else:
        emotion = "neutral"

    return {
        "score": score,
        "emotion": emotion,
        "positive_words": positive_hits,
        "negative_words": negative_hits,
    }


# =====================================================
# ПОЛНЫЙ АНАЛИЗ СООБЩЕНИЯ
# =====================================================

def analyze_text(text: str) -> dict:
    """
    Единая точка входа для NLP-движка.
    """

    return {
        "original": text,
        "cleaned": clean_text(text),
        "tokens": tokenize(text),
        "lemmas": lemmatize(text),
        "keywords": extract_keywords(text),
        "sentiment": analyze_sentiment(text),
        "words_analysis": analyze_words(text),
    }
