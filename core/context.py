
# ============================================================
# FLUTTERSHY — CONTEXT ENGINE
# Conversation Context & Topic Tracking
# ============================================================

import re
import time

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Optional

from core.nlp import (
    clean_text,
    tokenize,
    lemmatize,
    extract_keywords,
)


# ============================================================
# НАСТРОЙКИ
# ============================================================

MAX_CONTEXT_MESSAGES = 30
MAX_CONTEXT_TOPICS = 15
MAX_CONTEXT_AGE = 60 * 60 * 4

SHORT_REPLY_LIMIT = 5

# A short answer must not attach to a stale question from an older exchange.
PENDING_QUESTION_TTL = 3 * 60

FOLLOW_UP_WORDS = {
    "да",
    "нет",
    "ага",
    "неа",
    "конечно",
    "возможно",
    "наверное",
    "точно",
    "пожалуй",
    "хорошо",
    "ладно",
    "почему",
    "зачем",
    "как",
    "какой",
    "какая",
    "какие",
    "что",
    "где",
    "когда",
    "сколько",
    "а",
    "и",
    "но",
    "тоже",
}

STOP_WORDS = {
    "я", "ты", "он", "она", "оно",
    "мы", "вы", "они", "мне", "меня",
    "тебе", "тебя", "его", "её", "ее",
    "это", "этот", "эта", "эти",
    "там", "тут", "здесь", "вот",
    "быть", "есть", "был", "была",
    "будет", "буду", "было",
    "очень", "просто", "вообще",
    "уже", "ещё", "еще", "только",
    "весь", "вся", "все", "всё",
    "мой", "моя", "моё", "мое",
    "твой", "твоя", "твое", "твоё",
    "наш", "ваш",
    "и", "а", "но", "или",
    "в", "на", "с", "со", "по",
    "из", "от", "до", "за", "для",
    "не", "ни", "же", "ли",
}


# ============================================================
# МОДЕЛЬ СООБЩЕНИЯ
# ============================================================

@dataclass
class ContextMessage:

    user_id: str
    peer_id: str
    role: str
    text: str

    timestamp: float = field(
        default_factory=time.time
    )

    intent: str = "unknown"
    emotion: str = "neutral"

    keywords: list[str] = field(
        default_factory=list
    )

    def to_dict(self):

        return {
            "user_id": self.user_id,
            "peer_id": self.peer_id,
            "role": self.role,
            "text": self.text,
            "timestamp": self.timestamp,
            "intent": self.intent,
            "emotion": self.emotion,
            "keywords": self.keywords,
        }


# ============================================================
# МОДЕЛЬ ТЕМЫ
# ============================================================

@dataclass
class ConversationTopic:

    name: str

    keywords: set = field(
        default_factory=set
    )

    mentions: int = 1

    last_mentioned: float = field(
        default_factory=time.time
    )

    importance: float = 1.0

    def update(self, keywords):

        self.keywords.update(keywords)

        self.mentions += 1

        self.last_mentioned = time.time()

        self.importance = min(
            10.0,
            self.importance + 0.3
        )

    def relevance(self):

        age = time.time() - self.last_mentioned

        freshness = max(
            0.0,
            1.0 - age / MAX_CONTEXT_AGE
        )

        return (
            self.importance
            * freshness
            * (1.0 + min(self.mentions, 10) * 0.1)
        )


# ============================================================
# СОСТОЯНИЕ БЕСЕДЫ
# ============================================================

@dataclass
class ConversationState:

    peer_id: str
    user_id: str

    messages: deque = field(
        default_factory=lambda: deque(
            maxlen=MAX_CONTEXT_MESSAGES
        )
    )

    topics: dict = field(
        default_factory=dict
    )

    current_topic: Optional[str] = None

    last_activity: float = field(
        default_factory=time.time
    )

    last_user_message: str = ""

    last_bot_message: str = ""

    pending_question: str = ""

    pending_question_at: float = 0.0

    unanswered_question: bool = False

    turn_count: int = 0


# ============================================================
# ИЗВЛЕЧЕНИЕ ТЕМ
# ============================================================

def extract_topics(text: str) -> list[str]:

    keywords = extract_keywords(text)

    result = []

    for keyword in keywords:

        keyword = keyword.lower().strip()

        if keyword in STOP_WORDS:
            continue

        if len(keyword) < 3:
            continue

        if keyword not in result:
            result.append(keyword)

    return result[:10]


def is_short_reply(text: str) -> bool:

    words = tokenize(text)

    if not words:
        return True

    if len(words) <= SHORT_REPLY_LIMIT:
        return True

    return False


def is_follow_up(text: str) -> bool:

    words = set(
        lemmatize(text)
    )

    return bool(words & FOLLOW_UP_WORDS)


# ============================================================
# ОСНОВНОЙ ДВИЖОК КОНТЕКСТА
# ============================================================

class ContextEngine:

    def __init__(self):

        self.conversations = {}

    # --------------------------------------------------------
    # КЛЮЧ СОСТОЯНИЯ
    # --------------------------------------------------------

    def make_key(
        self,
        peer_id: str,
        user_id: str
    ):

        return (
            str(peer_id),
            str(user_id)
        )

    # --------------------------------------------------------
    # ПОЛУЧЕНИЕ СОСТОЯНИЯ
    # --------------------------------------------------------

    def get_state(
        self,
        peer_id: str,
        user_id: str
    ) -> ConversationState:

        key = self.make_key(
            peer_id,
            user_id
        )

        if key not in self.conversations:

            self.conversations[key] = ConversationState(
                peer_id=str(peer_id),
                user_id=str(user_id)
            )

        return self.conversations[key]

    # --------------------------------------------------------
    # ДОБАВЛЕНИЕ СООБЩЕНИЯ
    # --------------------------------------------------------

    def add_message(
        self,
        peer_id: str,
        user_id: str,
        role: str,
        text: str,
        intent: str = "unknown",
        emotion: str = "neutral"
    ):

        state = self.get_state(
            peer_id,
            user_id
        )

        keywords = extract_topics(text)

        message = ContextMessage(
            user_id=str(user_id),
            peer_id=str(peer_id),
            role=role,
            text=text,
            intent=intent,
            emotion=emotion,
            keywords=keywords,
        )

        state.messages.append(message)

        state.last_activity = time.time()

        state.turn_count += 1

        if role == "user":

            state.last_user_message = text

        elif role == "assistant":

            state.last_bot_message = text

        self.update_topics(
            state,
            keywords
        )

        if role == "assistant":

            self.update_pending_question(
                state,
                text
            )

        return message

    # --------------------------------------------------------
    # ОБНОВЛЕНИЕ ТЕМ
    # --------------------------------------------------------

    def update_topics(
        self,
        state: ConversationState,
        keywords: list[str]
    ):

        if not keywords:
            return

        for keyword in keywords:

            if keyword not in state.topics:

                state.topics[keyword] = ConversationTopic(
                    name=keyword
                )

            else:

                state.topics[keyword].update(
                    [keyword]
                )

        ranked = sorted(
            state.topics.values(),
            key=lambda topic: topic.relevance(),
            reverse=True
        )

        state.topics = {
            topic.name: topic
            for topic in ranked[:MAX_CONTEXT_TOPICS]
        }

        state.current_topic = ranked[0].name

    # --------------------------------------------------------
    # ПОИСК ПОСЛЕДНЕГО ВОПРОСА БОТА
    # --------------------------------------------------------

    def update_pending_question(
        self,
        state: ConversationState,
        text: str
    ):

        if "?" in text or "？" in text:

            state.pending_question = text
            state.pending_question_at = time.time()
            state.unanswered_question = True

        else:

            state.pending_question = ""
            state.pending_question_at = 0.0
            state.unanswered_question = False

    # --------------------------------------------------------
    # ОПРЕДЕЛЕНИЕ СВЯЗИ С ПРЕДЫДУЩИМ СООБЩЕНИЕМ
    # --------------------------------------------------------

    def analyze_relation(
        self,
        peer_id: str,
        user_id: str,
        text: str
    ) -> dict:

        state = self.get_state(
            peer_id,
            user_id
        )

        words = tokenize(text)

        recent_messages = list(
            state.messages
        )

        previous_user_message = next(
            (
                message
                for message in reversed(recent_messages)
                if message.role == "user"
            ),
            None
        )

        previous_bot_message = next(
            (
                message
                for message in reversed(recent_messages)
                if message.role == "assistant"
            ),
            None
        )

        short = is_short_reply(text)

        follow_up = is_follow_up(text)

        question_is_fresh = (
            state.unanswered_question
            and state.pending_question_at > 0
            and time.time() - state.pending_question_at <= PENDING_QUESTION_TTL
        )
        if state.unanswered_question and not question_is_fresh:
            state.pending_question = ""
            state.pending_question_at = 0.0
            state.unanswered_question = False

        related_to_question = question_is_fresh and short

        related_to_previous = (
            previous_user_message is not None
            and short
        )

        return {
            "is_short": short,
            "is_follow_up": follow_up,
            "related_to_question": related_to_question,
            "related_to_previous": related_to_previous,
            "previous_user_message": (
                previous_user_message.text
                if previous_user_message
                else None
            ),
            "previous_bot_message": (
                previous_bot_message.text
                if previous_bot_message
                else None
            ),
            "current_topic": state.current_topic,
            "recent_topics": self.get_recent_topics(
                peer_id,
                user_id
            ),
            "message_words": words,
        }

    # --------------------------------------------------------
    # ПОСЛЕДНИЕ ТЕМЫ
    # --------------------------------------------------------

    def get_recent_topics(
        self,
        peer_id: str,
        user_id: str,
        limit: int = 5
    ) -> list:

        state = self.get_state(
            peer_id,
            user_id
        )

        ranked = sorted(
            state.topics.values(),
            key=lambda topic: topic.relevance(),
            reverse=True
        )

        return [
            {
                "name": topic.name,
                "mentions": topic.mentions,
                "importance": topic.importance,
                "relevance": round(
                    topic.relevance(),
                    3
                )
            }
            for topic in ranked[:limit]
        ]

    # --------------------------------------------------------
    # ПОЛУЧЕНИЕ ИСТОРИИ
    # --------------------------------------------------------

    def get_history(
        self,
        peer_id: str,
        user_id: str,
        limit: int = 15
    ) -> list:

        state = self.get_state(
            peer_id,
            user_id
        )

        messages = list(
            state.messages
        )

        return [
            message.to_dict()
            for message in messages[-limit:]
        ]

    # --------------------------------------------------------
    # ПОЛУЧЕНИЕ ПОЛНОГО КОНТЕКСТА
    # --------------------------------------------------------

    def get_context(
        self,
        peer_id: str,
        user_id: str
    ) -> dict:

        state = self.get_state(
            peer_id,
            user_id
        )

        return {
            "peer_id": state.peer_id,
            "user_id": state.user_id,
            "current_topic": state.current_topic,
            "recent_topics": self.get_recent_topics(
                peer_id,
                user_id
            ),
            "last_user_message": state.last_user_message,
            "last_bot_message": state.last_bot_message,
            "pending_question": (
                state.pending_question
                if (
                    state.unanswered_question
                    and state.pending_question_at > 0
                    and time.time() - state.pending_question_at <= PENDING_QUESTION_TTL
                )
                else ""
            ),
            "unanswered_question": (
                state.unanswered_question
                and state.pending_question_at > 0
                and time.time() - state.pending_question_at <= PENDING_QUESTION_TTL
            ),
            "turn_count": state.turn_count,
            "history": self.get_history(
                peer_id,
                user_id
            ),
        }

    # --------------------------------------------------------
    # СБРОС КОНТЕКСТА
    # --------------------------------------------------------

    def clear_context(
        self,
        peer_id: str,
        user_id: str
    ):

        key = self.make_key(
            peer_id,
            user_id
        )

        self.conversations.pop(
            key,
            None
        )

    # --------------------------------------------------------
    # ОЧИСТКА СТАРОГО КОНТЕКСТА
    # --------------------------------------------------------

    def cleanup(self):

        now = time.time()

        expired = []

        for key, state in self.conversations.items():

            if now - state.last_activity > MAX_CONTEXT_AGE:
                expired.append(key)

        for key in expired:

            del self.conversations[key]

        return len(expired)

    # --------------------------------------------------------
    # СТАТИСТИКА
    # --------------------------------------------------------

    def get_statistics(self):

        total_messages = 0
        total_topics = 0

        for state in self.conversations.values():

            total_messages += len(state.messages)

            total_topics += len(state.topics)

        return {
            "conversations": len(self.conversations),
            "messages": total_messages,
            "topics": total_topics,
        }


# ============================================================
# ГОТОВЫЙ ЭКЗЕМПЛЯР
# ============================================================

context_engine = ContextEngine()


# ============================================================
# УДОБНЫЕ ФУНКЦИИ
# ============================================================

def add_context_message(
    peer_id,
    user_id,
    role,
    text,
    intent="unknown",
    emotion="neutral"
):

    return context_engine.add_message(
        peer_id=peer_id,
        user_id=user_id,
        role=role,
        text=text,
        intent=intent,
        emotion=emotion
    )


def get_conversation_context(
    peer_id,
    user_id
):

    return context_engine.get_context(
        peer_id,
        user_id
    )
