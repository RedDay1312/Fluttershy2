
import random
import re
import time

from collections import defaultdict, deque
from dataclasses import dataclass

from core.diagnostics import diagnostics

from config import (
    BOT_NAME,
    BOT_ALIASES,
    QUIET_HOURS,
    PERSONALITY,
    PASSIVE_REPLY_CHANCE,
)

from core.intents import classify_intent
from core.nlp import analyze_sentiment
from core.events import GROUP_CHANCES, GROUP_GAP, classify_event
from core.interjections import InterjectionEngine, has_interjection_opportunity

# Мат сам по себе не является поводом для реплики. Если в сообщении нет
# содержательного текста, бот не вмешивается в общий чат только из-за ругани.
_PROFANITY_RE = re.compile(
    r"\b(?:бля(?:дь|ть|ха)|бляд\w*|пизд\w*|хуй\w*|ху[еяию]\w*|"
    r"еба?\w*|ёба?\w*|заеб\w*|охуе\w*|нахуй|нахер|сука\w*|"
    r"мудак\w*|гандон\w*|говн\w*|дерьм\w*|сран\w*|мраз\w*)\b",
    re.IGNORECASE,
)
_PROFANITY_FILLER = {"ну", "да", "нет", "вот", "это", "просто", "же", "блин", "капец", "пипец"}


def is_profanity_only(text: str) -> bool:
    without_profanity = _PROFANITY_RE.sub(" ", str(text or "").casefold())
    remaining = re.findall(r"[а-яёa-z0-9]+", without_profanity)
    meaningful = [word for word in remaining if word not in _PROFANITY_FILLER]
    return not meaningful



@dataclass
class ReactionDecision:
    should_reply: bool
    reason: str
    intent: str = "unknown"
    emotion: str = "neutral"
    priority: float = 0.0
    delay: float = 0.0


class ReactionEngine:
    """
    Определяет, когда Флаттершай должна реагировать
    на сообщения других участников.

    Не отправляет сообщения самостоятельно.
    Не использует таймеры для начала разговоров.
    """

    def __init__(self):
        self.aliases = [
            BOT_NAME.lower(),
            *[alias.lower() for alias in BOT_ALIASES]
        ]

        self.last_reactions = {}

        self.last_message_time = 0
        self.message_count = 0
        self.peer_traffic = defaultdict(lambda: deque(maxlen=80))
        self.peer_last_reply = {}
        self.peer_event_reply = {}
        self.peer_interjection_time = {}

        self.personality = PERSONALITY

    # ==========================================
    # ПОДГОТОВКА ТЕКСТА
    # ==========================================

    @staticmethod
    def normalize(text):
        text = str(text or "").lower()
        text = text.replace("ё", "е")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    # ==========================================
    # ПРОВЕРКА ОБРАЩЕНИЯ
    # ==========================================

    def is_addressed(self, text):
        normalized = self.normalize(text)

        for alias in self.aliases:
            if not alias:
                continue

            pattern = (
                r"(?<!\w)"
                + re.escape(alias)
                + r"(?!\w)"
            )

            if re.search(pattern, normalized):
                return True

        return False

    # ==========================================
    # ПРОВЕРКА ВОПРОСА
    # ==========================================

    @staticmethod
    def is_question(text):
        text = text.strip()

        if "?" in text:
            return True

        question_words = (
            "кто",
            "что",
            "где",
            "когда",
            "почему",
            "зачем",
            "как",
            "какой",
            "какая",
            "какие",
            "сколько",
            "чей",
            "чья",
            "чье"
        )

        first_word = text.lower().split(" ")[0] if text else ""

        return first_word in question_words

    # ==========================================
    # ОПРЕДЕЛЕНИЕ НАМЕРЕНИЯ
    # ==========================================

    def detect_intent(self, text):
        started = time.perf_counter()
        try:
            result = classify_intent(text)

            intent = getattr(result, "name", None)

            if intent is None:
                intent = getattr(result, "intent", "unknown")

            if hasattr(intent, "value"):
                intent = intent.value

            if not isinstance(intent, str):
                intent = str(intent)

            confidence = getattr(result, "confidence", 0.0)

            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                confidence = 0.0

            diagnostics.event("reaction_intent_classifier", "classified", {
                "intent": intent.lower(),
                "confidence": confidence,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            return intent.lower(), confidence

        except Exception as error:
            diagnostics.event("reaction_intent_classifier", "error", {
                "error": f"{type(error).__name__}: {error}",
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            print(f"[REACTIONS] Ошибка определения намерения: {error}")
            return "unknown", 0.0

    # ==========================================
    # ОПРЕДЕЛЕНИЕ ЭМОЦИЙ
    # ==========================================

    def detect_emotion(self, text):
        started = time.perf_counter()
        try:
            result = analyze_sentiment(text)

            if isinstance(result, dict):
                emotion = (
                    result.get("label")
                    or result.get("sentiment")
                    or result.get("emotion")
                    or "neutral"
                )

            elif isinstance(result, str):
                emotion = result

            else:
                emotion = getattr(
                    result,
                    "label",
                    "neutral"
                )

            emotion = str(emotion).lower()

            if emotion in ("positive", "pos", "позитивная"):
                normalized_emotion = "positive"
            elif emotion in ("negative", "neg", "негативная"):
                normalized_emotion = "negative"
            else:
                normalized_emotion = "neutral"

            diagnostics.event("reaction_emotion_classifier", "classified", {
                "emotion": normalized_emotion,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            return normalized_emotion

        except Exception as error:
            diagnostics.event("reaction_emotion_classifier", "error", {
                "error": f"{type(error).__name__}: {error}",
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            print(f"[REACTIONS] Ошибка анализа эмоций: {error}")
            return "neutral"

    # ==========================================
    # ТИХИЕ ЧАСЫ
    # ==========================================

    @staticmethod
    def is_quiet_hours():
        try:
            start, end = QUIET_HOURS
            current_hour = time.localtime().tm_hour

            if start < end:
                return start <= current_hour < end

            return current_hour >= start or current_hour < end

        except Exception:
            return False

    # ==========================================
    # ЗАЩИТА ОТ ПОВТОРНЫХ ОТВЕТОВ
    # ==========================================

    # ==========================================
    # АНАЛИЗ СООБЩЕНИЯ
    # ==========================================

    def evaluate(
        self,
        text,
        user_id,
        peer_id,
        is_own_message=False,
        is_direct_message=False,
        chat_history=None,
    ):
        """
        Принимает новое сообщение и решает,
        нужно ли Флаттершай на него отвечать.

        is_own_message:
            Сообщение отправлено самим ботом.

        is_direct_message:
            Личное сообщение боту или прямое обращение.
        """

        text = str(text or "").strip()

        if not text:
            return ReactionDecision(
                False,
                "empty_message"
            )

        if is_own_message:
            return ReactionDecision(
                False,
                "own_message"
            )

        if len(text) > 10000:
            return ReactionDecision(
                False,
                "message_too_long"
            )

        normalized = self.normalize(text)

        # Определяем, обращаются ли к Флаттершай
        addressed = (
            self.is_addressed(normalized)
            or is_direct_message
        )

        if not addressed and is_profanity_only(text):
            diagnostics.event("reaction_rule", "ignored", {"rule": "profanity_only"})
            return ReactionDecision(False, "profanity_only")

        # Определяем намерение и эмоцию
        intent, confidence = self.detect_intent(text)
        emotion = self.detect_emotion(text)
        diagnostics.event("reaction_analysis", "classified", {
            "intent": intent,
            "intent_confidence": confidence,
            "emotion": emotion,
            "addressed_by_name": self.is_addressed(normalized),
            "direct_message": bool(is_direct_message),
        })

        now = time.time()

        self.last_message_time = now
        self.message_count += 1
        traffic = self.peer_traffic[peer_id]
        traffic.append(now)
        while traffic and now - traffic[0] > 40:
            traffic.popleft()
        # Много сообщений за полминуты — она в толпе, а не в диалоге.
        crowded = len(traffic) >= 8
        diagnostics.event("chat_activity", "crowded" if crowded else "normal", {
            "messages_in_40_seconds": len(traffic),
            "quiet_hours": self.is_quiet_hours(),
        })

        # Личные сообщения обрабатываются отдельно: они всегда адресованы боту.
        # Проверяем их до общего флага addressed, иначе ветка private_message
        # недостижима, поскольку is_direct_message уже включён в addressed.
        if is_direct_message:
            diagnostics.event("reaction_rule", "matched", {"rule": "private_message"})
            return ReactionDecision(
                True,
                "private_message",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0),
            )

        # Прямое упоминание в групповой беседе имеет высший приоритет.
        if addressed:
            self.peer_last_reply[peer_id] = now
            diagnostics.event("reaction_rule", "matched", {"rule": "direct_address"})
            return ReactionDecision(
                True,
                "direct_address",
                intent,
                emotion,
                priority=1.0,
                delay=random.uniform(1.0, 2.0),
            )

        event = classify_event(text)
        event_chance = GROUP_CHANCES.get(event or "")
        if event_chance:
            quiet_gap = GROUP_GAP.get(event, 40)
            since_event = now - self.peer_event_reply.get(peer_id, 0)
            diagnostics.event("sharp_event_check", "eligible" if since_event >= quiet_gap else "cooldown", {
                "event": event,
                "chance_room": event_chance[0],
                "chance_busy": event_chance[1],
                "seconds_since_last_event_reply": round(since_event, 2),
                "cooldown_seconds": quiet_gap,
            })
            if since_event >= quiet_gap:
                room, busy = event_chance
                chance = busy if crowded else room
                if self.is_quiet_hours():
                    chance *= 0.35
                event_roll = random.random()
                diagnostics.event("sharp_event_roll", "triggered" if event_roll < chance else "not_triggered", {
                    "event": event,
                    "chance": round(chance, 4),
                    "roll": round(event_roll, 4),
                })
                if event_roll < chance:
                    self.peer_event_reply[peer_id] = now
                    self.peer_last_reply[peer_id] = now
                    return ReactionDecision(
                        True,
                        "sharp_event",
                        intent,
                        emotion,
                        priority=chance,
                        delay=random.uniform(1.2, 2.8),
                    )

        # После своей реплики она молчит, пока её снова не позовут.
        since_reply = now - self.peer_last_reply.get(peer_id, 0)
        if since_reply < (50 if crowded else 25):
            diagnostics.event("reaction_rule", "blocked", {
                "rule": "peer_just_spoke",
                "seconds_since_reply": round(since_reply, 2),
                "required_seconds": 50 if crowded else 25,
            })
            return ReactionDecision(
                False,
                "peer_just_spoke",
                intent,
                emotion
            )

        # Отдельный повод для содержательного вклинивания в разговор
        # нескольких участников: поправка, полезная деталь или помощь в споре.
        # Это не общий шанс на болтовню — нужен конкретный распознанный повод.
        if (
            has_interjection_opportunity(text)
            and InterjectionEngine.is_active_discussion(chat_history, text)
        ):
            since_interjection = now - self.peer_interjection_time.get(peer_id, 0)
            diagnostics.event("interjection_check", "eligible" if since_interjection >= 180 else "cooldown", {
                "opportunity_detected": True,
                "active_discussion": True,
                "seconds_since_last": round(since_interjection, 2),
                "cooldown_seconds": 180,
            })
            if since_interjection >= 180:
                interjection_chance = 0.36 if not crowded else 0.18
                if self.is_quiet_hours():
                    interjection_chance *= 0.35
                interjection_roll = random.random()
                diagnostics.event("interjection_roll", "triggered" if interjection_roll < interjection_chance else "not_triggered", {
                    "chance": round(interjection_chance, 4),
                    "roll": round(interjection_roll, 4),
                })

                if interjection_roll < interjection_chance:
                    self.peer_interjection_time[peer_id] = now
                    self.peer_last_reply[peer_id] = now
                    return ReactionDecision(
                        True,
                        "group_interjection",
                        intent,
                        emotion,
                        priority=interjection_chance,
                        delay=random.uniform(1.8, 3.2),
                    )

        # В тихие часы вмешиваемся реже.
        # В толпе базовая вероятность маленькая: участник, а не ведущий.
        quiet_multiplier = 0.35 if self.is_quiet_hours() else 1.0
        # В обычном темпе Флаттершай заметнее участвует в разговоре,
        # но в быстром потоке сообщений всё ещё не перебивает людей.
        passive_chance = max(0.0, min(1.0, float(PASSIVE_REPLY_CHANCE)))
        # Сохраняем отдельный штраф за быстрый поток сообщений в беседе.
        chance = passive_chance * (0.30 if crowded else 1.0) * quiet_multiplier

        # Характер влияет на желание общаться
        sociability = self.personality.get(
            "sociability",
            0.75
        )

        shyness = self.personality.get(
            "shyness",
            0.75
        )

        chance *= 0.75 + sociability * 0.5
        chance *= 1.1 - shyness * 0.35

        # Интересные для Флаттершай темы
        interesting_intents = {
            "animal": 2.2,
            "sadness": 2.4,
            "help": 2.0,
            "question": 0.65,
            "joke": 0.65,
            "invitation": 0.9,
            "greeting": 0.55,
            "unknown": 0.7,
            "agreement": 0.55,
            "positive_statement": 0.65,
            "gaming": 0.95,
            "anime": 0.9,
            "music": 0.85,
            "creative": 0.9,
            "technology": 0.9,
            "work_study": 0.9,
            "weather": 0.8,
            "travel": 0.85,
            "internet": 0.8,
            "boredom": 1.15,
            "hypothetical": 1.0,
            "equestria": 1.1,
            "adult_topic": 1.0,
        }

        chance *= interesting_intents.get(intent, 0.55)

        # Чувствительность к чужим переживаниям
        if emotion == "negative":
            chance *= 1.35

        elif emotion == "positive":
            chance *= 0.85

        # Чужой вопрос в общей беседе почти никогда не к ней.
        if self.is_question(text):
            chance *= 0.6

        # Уверенность классификатора
        if confidence < 0.25:
            chance *= 0.8

        chance = max(0.0, min(0.16 if crowded else 0.28, chance))

        # Случайное решение
        passive_roll = random.random()
        diagnostics.event("passive_reaction", "triggered" if passive_roll < chance else "not_triggered", {
            "final_chance": round(chance, 4),
            "roll": round(passive_roll, 4),
            "intent": intent,
            "emotion": emotion,
            "crowded": crowded,
            "question": self.is_question(text),
            "classifier_confidence": round(confidence, 4),
        })
        if passive_roll < chance:
            self.peer_last_reply[peer_id] = now

            return ReactionDecision(
                True,
                "interesting_message",
                intent,
                emotion,
                priority=chance,
                delay=random.uniform(1.5, 3.5)
            )

        return ReactionDecision(
            False,
            "no_reason_to_intervene",
            intent,
            emotion,
            priority=chance
        )

    # ==========================================
    # СТАТИСТИКА
    # ==========================================

    def get_statistics(self):
        return {
            "messages_seen": self.message_count,
            "active_cooldowns": 0,
            "last_message_time": self.last_message_time
        }


# ==========================================
# ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР
# ==========================================

reaction_engine = ReactionEngine()


def evaluate_message(
    text,
    user_id,
    peer_id,
    is_own_message=False,
    is_direct_message=False,
    chat_history=None,
):
    return reaction_engine.evaluate(
        text=text,
        user_id=user_id,
        peer_id=peer_id,
        is_own_message=is_own_message,
        is_direct_message=is_direct_message,
        chat_history=chat_history,
    )
