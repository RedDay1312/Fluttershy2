
# ============================================================
# FLUTTERSHY — INTENT RECOGNITION ENGINE
# ============================================================

from dataclasses import dataclass, field
from functools import lru_cache

from core.nlp import (
    clean_text,
    lemmatize,
    tokenize,
    analyze_sentiment,
)


# ============================================================
# РЕЗУЛЬТАТ РАСПОЗНАВАНИЯ
# ============================================================

@dataclass
class IntentResult:
    name: str
    confidence: float
    matched_patterns: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)

    def is_intent(self, name: str) -> bool:
        return self.name == name

    def __bool__(self):
        return self.name != "unknown"


# ============================================================
# ШАБЛОНЫ НАМЕРЕНИЙ
# ============================================================

INTENTS = {

    "greeting": {
        "weight": 1.0,
        "patterns": [
            "привет",
            "здравствуй",
            "здравствуйте",
            "доброе утро",
            "добрый день",
            "добрый вечер",
            "хай",
            "хелло",
            "ку",
            "приветик",
            "всем привет",
            "здорово",
            "салют",
        ],
    },

    "farewell": {
        "weight": 1.0,
        "patterns": [
            "пока",
            "до свидания",
            "до встречи",
            "спокойной ночи",
            "доброй ночи",
            "я пошёл",
            "я пошла",
            "увидимся",
            "до завтра",
            "всем пока",
        ],
    },

    "thanks": {
        "weight": 1.0,
        "patterns": [
            "спасибо",
            "благодарю",
            "очень благодарен",
            "очень благодарна",
            "спасибочки",
            "ты помог",
            "ты помогла",
            "большое спасибо",
        ],
    },

    "apology": {
        "weight": 1.0,
        "patterns": [
            "извини",
            "извините",
            "прости",
            "простите",
            "прошу прощения",
            "мне жаль",
            "виноват",
            "виновата",
        ],
    },

    "compliment": {
        "weight": 0.9,
        "patterns": [
            "ты милая",
            "ты красивая",
            "ты добрая",
            "ты замечательная",
            "ты прекрасная",
            "ты хорошая",
            "какая ты милая",
            "люблю тебя",
            "обожаю тебя",
        ],
    },

    "help": {
        "weight": 1.0,
        "patterns": [
            "помоги",
            "помогите",
            "нужна помощь",
            "можешь помочь",
            "поможешь мне",
            "выручай",
            "подскажи",
            "подскажите",
            "объясни",
            "объясните",
            "не понимаю",
            "как сделать",
        ],
    },

    "sadness": {
        "weight": 0.9,
        "patterns": [
            "мне грустно",
            "мне плохо",
            "я грущу",
            "я расстроен",
            "я расстроена",
            "мне одиноко",
            "мне тоскливо",
            "я устал",
            "я устала",
            "нет настроения",
            "хочется плакать",
            "всё надоело",
        ],
    },

    "anger": {
        "weight": 0.9,
        "patterns": [
            "я злюсь",
            "меня бесит",
            "меня раздражает",
            "я ненавижу",
            "это бесит",
            "отстань",
            "заткнись",
            "достал",
            "достала",
            "я в ярости",
        ],
    },

    "joke": {
        "weight": 0.85,
        "patterns": [
            "расскажи шутку",
            "расскажи анекдот",
            "пошути",
            "давай шутку",
            "скажи что нибудь смешное",
            "хочу посмеяться",
        ],
    },

    "identity": {
        "weight": 0.95,
        "patterns": [
            "кто ты",
            "как тебя зовут",
            "ты кто",
            "ты бот",
            "ты настоящая",
            "расскажи о себе",
            "что ты умеешь",
            "ты флаттершай",
        ],
    },

    "mood": {
        "weight": 0.85,
        "patterns": [
            "как дела",
            "как настроение",
            "как ты",
            "как поживаешь",
            "что нового",
            "как проходит день",
        ],
    },

    "food": {
        "weight": 0.8,
        "patterns": [
            "хочу есть",
            "я голоден",
            "я голодна",
            "что приготовить",
            "любишь еду",
            "любишь яблоки",
            "любишь морковку",
            "что будешь кушать",
        ],
    },

    "animal": {
        "weight": 0.9,
        "patterns": [
            "люблю животных",
            "какие животные",
            "милые животные",
            "котёнок",
            "котик",
            "щенок",
            "собачка",
            "птичка",
            "кролик",
            "кот",
            "кошка",
            "собака",
            "птица",
            "животное",
            "животные",
            "зверята",
            "ёжик",
            "ежик",
            "бабочка",
            "зверушки",
            "питомец",
        ],
    },

    "invitation": {
        "weight": 0.85,
        "patterns": [
            "пойдём гулять",
            "пойдем гулять",
            "пойдём со мной",
            "пойдем со мной",
            "давай поиграем",
            "хочешь поиграть",
            "составишь компанию",
            "пойдём вместе",
        ],
    },

    "agreement": {
        "weight": 0.7,
        "patterns": [
            "согласен",
            "согласна",
            "ты прав",
            "ты права",
            "именно",
            "верно",
            "да точно",
            "полностью согласен",
        ],
    },

    "disagreement": {
        "weight": 0.75,
        "patterns": [
            "не согласен",
            "не согласна",
            "ты не прав",
            "ты не права",
            "это неправда",
            "не думаю",
            "совсем нет",
            "я против",
        ],
    },

    "gaming": {
        "weight": 0.9,
        "patterns": [
            "играю в", "видеоигра", "компьютерная игра", "компьютерные игры",
            "майнкрафт", "minecraft", "террария", "terraria", "роблокс",
            "roblox", "дота", "dota", "кс 2", "cs2", "гта", "gta",
            "стим", "steam", "прохожу игру", "прошёл игру", "прошла игру",
        ],
    },

    "anime": {
        "weight": 0.9,
        "patterns": [
            "аниме", "манга", "манхва", "ранобэ", "опенинг", "эндинг",
            "сёнэн", "сейнен", "анимационный сериал", "смотрю аниме",
        ],
    },

    "music": {
        "weight": 0.85,
        "patterns": [
            "музыка", "песня", "трек", "альбом", "саундтрек",
            "мелодия", "плейлист", "слушаю музыку", "люблю слушать",
        ],
    },

    "creative": {
        "weight": 0.85,
        "patterns": [
            "рисую", "рисунок", "арт", "иллюстрация", "монтаж",
            "анимация", "видеомонтаж", "дизайн", "творческий проект",
            "рендер", "обрабатываю видео",
        ],
    },

    "technology": {
        "weight": 0.85,
        "patterns": [
            "компьютер", "ноутбук", "программирование", "пишу код",
            "робот", "технологии", "видеокарта", "процессор",
            "нейросеть", "искусственный интеллект", "собираю пк",
        ],
    },

    "work_study": {
        "weight": 0.9,
        "patterns": [
            "на работе", "на смене", "после смены", "смена", "тяжёлая смена", "тяжелая смена", "учёба", "учеба",
            "университет", "универ", "экзамен", "зачёт", "зачет",
            "домашнее задание", "на уроке", "начальник", "коллеги",
        ],
    },

    "weather": {
        "weight": 0.8,
        "patterns": [
            "сегодня дождь", "идёт дождь", "идет дождь", "снегопад",
            "гроза", "сильный ветер", "жаркая погода", "холодно на улице",
            "мороз", "радуга", "туман",
        ],
    },

    "travel": {
        "weight": 0.85,
        "patterns": [
            "путешествие", "поездка", "отпуск", "переезжаю",
            "побывал в", "ездил в", "летал в", "новый город",
        ],
    },

    "internet": {
        "weight": 0.8,
        "patterns": [
            "интернет", "социальные сети", "твиттер", "телеграм",
            "вконтакте", "мем", "форум", "пост в сети",
        ],
    },

    "boredom": {
        "weight": 0.9,
        "patterns": [
            "мне скучно", "нечего делать", "заняться нечем",
            "убить время", "скучаю от безделья",
        ],
    },

    "hypothetical": {
        "weight": 0.85,
        "patterns": [
            "что если", "а что если", "представь себе",
            "представим что", "допустим что", "если бы",
        ],
    },

    "adult_topic": {
        "weight": 1.0,
        "patterns": [
            "пошлая шутка", "пошлый анекдот", "двусмысленная шутка",
            "сальная шутка", "ниже пояса", "флирт", "флиртую",
            "подкат", "подкаты", "заигрывает", "соблазнять", "пофлиртуем", "пофлиртовал",
            "сексуальный", "сексуальная", "секс", "интим", "интимный",
            "эротика", "эротический", "эротическая", "эротическое", "порно", "нюдсы", "18+",
        ],
    },

    "equestria": {
        "weight": 0.95,
        "patterns": [
            "эквестрия", "эквестрии", "понивилль", "понивилл",
            "кантерлот", "вечнодикий лес", "кристальная империя",
            "элементы гармонии", "знак отличия", "чудо-молнии",
            "школа дружбы", "чейнджлинги", "гиппогрифы",
        ],
    },

    "question": {
        "weight": 0.65,
        "patterns": [
            "почему",
            "зачем",
            "когда",
            "где",
            "кто",
            "что",
            "как",
            "сколько",
            "какой",
            "какая",
            "какие",
            "можно ли",
        ],
    },
}


# ============================================================
# ПОДГОТОВКА ШАБЛОНОВ
# ============================================================

@lru_cache(maxsize=5000)
def prepare_pattern(pattern: str) -> tuple[str, ...]:
    return tuple(lemmatize(pattern))


PREPARED_INTENTS = {}

for intent_name, config in INTENTS.items():

    PREPARED_INTENTS[intent_name] = [
        {
            "original": pattern,
            "lemmas": prepare_pattern(pattern),
        }
        for pattern in config["patterns"]
    ]


# ============================================================
# ПОИСК СОВПАДЕНИЙ
# ============================================================

def contains_sequence(
    words: list[str],
    sequence: tuple[str, ...]
) -> bool:

    if not sequence or len(sequence) > len(words):
        return False

    size = len(sequence)

    for index in range(len(words) - size + 1):

        if tuple(words[index:index + size]) == sequence:
            return True

    return False


def is_message_start(
    words: list[str],
    sequence: tuple[str, ...]
) -> bool:

    if not sequence or len(sequence) > len(words):
        return False

    return tuple(words[:len(sequence)]) == sequence


# ============================================================
# ОПРЕДЕЛЕНИЕ НАМЕРЕНИЙ
# ============================================================

class IntentClassifier:

    def __init__(self):
        self.intents = PREPARED_INTENTS

    def classify(self, text: str) -> IntentResult:

        if not text or not text.strip():
            return IntentResult(
                name="unknown",
                confidence=0.0
            )

        cleaned = clean_text(text)
        words = lemmatize(cleaned)
        tokens = tokenize(cleaned)

        if not words:
            return IntentResult(
                name="unknown",
                confidence=0.0
            )

        scores = {}
        matched = {}

        for intent_name, patterns in self.intents.items():

            score = 0.0
            matches = []

            for pattern in patterns:

                sequence = pattern["lemmas"]

                if not sequence:
                    continue

                found = contains_sequence(words, sequence)

                if not found:
                    continue

                matches.append(pattern["original"])

                # Приветствия и прощания важнее,
                # если находятся в начале сообщения.
                if intent_name in ("greeting", "farewell"):

                    if is_message_start(words, sequence):
                        score += 1.5
                    else:
                        score += 0.35

                elif len(sequence) >= 3:
                    score += 1.0

                elif len(sequence) == 2:
                    score += 0.8

                else:
                    score += 0.55

            if matches:

                score *= INTENTS[intent_name]["weight"]

                scores[intent_name] = score
                matched[intent_name] = matches

        # Знак вопроса и вопросительное слово не должны
        # перебивать уже узнанное намерение: «как дела?»,
        # «как тебя зовут?».
        specific = any(
            score >= 0.5
            for name, score in scores.items()
            if name != "question"
        )

        if ("?" in text or "？" in text) and not specific:

            scores["question"] = scores.get("question", 0) + 0.8
            matched.setdefault("question", []).append("?")

        question_words = {
            "почему", "зачем", "когда", "где",
            "кто", "что", "как", "сколько",
            "какой", "какая", "какие"
        }

        if not specific and words and words[0] in question_words:

            scores["question"] = scores.get("question", 0) + 0.5
            matched.setdefault("question", []).append(words[0])

        if not scores:

            sentiment = analyze_sentiment(cleaned)

            if sentiment["emotion"] == "negative":
                return IntentResult(
                    name="negative_statement",
                    confidence=0.45,
                    keywords=tokens
                )

            if sentiment["emotion"] == "positive":
                return IntentResult(
                    name="positive_statement",
                    confidence=0.45,
                    keywords=tokens
                )

            return IntentResult(
                name="unknown",
                confidence=0.0,
                keywords=tokens
            )

        # Выбираем наиболее сильное намерение.
        sorted_scores = sorted(
            scores.items(),
            key=lambda item: item[1],
            reverse=True
        )

        best_name, best_score = sorted_scores[0]

        # Преобразуем внутренний балл в диапазон 0–1.
        confidence = min(0.99, best_score / 2.0)

        return IntentResult(
            name=best_name,
            confidence=round(confidence, 3),
            matched_patterns=matched.get(best_name, []),
            scores=scores,
            keywords=tokens
        )


# ============================================================
# ГОТОВЫЙ ЭКЗЕМПЛЯР
# ============================================================

classifier = IntentClassifier()


def classify_intent(text: str) -> IntentResult:
    """
    Удобная функция для остальных модулей.
    """

    return classifier.classify(text)
