
# ============================================================
# FLUTTERSHY — LEARNING ENGINE
# Fact Extraction & Conversation Learning
# ============================================================

import re
import time

from dataclasses import dataclass
from typing import Optional

from core.nlp import (
    clean_text,
    lemmatize,
    tokenize,
)


# ============================================================
# МОДЕЛЬ ИЗВЛЕЧЁННОГО ФАКТА
# ============================================================

@dataclass
class LearnedFact:

    category: str
    value: str
    importance: int = 1
    confidence: float = 0.5
    source: str = ""
    created_at: float = 0.0

    def to_dict(self):

        return {
            "category": self.category,
            "value": self.value,
            "importance": self.importance,
            "confidence": self.confidence,
            "source": self.source,
            "created_at": self.created_at,
        }


# ============================================================
# СЛОВАРИ
# ============================================================

INTEREST_MARKERS = [
    "люблю",
    "обожаю",
    "увлекаюсь",
    "интересуюсь",
    "нравится",
    "мне нравится",
    "моё хобби",
    "мое хобби",
    "занимаюсь",
    "фанатею",
]

DISLIKE_MARKERS = [
    "ненавижу",
    "не люблю",
    "терпеть не могу",
    "мне не нравится",
    "раздражает",
    "бесит",
]

EXPERIENCE_MARKERS = [
    "играю",
    "смотрю",
    "читаю",
    "рисую",
    "занимаюсь",
    "изучаю",
    "работаю",
    "учу",
]

PERSONAL_MARKERS = [
    "я живу",
    "я работаю",
    "я учусь",
    "я учусь в",
    "мне лет",
    "мой возраст",
    "я родился",
    "я родилась",
    "я из",
]

FAMILY_MARKERS = [
    "мой брат",
    "моя сестра",
    "моя мама",
    "мой папа",
    "мои родители",
    "моя семья",
]

ANIMAL_MARKERS = [
    "у меня есть кот",
    "у меня есть кошка",
    "у меня есть собака",
    "у меня есть питомец",
    "мой кот",
    "моя кошка",
    "моя собака",
    "мой питомец",
]

PLAN_MARKERS = [
    "планирую",
    "собираюсь",
    "хочу попробовать",
    "завтра буду",
    "скоро начну",
    "на выходных хочу",
    "в будущем хочу",
]

NAME_MARKERS = [
    "меня зовут",
    "моё имя",
    "мое имя",
    "зови меня",
]


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def contains_any(text: str, phrases: list[str]) -> bool:

    normalized = clean_text(text)

    for phrase in phrases:

        if phrase in normalized:
            return True

    return False


def find_marker(
    text: str,
    markers: list[str]
) -> Optional[str]:

    normalized = clean_text(text)

    for marker in sorted(markers, key=len, reverse=True):

        if marker in normalized:
            return marker

    return None


def marker_is_negated(text: str, marker: str) -> bool:
    """Return True when an apparent positive marker is preceded by a negation."""
    normalized = clean_text(text)
    index = normalized.find(marker)
    if index < 0:
        return False

    prefix = normalized[:index].rstrip()
    return bool(re.search(
        r"\b(?:не(?:\s+(?:очень|особо|слишком))?|никогда\s+не|совсем\s+не|больше\s+не)\s*$",
        prefix,
    ))


def extract_after_marker(
    text: str,
    marker: str
) -> str:

    normalized = clean_text(text)

    index = normalized.find(marker)

    if index == -1:
        return ""

    result = normalized[index + len(marker):]

    result = re.split(
        r"[.!?,;:\n]",
        result,
        maxsplit=1
    )[0]

    result = result.strip(" \t-—:;,.!?")

    return result


def looks_like_joke(text: str) -> bool:

    markers = [
        "ахах",
        "хаха",
        "лол",
        "шучу",
        "это шутка",
        "прикол",
        "мем",
        "сарказм",
    ]

    return contains_any(text, markers)


def is_too_vague(value: str) -> bool:

    if not value:
        return True

    words = tokenize(value)

    if len(words) == 0:
        return True

    if len(words) > 12:
        return True

    vague = {
        "это",
        "то",
        "так",
        "что",
        "ничего",
        "всё",
        "все",
        "что то",
        "что-то",
        "всякое",
        "разное",
    }

    return value.strip().lower() in vague


def estimate_importance(
    category: str,
    value: str
) -> int:

    importance = {
        "interest": 3,
        "dislike": 3,
        "preference": 3,
        "personal": 4,
        "family": 4,
        "pet": 4,
        "experience": 2,
        "plan": 2,
    }.get(category, 1)

    if len(tokenize(value)) >= 3:
        importance += 1

    return min(5, importance)


# ============================================================
# ОСНОВНОЙ ДВИЖОК ОБУЧЕНИЯ
# ============================================================

class LearningEngine:

    def __init__(self, memory):

        self.memory = memory

        self.processed_messages = 0
        self.learned_facts = 0
        self.rejected_messages = 0

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ УВЛЕЧЕНИЙ
    # --------------------------------------------------------

    def extract_interests(self, text: str):

        marker = find_marker(
            text,
            INTEREST_MARKERS
        )

        if not marker or marker_is_negated(text, marker):
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="interest",
                value=value,
                importance=estimate_importance(
                    "interest",
                    value
                ),
                confidence=0.85,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ НЕПРИЯЗНИ
    # --------------------------------------------------------

    def extract_dislikes(self, text: str):

        marker = find_marker(
            text,
            DISLIKE_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="dislike",
                value=value,
                importance=3,
                confidence=0.85,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ ЛИЧНЫХ ДАННЫХ
    # --------------------------------------------------------

    def extract_personal(self, text: str):

        marker = find_marker(
            text,
            PERSONAL_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="personal",
                value=value,
                importance=4,
                confidence=0.75,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ СВЕДЕНИЙ О СЕМЬЕ
    # --------------------------------------------------------

    def extract_family(self, text: str):

        marker = find_marker(
            text,
            FAMILY_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="family",
                value=f"{marker}: {value}",
                importance=4,
                confidence=0.75,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ ИНФОРМАЦИИ О ПИТОМЦАХ
    # --------------------------------------------------------

    def extract_pets(self, text: str):

        marker = find_marker(
            text,
            ANIMAL_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="pet",
                value=f"{marker}: {value}",
                importance=4,
                confidence=0.9,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ ОПЫТА
    # --------------------------------------------------------

    def extract_experience(self, text: str):

        marker = find_marker(
            text,
            EXPERIENCE_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="experience",
                value=value,
                importance=2,
                confidence=0.7,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ИЗВЛЕЧЕНИЕ ПЛАНОВ
    # --------------------------------------------------------

    def extract_plans(self, text: str):

        marker = find_marker(
            text,
            PLAN_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="plan",
                value=value,
                importance=2,
                confidence=0.8,
                source=text,
                created_at=time.time(),
            )
        ]

    def extract_name(self, text: str):

        marker = find_marker(
            text,
            NAME_MARKERS
        )

        if not marker:
            return []

        value = extract_after_marker(
            text,
            marker
        )

        if is_too_vague(value):
            return []

        return [
            LearnedFact(
                category="name",
                value=value,
                importance=5,
                confidence=0.95,
                source=text,
                created_at=time.time(),
            )
        ]

    # --------------------------------------------------------
    # ПОЛНЫЙ АНАЛИЗ СООБЩЕНИЯ
    # --------------------------------------------------------

    def extract_facts(self, text: str):

        if not text or not text.strip():
            return []

        if looks_like_joke(text):
            self.rejected_messages += 1
            return []

        extractors = [
            self.extract_name,
            self.extract_pets,
            self.extract_dislikes,
            self.extract_interests,
            self.extract_personal,
            self.extract_family,
            self.extract_experience,
            self.extract_plans,
        ]

        facts = []

        for extractor in extractors:

            try:
                facts.extend(
                    extractor(text)
                )

            except Exception:
                continue

        # Удаляем повторяющиеся факты.
        unique = {}

        for fact in facts:

            key = (
                fact.category,
                fact.value.lower()
            )

            unique[key] = fact

        return list(unique.values())

    # --------------------------------------------------------
    # СОХРАНЕНИЕ ЗНАНИЙ
    # --------------------------------------------------------

    def learn(
        self,
        user_id: str,
        text: str,
        username: str = "",
        peer_id: str | None = None,
    ):

        self.processed_messages += 1

        if not text or len(text.strip()) < 4:
            self.rejected_messages += 1
            return []

        self.memory.save_user(
            user_id,
            username
        )

        facts = self.extract_facts(text)

        saved = []

        for fact in facts:

            try:

                if peer_id is not None and str(peer_id) != str(user_id):
                    self.memory.add_chat_fact(
                        user_id=user_id,
                        peer_id=peer_id,
                        category=fact.category,
                        fact=fact.value,
                        importance=fact.importance,
                    )
                else:
                    self.memory.add_fact(
                        user_id=user_id,
                        category=fact.category,
                        fact=fact.value,
                        importance=fact.importance,
                    )

                saved.append(
                    fact.to_dict()
                )

                self.learned_facts += 1

            except Exception:
                continue

        return saved

    # --------------------------------------------------------
    # ОБУЧЕНИЕ НА СОБЫТИЯХ
    # --------------------------------------------------------

    def learn_event(
        self,
        user_id: str,
        description: str,
        importance: int = 2
    ):

        if not description:
            return False

        self.memory.add_event(
            user_id=user_id,
            description=description,
            importance=importance,
        )

        return True

    # --------------------------------------------------------
    # СТАТИСТИКА
    # --------------------------------------------------------

    def get_statistics(self):

        return {
            "processed_messages": self.processed_messages,
            "learned_facts": self.learned_facts,
            "rejected_messages": self.rejected_messages,
        }


# ============================================================
# ГОТОВЫЙ ЭКЗЕМПЛЯР
# ============================================================

try:
    from core.memory import memory

    learning_engine = LearningEngine(memory)

except ImportError:
    learning_engine = None


# ============================================================
# УДОБНАЯ ФУНКЦИЯ
# ============================================================

def learn_from_message(
    user_id: str,
    text: str,
    username: str = "",
    peer_id: str | None = None,
):

    if learning_engine is None:
        return []

    return learning_engine.learn(
        user_id=user_id,
        text=text,
        username=username,
        peer_id=peer_id,
    )
