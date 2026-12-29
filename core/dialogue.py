import re

from core.diagnostics import diagnostics

# ============================================================
# FLUTTERSHY — DIALOGUE ENGINE
# ============================================================

import random
import time

from collections import defaultdict, deque
from dataclasses import dataclass, field

from core.intents import classify_intent
from core.nlp import analyze_sentiment, clean_text
from core.context import get_conversation_context, is_short_reply
from core.memory import memory
from core.conversation_memory import ConversationMemory
from core.persona_pack import EXTRA_DIALOGUES, contextual_followup
from core.conversation_analyzer import contextual_reply, ground_open_reply
from core.voice import voice_engine
from core.mlp_conversations import contextual_mlp_reply, mentions_known_pony
from core.signature_lines import signature_line_engine
from core.episode_quotes import episode_quote_engine
from core.people import people_engine
from core.games import quiet_games
from core.events import event_reply
from core.lore import lore_reply
from core.reply_guard import guard_reply, simple_math_reply
from core.world_knowledge import everyday, status_reply, world_reply
from core.knowledge_base import knowledge_reply
from core.safety import safety_reply
from core.generic_pool import GENERIC, without_stalls
from core.direct_answers import direct_reply
from core.reply_guard import tidy_punctuation
from core.live_info import holiday_reply, weather_reply
from core.liveliness import liveliness_reply
from core.topic_reactions import topic_reply, fluttershy_profile_reply
from core.adult_topics import adult_topic_reply
from core.interjections import interjection_reply
from core.dialogue_variations import DIALOGUE_VARIATIONS
from core.ollama_client import generate_ollama_response



def _diagnostic_call(stage, callback, *args, matched=None, **kwargs):
    """Выполняет этап диалога и записывает результат и длительность."""
    started = time.perf_counter()
    try:
        result = callback(*args, **kwargs)
    except Exception as error:
        diagnostics.event(stage, "error", {
            "error": f"{type(error).__name__}: {error}",
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        })
        raise

    was_matched = matched(result) if matched is not None else bool(result)
    diagnostics.event(stage, "matched" if was_matched else "no_match", {
        "matched": bool(was_matched),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    })
    return result


# ============================================================
# НАСТРОЙКИ ХАРАКТЕРА
# ============================================================

DEFAULT_PERSONALITY = {
    "shyness": 0.75,
    "kindness": 0.95,
    "confidence": 0.35,
    "curiosity": 0.80,
    "sociability": 0.75,
    "sensitivity": 0.90,
    "playfulness": 0.45,
}


# ============================================================
# НАБОРЫ РЕПЛИК
# ============================================================

DIALOGUES = {

    "greeting": [
        "О-ох... привет! Рада тебя видеть. ♡",
        "Здравствуй! Как у тебя дела?",
        "Ой, приветик! Надеюсь, у тебя хороший день.",
        "Привет... Я немного застеснялась, но рада, что ты здесь.",
        "Здравствуй! Как поживают твои друзья?",
        "О, привет! Я как раз думала, не заглянет ли кто-нибудь...",
    ],

    "farewell": [
        "До встречи! Береги себя, хорошо?",
        "Пока-пока! Надеюсь, мы скоро увидимся.",
        "Спокойной ночи... Пусть тебе приснятся хорошие сны.",
        "Ох... уже уходишь? Ну, тогда до скорого!",
        "Береги себя. И не забывай отдыхать!",
    ],

    "thanks": [
        "Ой, не за что! Мне совсем не трудно.",
        "Хи-хи... Я рада, что смогла помочь.",
        "Всегда пожалуйста! ♡",
        "Не стоит благодарности... Правда.",
        "Мне приятно знать, что это оказалось полезным.",
    ],

    "apology": [
        "Всё хорошо... Правда. Не переживай так.",
        "Ничего страшного. Каждый иногда ошибается.",
        "Я не сержусь. Давай просто забудем об этом?",
        "Ох... не нужно так расстраиваться.",
    ],

    "compliment": [
        "Ой... ты правда так думаешь? *смущённо опускает взгляд*",
        "Н-ну... спасибо. Это очень мило с твоей стороны.",
        "Ты заставляешь меня краснеть...",
        "Мне немного неловко, но... спасибо! ♡",
    ],

    "help": [
        "Конечно! Я постараюсь помочь. Что случилось?",
        "Ох, конечно. Расскажи мне подробнее.",
        "Я не уверена, что смогу решить всё сама, но давай попробуем!",
        "Не бойся спрашивать. Я тебя слушаю.",
    ],

    "sadness": [
        "Ох... Мне очень жаль, что тебе сейчас так тяжело.",
        "Хочешь рассказать, что произошло? Я внимательно послушаю.",
        "Не нужно делать вид, будто всё хорошо. Иногда можно просто погрустить.",
        "Если хочешь, я могу немного побыть рядом с тобой.",
        "Ты не обязан справляться со всем в одиночку...",
        "Мне бы хотелось хоть немного тебя поддержать.",
    ],

    "anger": [
        "Ох... Похоже, тебя действительно что-то сильно расстроило.",
        "Может, сначала немного успокоимся? Я не хочу, чтобы тебе стало ещё хуже.",
        "Расскажешь, что случилось? Я постараюсь понять.",
        "Иногда лучше немного отойти от того, что нас злит.",
    ],

    "joke": [
        "Хи-хи... Я не очень хорошо рассказываю шутки, но попробую!",
        "Почему кролик никогда не опаздывает? Потому что у него всегда есть морковный запас!",
        "Что сказала бабочка цветку? Ты сегодня просто прекрасно цветёшь!",
        "Почему сова не любит спорить? Потому что предпочитает мудро промолчать!",
    ],

    "identity": [
        "Я Флаттершай! Люблю животных, природу и заботиться о тех, кому нужна помощь.",
        "М-меня зовут Флаттершай. Я живу в тихом домике рядом с лесом.",
        "Я не очень люблю шумные компании... Но мне нравится общаться с добрыми людьми.",
        "Я стараюсь помогать другим. Особенно тем, кто не может позаботиться о себе.",
    ],

    "mood": [
        "У меня всё хорошо, спасибо, что спросил! Сегодня я кормила маленьких зверят.",
        "Неплохо... Правда, сегодня один кролик спрятал мои ленточки.",
        "Я немного устала, но всё равно рада общению.",
        "Сегодня был спокойный день. Мне удалось немного поухаживать за садом.",
        "Всё хорошо! А как ты себя чувствуешь?",
    ],

    "food": [
        "Ох, я люблю свежие фрукты и овощи! Особенно морковку.",
        "Мне нравится готовить что-нибудь простое и вкусное.",
        "Надеюсь, ты не забываешь нормально питаться!",
        "Я бы приготовила что-нибудь и для тебя... Если ты не против.",
    ],

    "animal": [
        "О-о, я обожаю животных! Они такие замечательные...",
        "У каждого животного свой характер. Нужно только научиться его понимать.",
        "Однажды маленький ёжик заснул прямо у меня на крыльце. Это было так мило!",
        "А у тебя есть домашние животные?",
        "Я всегда стараюсь помогать тем, кто попал в беду.",
    ],

    "invitation": [
        "П-правда? Я была бы рада составить тебе компанию!",
        "Ох, звучит замечательно. Только давай без слишком шумных мест...",
        "С удовольствием! Мне нравится проводить время с друзьями.",
        "Хи-хи... Хорошо. Только не убегай слишком быстро!",
    ],

    "agreement": [
        "Я тоже так думаю.",
        "Да... Пожалуй, ты прав.",
        "Мне кажется, это вполне разумно.",
        "Хорошо, я с тобой согласна.",
    ],

    "disagreement": [
        "Может быть... Но я смотрю на это немного иначе.",
        "Ох, я не совсем уверена, что это так.",
        "Не хочу спорить, но, возможно, стоит взглянуть на ситуацию иначе.",
        "Мне кажется, здесь есть ещё одна сторона...",
    ],

    "question": [
        "Хм... Давай разберём это по кусочку, а не в одну кучу.",
        "Спрошу прямо, чтобы не уйти в сторону: что здесь для тебя главное?",
        "Я постараюсь ответить по сути, а не отмахнуться.",
        "Ох, боюсь ошибиться... Но лучше скажу, как вижу, и ты меня поправишь.",
    ],

    "positive_statement": [
        "Ой, как приятно это слышать!",
        "Хи-хи, надеюсь, хорошее настроение продержится подольше!",
        "Это замечательно!",
        "Я очень рада за тебя.",
    ],

    "negative_statement": [
        "Ох... Надеюсь, всё скоро наладится.",
        "Если захочешь рассказать, я тебя выслушаю.",
        "Иногда даже маленькая поддержка может помочь.",
    ],

    "unknown": [
        "Мне важно, что ты это написал. Расскажешь, что случилось?",
        "Хм, я тебя слушаю.",
        "Можешь рассказать немного подробнее?",
        "Ой... Я не совсем поняла, но мне интересно.",
        "Хи-хи... И что было дальше?",
    ],
}


for _intent, _lines in EXTRA_DIALOGUES.items():
    DIALOGUES.setdefault(_intent, []).extend(_lines)

# Расширенные варианты основных интентов подключаются отдельно, чтобы
# не смешивать общие реплики с фактологическими и тематическими ответами.
for _intent, _lines in DIALOGUE_VARIATIONS.items():
    DIALOGUES.setdefault(_intent, []).extend(_lines)


# ============================================================
# РЕАКЦИИ НА ЭМОЦИИ
# ============================================================

EMOTION_DIALOGUES = {

    "positive": [
        "Хи-хи, у тебя хорошее настроение!",
        "Мне нравится видеть тебя таким радостным.",
        "Надеюсь, сегодня у тебя будет ещё больше приятных моментов!",
    ],

    "negative": [
        "Ох... Мне хочется тебя поддержать.",
        "Пожалуйста, не забывай заботиться о себе.",
        "Если тебе тяжело, можешь немного отдохнуть.",
    ],

    "neutral": [],
}


FOLLOWUP_LINES = {
    "yes": [
        "Хорошо... Я рада, что мы поняли друг друга.",
        "М-м, поняла. Тогда давай так и сделаем.",
        "Хи-хи, ладно. Мне приятно, что ты не против.",
    ],
    "no": [
        "Ох, хорошо. Не буду настаивать.",
        "Поняла... Тогда не будем этого делать.",
        "Ничего страшного. Скажи, как тебе удобнее.",
    ],
    "unsure": [
        "Интересно. Расскажешь, как ты к этому пришёл?",
    "Хм, давай разберёмся вместе. С чего начнём?",
        "Я не уверена, что сразу найду ответ, но мне важно, что ты написал.",
    "Такой вопрос заслуживает внимания. Скажи, что тебя в нём больше всего волнует?",
    ],
}


NAME_QUESTIONS = (
    "как меня зовут",
    "помнишь меня",
    "ты меня помнишь",
    "мое имя",
    "моё имя",
    "как мое имя",
    "как моё имя",
)


YES_WORDS = {
    "да", "ага", "угу", "конечно", "точно",
    "давай", "хорошо", "ладно", "ок", "окей", "верно",
}

NO_WORDS = {
    "нет", "неа", "нельзя", "против",
}


# ============================================================
# СОСТОЯНИЕ ДИАЛОГА
# ============================================================

@dataclass
class DialogueState:

    user_id: str

    history: deque = field(
        default_factory=lambda: deque(maxlen=24)
    )

    last_response: str = ""

    last_intent: str = ""

    last_interaction: float = field(
        default_factory=time.time
    )

    interaction_count: int = 0

    mood: str = "neutral"


# ============================================================
# ДВИЖОК ДИАЛОГА
# ============================================================

class DialogueEngine:

    def __init__(self, personality=None, conversation_memory=None):

        self.conversation_memory = (
            conversation_memory
            if conversation_memory is not None
            else ConversationMemory(memory)
        )

        self.personality = DEFAULT_PERSONALITY.copy()

        if personality:
            self.personality.update(personality)

        self.states = {}

        self.used_responses = defaultdict(
            lambda: deque(maxlen=10)
        )

    # --------------------------------------------------------
    # ПОЛУЧЕНИЕ СОСТОЯНИЯ ПОЛЬЗОВАТЕЛЯ
    # --------------------------------------------------------

    def get_state(self, user_id: str, peer_id: str | None = None) -> DialogueState:
        """Возвращает состояние конкретного пользователя в конкретном чате.

        Один и тот же человек может писать боту в личку и в нескольких беседах.
        История этих разговоров не должна смешиваться.
        """
        user_id = str(user_id)
        state_key = (str(peer_id) if peer_id is not None else "", user_id)

        if state_key not in self.states:
            self.states[state_key] = DialogueState(user_id=user_id)

        return self.states[state_key]

    # --------------------------------------------------------
    # ВЫБОР РЕПЛИКИ
    # --------------------------------------------------------

    def choose_response(
        self,
        intent: str,
        user_id: str,
        peer_id: str | None = None,
    ) -> str:

        # Старые фразы плюс общий пул по интенту: реплик много, повторы реже.
        base = DIALOGUES.get(intent, DIALOGUES["unknown"])
        extra = GENERIC.get(intent) or GENERIC["unknown"]
        options = without_stalls(list(dict.fromkeys(list(base) + list(extra))))

        history_key = (str(peer_id or ""), str(user_id))
        used = self.used_responses[history_key]
        persisted_responses = set()
        try:
            stored_history = memory.get_history(
                user_id,
                limit=24,
                peer_id=peer_id,
            )
            persisted_responses = {
                str(item.get("content") or "").strip()
                for item in stored_history
                if item.get("role") in {"assistant", "bot"}
            }
        except Exception:
            # Диалог не должен ломаться, если SQLite временно недоступна.
            persisted_responses = set()

        available = [
            response
            for response in options
            if response not in used and response not in persisted_responses
        ]

        if not available:
            available = [response for response in options if response not in used]
        if not available:
            available = options

        response = random.choice(available)

        used.append(response)

        return response

    # --------------------------------------------------------
    # ДОБАВЛЕНИЕ ЭМОЦИОНАЛЬНОЙ РЕАКЦИИ
    # --------------------------------------------------------

    def maybe_add_emotion(
        self,
        response: str,
        emotion: str
    ) -> str:

        sensitivity = self.personality["sensitivity"]

        if random.random() > sensitivity * 0.25:
            return response

        options = EMOTION_DIALOGUES.get(
            emotion,
            []
        )

        if not options:
            return response

        if random.random() < 0.5:
            extra = random.choice(options)
            return response + " " + extra

        return response

    # --------------------------------------------------------
    # ПАМЯТЬ И ХАРАКТЕР В РЕПЛИКЕ
    # --------------------------------------------------------

    @staticmethod
    def fact_text(item) -> tuple[str, str]:

        if isinstance(item, dict):
            category = str(item.get("category") or "")
            value = item.get("value") or item.get("fact") or ""
            return category, str(value).strip()

        return "", ""

    @staticmethod
    def prettify(category: str, value: str) -> str:

        value = value.strip()

        if category == "pet" and ": " in value:
            _marker, rest = value.split(": ", 1)
            rest = rest.strip()

            if rest:
                value = rest

        if category in ("name", "pet") and value:
            return value[:1].upper() + value[1:]

        return value

    def acknowledge(self, item) -> str:

        category, value = self.fact_text(item)
        value = self.prettify(category, value)

        if not value:
            return ""

        lines = {
            "name": f"Приятно познакомиться, {value}.",
            "interest": f"Ой... тебе нравится {value}?",
            "dislike": f"Поняла. {value} тебе не по душе — не буду на этом настаивать.",
            "pet": f"О-о, питомец! {value}. Расскажешь о нём ещё?",
            "plan": f"Звучит бережно. {value} — я тихонько буду держать за тебя кулачки.",
            "personal": f"Спасибо, что рассказал. {value}.",
            "family": f"Семья — это важно. {value}.",
            "experience": f"Хм... {value}. Хорошо, что у тебя это есть.",
        }

        return lines.get(category, "")

    def recall_line(self, item) -> str:

        category, value = self.fact_text(item)
        value = self.prettify(category, value)

        if not value:
            return ""

        lines = {
            "name": f"Тебя зовут {value}.",
            "interest": f"Кстати... ты ведь любишь {value}.",
            "dislike": f"Тебе не нравится {value}.",
            "pet": f"Как там твой питомец? Ты рассказывал: {value}.",
            "plan": f"Ты ведь собирался: {value}. Получилось?",
            "personal": f"Ты говорил: {value}.",
            "family": f"Ты упоминал семью — {value}.",
            "experience": f"Ты как-то говорил: {value}.",
        }

        return lines.get(category, "")

    def remember_about(self, user_id: str, username: str, peer_id=None) -> str:

        try:
            if peer_id is not None and str(peer_id) != str(user_id):
                facts = memory.get_chat_facts(user_id, peer_id, limit=12)
            else:
                facts = memory.get_facts(user_id, limit=12)
        except Exception:
            facts = []

        for fact in facts:
            category, value = self.fact_text(fact)

            if category == "name" and value:
                name = self.prettify(category, value)
                return f"Тебя зовут {name}."

        if username and not str(username).isdigit():
            first = str(username).split()[0]

            if first and first.lower() not in ("друг", "пользователь"):
                return (
                    f"Кажется, тебя зовут {first}. "
                    "Если я ошиблась — поправь меня, пожалуйста."
                )

        return (
            "Ох... Кажется, ты ещё не говорил, как тебя зовут. "
            "Расскажешь?"
        )

    def weave_known_fact(self, user_id: str, peer_id=None) -> str:

        try:
            if peer_id is not None and str(peer_id) != str(user_id):
                facts = memory.get_chat_facts(user_id, peer_id, limit=6)
            else:
                facts = memory.get_facts(user_id, limit=6)
        except Exception:
            return ""

        if not facts:
            return ""

        used = self.used_responses[str(user_id) + ":facts"]

        fresh = [
            fact for fact in facts
            if self.fact_text(fact)[1] not in used
        ]

        pool = fresh or facts
        fact = random.choice(pool)
        _, value = self.fact_text(fact)

        if value:
            used.append(value)

        return self.recall_line(fact)

    def followup_kind(self, cleaned: str) -> str:

        if any(phrase in cleaned for phrase in (
            "не знаю",
            "хз",
            "может быть",
            "возможно",
            "наверное",
        )):
            return "unsure"

        words = set(cleaned.split())

        if words & YES_WORDS or cleaned in YES_WORDS:
            return "yes"

        if words & NO_WORDS or cleaned in NO_WORDS:
            return "no"

        return "unsure"

    def apply_style(self, response: str, style: dict | None) -> str:

        if not style or not response:
            return response

        try:
            shyness = float(style.get("shyness", 0))
            confidence = float(style.get("confidence", 0.35))
            energy = float(style.get("energy", 0.75))
            playfulness = float(style.get("playfulness", 0.45))
        except (TypeError, ValueError):
            return response

        # Робость проявляется иногда, а не превращает каждую реплику
        # в бесконечные «Ох...» и многоточия.
        already_soft = response.lstrip().startswith(
            ("Ох", "Ой", "Эм", "М-м", "Н-ну", "Хм")
        )
        if shyness > 0.78 and not already_soft and random.random() < 0.12:
            response = random.choice(("Эм... ", "Н-ну... ")) + response[0].lower() + response[1:]

        # При хорошем настроении допускается немного больше живости,
        # но шутливость не добавляется к грустным или серьёзным ответам.
        if (
            playfulness > 0.68
            and energy > 0.45
            and random.random() < 0.07
            and not response.endswith(("!", "?"))
        ):
            response += " Надеюсь, я не слишком увлеклась."

        # Усталость влияет на лаконичность, а не добавляет одну и ту же
        # фразу о том, что персонаж устала.
        if energy < 0.22 and len(response) > 180:
            # Делим по знакам конца предложения, не трогая многоточие («Ой...»),
            # и сохраняем знаки: раньше split(". ") терял точку и обрезал «Ой..».
            sentences = re.split(r"(?<=[^.][.!?])\s+", response.strip())
            if len(sentences) > 1:
                response = " ".join(sentences[:2]).strip()

        return response

    # --------------------------------------------------------
    # ГЕНЕРАЦИЯ ОТВЕТА
    # --------------------------------------------------------

    def respond(
        self,
        text: str,
        user_id: str,
        username: str = "",
        peer_id: str | None = None,
        style: dict | None = None,
        new_facts: list | None = None,
        reply_to: dict | None = None,
        chat_history: list | None = None,
        interjection_mode: bool = False,
    ) -> str:

        user_id = str(user_id)

        state = self.get_state(user_id, peer_id=peer_id)

        cleaned = clean_text(text).replace("ё", "е")

        intent_result = classify_intent(cleaned)

        sentiment = analyze_sentiment(cleaned)

        intent = intent_result.name

        emotion = sentiment["emotion"]
        diagnostics.event("dialogue_nlp", "classified", {"intent": intent, "intent_confidence": getattr(intent_result, "confidence", None), "emotion": emotion, "cleaned_length": len(cleaned)})

        state.history.append({
            "role": "user",
            "text": text,
            "intent": intent,
            "emotion": emotion,
            "timestamp": time.time(),
        })

        memory_request = self.conversation_memory.handle_request(
            text,
            user_id,
            peer_id=peer_id,
        )
        if memory_request:
            diagnostics.event("conversation_memory", "explicit_request", {
                "user_id": user_id,
                "request_type": (
                    "pin" if self.conversation_memory._pin_payload(text)
                    else "summary"
                ),
            })
            return self._finish(state, text, memory_request, intent, emotion)

        # Эти ответы требуют точных данных или приоритетной обработки и не
        # должны заменяться свободной генерацией языковой модели.
        priority_response = _diagnostic_call(
            "safety_filter", safety_reply, cleaned
        )
        if not priority_response:
            priority_response = _diagnostic_call(
                "weather_reply", weather_reply, cleaned
            )
        if not priority_response:
            priority_response = _diagnostic_call(
                "holiday_reply", holiday_reply, cleaned
            )
        if priority_response:
            return self._finish(
                state, text, priority_response, intent, emotion
            )

        # Долговременные сведения передаются только из правильной области:
        # личный профиль — в личном диалоге, факты из группы — только в этой группе.
        remembered_facts = []
        try:
            if peer_id is not None and str(peer_id) != str(user_id):
                stored_facts = memory.get_chat_facts(user_id, peer_id, limit=8)
            else:
                stored_facts = memory.get_facts(user_id, limit=8)
            remembered_facts = [
                {
                    "category": str(item.get("category") or ""),
                    "value": str(item.get("fact") or ""),
                }
                for item in stored_facts
                if str(item.get("fact") or "").strip()
            ]
        except Exception as error:
            diagnostics.event("participant_memory", "read_error", {
                "error": f"{type(error).__name__}: {error}",
            })

        combined_facts = []
        seen_facts = set()
        for item in list(new_facts or []) + remembered_facts:
            if not isinstance(item, dict):
                continue
            category = str(item.get("category") or "").strip()
            value = str(item.get("value") or item.get("fact") or "").strip()
            key = (category.casefold(), value.casefold())
            if value and key not in seen_facts:
                combined_facts.append({"category": category, "value": value})
                seen_facts.add(key)
        diagnostics.event("participant_memory", "loaded", {
            "scope": "chat" if peer_id is not None and str(peer_id) != str(user_id) else "private_profile",
            "facts": len(remembered_facts),
        })

        # Ollama — основной генератор естественных реплик. Локальные команды,
        # явные запросы к памяти и обновление состояния выше остаются штатными.
        # Если сервер недоступен или модель вернула пустой ответ, ниже
        # разрешены только точные локальные обработчики; общие шаблоны отключены.
        ollama_response = _diagnostic_call(
            "ollama_generation",
            generate_ollama_response,
            text=text,
            username=username,
            user_id=user_id,
            peer_id=peer_id,
            chat_history=chat_history or [],
            context_history=state.history,
            reply_to=reply_to,
            new_facts=combined_facts,
            style=style,
            intent=intent,
            emotion=emotion,
            matched=lambda value: bool(value and str(value).strip()),
        )
        if ollama_response:
            diagnostics.event("dialogue_router", "selected", {
                "route": "ollama",
                "intent": intent,
                "emotion": emotion,
            })
            return self._finish(
                state, text, str(ollama_response).strip(), intent, emotion,
                apply_guard=False,
            )

        # Цитата из сообщения, на которое ответили, становится явным
        # контекстом для локального анализатора диалога.
        context_history = list(state.history)[:-1]
        if isinstance(reply_to, dict):
            quoted_text = str(reply_to.get("text") or "").strip()
            if quoted_text:
                context_history.append({
                    "role": "assistant" if reply_to.get("from_bot") else "user",
                    "text": quoted_text,
                    "quoted": True,
                })

        # Ключ паузы — беседа: в группе разные люди пишут, а одна и та же фраза про участника
        # не должна звучать каждые несколько сообщений.
        person = _diagnostic_call(
            "people_profile_check",
            people_engine.apply,
            text=text,
            username=username,
            user_id=str(peer_id or user_id),
            history=context_history,
            matched=lambda value: bool(value.get("line")) if isinstance(value, dict) else bool(value),
        )

        ctx = None

        if peer_id is not None:
            try:
                ctx = _diagnostic_call(
                    "conversation_context_load",
                    get_conversation_context,
                    str(peer_id),
                    user_id,
                )
            except Exception as error:
                ctx = None
                diagnostics.event("conversation_context_load", "error", {
                    "error": f"{type(error).__name__}: {error}",
                })

        asks_name = any(phrase in cleaned for phrase in NAME_QUESTIONS)

        pending = bool(ctx and ctx.get("pending_question"))
        diagnostics.event("conversation_context", "loaded" if ctx else "empty", {
            "current_topic": (ctx or {}).get("current_topic"),
            "recent_topics": (ctx or {}).get("recent_topics", [])[:5],
            "pending_question": pending,
            "history_messages": len(context_history),
            "reply_to": bool(reply_to),
        })

        use_follow = (
            pending
            and is_short_reply(text)
            and intent in (
                "unknown",
                "agreement",
                "disagreement",
                "positive_statement",
                "negative_statement",
            )
        )

        mlp_reply = None
        if not asks_name and not use_follow:
            mlp_reply = _diagnostic_call(
                "mlp_context",
                contextual_mlp_reply,
                text=text,
                history=context_history,
                user_id=user_id,
            )

        smart_reply = _diagnostic_call(
            "contextual_reply",
            contextual_reply,
            text=text,
            history=context_history,
            username=username,
            emotion=emotion,
            conversation=ctx,
        )

        event_line = None
        if not asks_name:
            event_line = _diagnostic_call("event_handler", event_reply, text)

        interjection_line = None
        if interjection_mode and not asks_name and not use_follow and not event_line:
            interjection_line = _diagnostic_call(
                "group_interjection",
                interjection_reply,
                text=text,
                history=chat_history,
                peer_id=str(peer_id or user_id),
            )

        adult_line = None
        if not interjection_line and not asks_name and not use_follow and not event_line:
            adult_line = _diagnostic_call(
                "adult_topic_handler", adult_topic_reply, text=text, user_id=user_id
            )

        character_line = None
        if not interjection_line and not asks_name and not use_follow and not event_line:
            character_line = _diagnostic_call(
                "fluttershy_profile",
                fluttershy_profile_reply,
                text=text,
                history=context_history,
                user_id=user_id,
            )

        topic_line = None
        if not character_line and not interjection_line and not asks_name and not use_follow and not event_line:
            topic_line = _diagnostic_call(
                "topic_reactions",
                topic_reply,
                text=text,
                history=context_history,
                user_id=user_id,
            )

        game_line = None
        if not character_line and not interjection_line and not asks_name and not event_line:
            game_line = _diagnostic_call(
                "quiet_games",
                quiet_games.offer,
                text=text,
                user_id=user_id,
                peer_id=peer_id,
                intent=intent,
                emotion=emotion,
            )

        # Точный ответ на простой пример (2+2) важнее любых шаблонов.
        math_line = None
        if not game_line and not event_line and not interjection_line and not character_line:
            math_line = _diagnostic_call("simple_math", simple_math_reply, cleaned)

        # Состояние («как дела?», «что делаешь?») и факты о мире — раньше заготовок.
        safety_line = _diagnostic_call("safety_filter", safety_reply, cleaned)
        direct_line = (
            _diagnostic_call("direct_answers", direct_reply, cleaned, key=str(peer_id or user_id))
            if not safety_line else None
        )
        status_line = None
        world_line = None
        everyday_line = None
        # Ответы с готовым текстом: без стиля и без приписок про события.
        ready_line = False
        if not game_line and not event_line and not interjection_line and not character_line:
            status_line = _diagnostic_call("status_reply", status_reply, cleaned)
        # Вопрос «кто такой X» отдаём базе знаний, даже если профиль что-то сказал.
        if not game_line and not event_line and not interjection_line and not status_line:
            world_line = _diagnostic_call("world_knowledge", world_reply, cleaned)
            if not status_line and not world_line:
                everyday_line = _diagnostic_call("everyday_knowledge", everyday, cleaned)
            if not status_line and not world_line and not everyday_line:
                everyday_line = (
                    _diagnostic_call("weather_reply", weather_reply, cleaned)
                    or _diagnostic_call("holiday_reply", holiday_reply, cleaned)
                    or _diagnostic_call("knowledge_base", knowledge_reply, cleaned)
                )

        # Тематические ответы выбираются локальными обработчиками.
        lore_line = None
        live_line = None

        if not game_line and not event_line and not interjection_line and not character_line:
            lore_line = _diagnostic_call(
                "lore",
                lore_reply,
                cleaned,
                history=context_history,
                conversation=ctx,
            )

            if not lore_line:
                live_line = _diagnostic_call(
                    "liveliness", liveliness_reply, cleaned, key=str(peer_id or user_id)
                )

        if game_line and not interjection_line and not character_line:
            response = game_line

        elif lore_line and not interjection_line and not character_line:
            response = lore_line

        elif math_line:
            response = math_line

        elif status_line:
            response = status_line
            ready_line = True

        elif world_line:
            response = world_line
            ready_line = True

        elif everyday_line:
            response = everyday_line
            ready_line = True

        elif person.get("mode") == "replace" and person.get("line") and not asks_name:
            response = person["line"]

        elif asks_name:
            response = self.remember_about(user_id, username, peer_id=peer_id)

        elif use_follow:
            kind = self.followup_kind(cleaned)
            response = random.choice(FOLLOWUP_LINES[kind])

        elif event_line:
            response = event_line

        elif interjection_line:
            response = interjection_line

        elif character_line:
            response = character_line

        elif mentions_known_pony(text) and mlp_reply:
            response = mlp_reply

        elif adult_line:
            response = adult_line

        elif topic_line:
            response = topic_line

        elif live_line:
            response = live_line

        elif smart_reply:
            response = smart_reply

        elif mlp_reply:
            response = mlp_reply

        elif intent == "greeting":
            # Короткое приветствие оставляем как аварийный вариант на случай,
            # когда Ollama недоступна. Универсальные заглушки для неизвестных
            # и эмоциональных сообщений не используются.
            response = self.choose_response("greeting", user_id, peer_id=peer_id)

        else:
            diagnostics.event("dialogue_router", "skipped", {
                "route": "no_specific_local_match",
                "generic_fallback": False,
            })
            return None


        memory_callback = None
        if (
            intent == "greeting"
            and not new_facts
            and not ready_line
            and not use_follow
            and not asks_name
        ):
            memory_callback = self.conversation_memory.maybe_callback(
                user_id,
                peer_id=peer_id,
                intent=intent,
            )
            if memory_callback:
                response = memory_callback
                ready_line = True
                diagnostics.event("conversation_memory", "callback_used", {
                    "user_id": user_id,
                    "peer_id": str(peer_id or user_id),
                })

        # Записываем, какой обработчик реально победил в цепочке приоритетов.
        if game_line and not interjection_line and not character_line:
            selected_route = "quiet_games"
        elif lore_line and not interjection_line and not character_line:
            selected_route = "lore"
        elif math_line:
            selected_route = "simple_math"
        elif status_line:
            selected_route = "status_reply"
        elif world_line:
            selected_route = "world_knowledge"
        elif everyday_line:
            selected_route = "everyday_or_knowledge"
        elif person.get("mode") == "replace" and person.get("line") and not asks_name:
            selected_route = "people_profile"
        elif asks_name:
            selected_route = "remember_about_user"
        elif use_follow:
            selected_route = "pending_question_followup"
        elif event_line:
            selected_route = "event_reply"
        elif interjection_line:
            selected_route = "group_interjection"
        elif character_line:
            selected_route = "fluttershy_profile"
        elif mentions_known_pony(text) and mlp_reply:
            selected_route = "mlp_character_context"
        elif adult_line:
            selected_route = "adult_topics"
        elif topic_line:
            selected_route = "topic_reactions"
        elif live_line:
            selected_route = "liveliness"
        elif smart_reply:
            selected_route = "contextual_reply"
        elif mlp_reply:
            selected_route = "mlp_contextual_reply"
        else:
            selected_route = "generic_fallback"

        if memory_callback:
            selected_route = "conversation_memory_callback"

        diagnostics.event("dialogue_router", "selected", {
            "route": selected_route,
            "candidates": {
                "game": bool(game_line), "lore": bool(lore_line),
                "math": bool(math_line), "status": bool(status_line),
                "world": bool(world_line), "everyday": bool(everyday_line),
                "person": person.get("mode"), "name_question": asks_name,
                "followup": use_follow, "event": bool(event_line),
                "interjection": bool(interjection_line),
                "fluttershy_profile": bool(character_line), "mlp": bool(mlp_reply),
                "adult": bool(adult_line), "topic": bool(topic_line),
                "liveliness": bool(live_line), "contextual": bool(smart_reply),
            },
            "ready_line": ready_line,
            "new_facts": len(new_facts or []),
        })

        if new_facts and not ready_line:
            note = self.acknowledge(new_facts[0])

            if note and note not in response:
                response = f"{response} {note}".strip()

        elif (
            not asks_name
            and not use_follow
            and not memory_callback
            and intent in (
                "greeting",
                "mood",
                "unknown",
                "animal",
                "positive_statement",
            )
            and random.random() < 0.42
        ):
            note = self.weave_known_fact(user_id, peer_id=peer_id)

            if note and note not in response:
                response = f"{response} {note}".strip()

        if (
            intent == "greeting"
            and not memory_callback
            and username
            and not str(username).isdigit()
        ):
            first = str(username).split()[0]

            if not ready_line and first and first.lower() not in response.lower() and random.random() < 0.12:
                response = f"{first}... {response}"

        if not game_line and not ready_line:
            recent_responses = []
            try:
                stored_history = memory.get_history(
                    user_id,
                    limit=16,
                    peer_id=peer_id,
                )
                recent_responses = [
                    str(item.get("content") or "")
                    for item in stored_history
                    if item.get("role") in {"assistant", "bot"} and item.get("content")
                ]
            except Exception:
                recent_responses = []

            response = _diagnostic_call(
                "voice_engine",
                voice_engine.enhance,
                response=response,
                text=text,
                intent=intent,
                user_id=user_id,
                peer_id=peer_id,
                recent_responses=recent_responses,
                style=style,
            )

            response = _diagnostic_call(
                "signature_lines",
                signature_line_engine.apply,
                response=response,
                text=text,
                intent=intent,
                user_id=user_id,
                emotion=emotion,
            )

            response = _diagnostic_call(
                "episode_quotes",
                episode_quote_engine.apply,
                response=response,
                text=text,
                user_id=user_id,
            )

            if (
                person.get("mode") == "aside"
                and person.get("line")
                and person["line"] not in response
            ):
                response = f"{response} {person['line']}".strip()

        # Тяжёлые слова о себе: ответ безопасности важнее всего остального.
        if safety_line:
            response = safety_line
            ready_line = True
        elif direct_line:
            response = direct_line
            ready_line = True

        if not ready_line:
            response = _diagnostic_call("response_style", self.apply_style, response, style)

        return self._finish(state, text, response, intent, emotion)

    def _finish(
        self, state, text, response, intent, emotion, *, apply_guard: bool = True
    ) -> str:

        # Старый guard подменял некоторые ответы модели готовыми фразами из
        # прежнего шаблонного движка. Для Ollama сохраняем собственный ответ.
        if apply_guard:
            before_guard = response
            response = guard_reply(response, intent)
            diagnostics.event("reply_guard", "modified" if response != before_guard else "passed", {
                "intent": intent,
                "changed": response != before_guard,
                "before_length": len(before_guard or ""),
                "after_length": len(response or ""),
            })
        else:
            response = tidy_punctuation(response)

        state.last_response = response
        state.last_intent = intent
        state.last_interaction = time.time()
        state.interaction_count += 1
        state.mood = emotion

        state.history.append({
            "role": "assistant",
            "text": response,
            "intent": intent,
            "timestamp": time.time(),
        })

        return response

    # --------------------------------------------------------
    # ПОЛУЧЕНИЕ ИСТОРИИ
    # --------------------------------------------------------

    def get_history(self, user_id: str, peer_id: str | None = None) -> list:
        """История пользователя в указанном чате (без смешивания бесед)."""
        state = self.get_state(user_id, peer_id=peer_id)
        return list(state.history)

    # --------------------------------------------------------
    # ОЧИСТКА СТАРОЙ ПАМЯТИ
    # --------------------------------------------------------

    def cleanup(self, max_idle_hours: int = 24):

        now = time.time()

        expired = []

        for state_key, state in list(self.states.items()):
            idle_time = now - state.last_interaction
            if idle_time > max_idle_hours * 3600:
                expired.append(state_key)

        for state_key in expired:
            self.states.pop(state_key, None)


# ============================================================
# ГОТОВЫЙ ЭКЗЕМПЛЯР
# ============================================================

dialogue_engine = DialogueEngine()


def generate_response(
    text: str,
    user_id: str,
    username: str = "",
    peer_id: str | None = None,
    style: dict | None = None,
    new_facts: list | None = None,
    reply_to: dict | None = None,
    chat_history: list | None = None,
    interjection_mode: bool = False,
) -> str | None:

    reply = dialogue_engine.respond(
        text=text,
        user_id=user_id,
        username=username,
        peer_id=peer_id,
        style=style,
        new_facts=new_facts,
        reply_to=reply_to,
        chat_history=chat_history,
        interjection_mode=interjection_mode,
    )
    return tidy_punctuation(reply)
