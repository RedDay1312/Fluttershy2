import asyncio
import inspect
import os
import random
import re
import time
import sys
from collections import OrderedDict

from config import (
    VK_TOKEN,
    ALLOWED_PEER_IDS,
    BOT_NAME,
    MAX_MESSAGE_LENGTH,
    MIN_REPLY_DELAY,
    MAX_REPLY_DELAY,
    DUPLICATE_PROTECTION,
    IGNORE_OWN_MESSAGES,
    ACTIVE_MODE,
    PROACTIVE_MIN_IDLE,
    PROACTIVE_MAX_IDLE,
    PROACTIVE_CHECK_INTERVAL,
    PROACTIVE_DAILY_LIMIT,
)

from core.dialogue import generate_response
from core.actions import handle_action_command, handle_roleplay_action
from core.memory import memory
from core.learning import learn_from_message
from core.context import add_context_message, context_engine
from core.personality import personality_engine
from core.reactions import reaction_engine
from core.chat_log import record as record_chat, recent as recent_chat, clear as clear_chat
from core.proactive import ProactiveEngine
from core.vk_utils import is_own_community_message
from core.console import run_console as run_interactive_console
from core.diagnostics import diagnostics
import traceback


def log(message):
    print(f"[FLUTTERSHY] {message}", flush=True)


def trace(message):
    """Сохраняет диагностическое событие; печатает его только в подробном режиме."""
    diagnostics.log(message)
    enabled = os.getenv("FLUTTERSHY_DEBUG", "").strip().lower()
    if enabled in {"1", "true", "yes", "on"}:
        log(f"[DEBUG] {message}")


def _diagnostic_call(stage, callback, *args, matched=None, **kwargs):
    """Измеряет длительность этапа общей обработки сообщения."""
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
    diagnostics.event(stage, "success" if was_matched else "no_match", {
        "matched": bool(was_matched),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    })
    return result


# OrderedDict сохраняет порядок вставки — вытесняем самые старые ключи,
# а не очищаем всю защиту от дублей разом.
processed_messages = OrderedDict()
MAX_PROCESSED_MESSAGES = 5000
logged_skips = set()

proactive_engine = ProactiveEngine(
    min_idle_minutes=PROACTIVE_MIN_IDLE,
    max_idle_minutes=PROACTIVE_MAX_IDLE,
    daily_limit=PROACTIVE_DAILY_LIMIT,
)


def visible_text(text: str) -> str:
    """Превращает упоминания ВК вида [id1|Имя] в видимое имя."""

    return re.sub(
        r"\[(?:id|club|public)\d+\|([^\]]+)\]",
        r"\1",
        text or "",
    )


def remember_processed(message_key):
    if not DUPLICATE_PROTECTION:
        return False

    if message_key is None:
        return False

    message_key = str(message_key)

    if message_key in processed_messages:
        # Перемещаем в конец как недавно увиденный.
        processed_messages.move_to_end(message_key)
        return True

    processed_messages[message_key] = None

    while len(processed_messages) > MAX_PROCESSED_MESSAGES:
        processed_messages.popitem(last=False)

    return False


def chat_allowed(peer_id: int, user_id: int) -> bool:
    """Проверяет whitelist для всех диалогов, включая личные сообщения."""
    if not ALLOWED_PEER_IDS:
        return True

    return int(peer_id) in ALLOWED_PEER_IDS


def call_compatible(function, values, fallback_args=None):
    aliases = {
        "peer_id": ("peer_id", "chat_id", "conversation_id"),
        "user_id": ("user_id", "uid", "vk_user_id"),
        "username": ("username", "name", "user_name"),
        "role": ("role", "speaker", "message_role"),
        "text": ("text", "content", "message"),
    }

    try:
        signature = inspect.signature(function)
        parameters = signature.parameters
        kwargs = {}

        for key, value in values.items():
            possible_names = aliases.get(key, (key,))

            for name in possible_names:
                if name in parameters:
                    kwargs[name] = value
                    break

        required = [
            parameter
            for parameter in parameters.values()
            if parameter.default is inspect.Parameter.empty
            and parameter.kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
        ]

        if all(parameter.name in kwargs for parameter in required):
            return function(**kwargs)

    except (TypeError, ValueError):
        pass

    if fallback_args is not None:
        return function(*fallback_args)

    return function()


def save_user_message(
    user_id,
    peer_id,
    username,
    text,
    intent="unknown",
    emotion="neutral",
):
    try:
        memory.save_user(user_id, username)
        memory.update_username(user_id, username)
        memory.increment_interactions(user_id)
        memory.save_message(
            user_id,
            "user",
            text,
            peer_id=str(peer_id),
            intent=intent,
            emotion=emotion,
        )
        return True
    except Exception as error:
        log(f"Ошибка сохранения сообщения: {error}")
        return False


def save_bot_message(
    user_id,
    peer_id,
    text,
    intent="unknown",
    emotion="neutral",
):
    try:
        memory.save_message(
            user_id,
            "assistant",
            text,
            peer_id=str(peer_id),
            intent=intent,
            emotion=emotion,
        )
        return True
    except Exception as error:
        log(f"Ошибка сохранения ответа: {error}")
        return False


def learn_from_user_message(text, user_id, username, peer_id=None):
    try:
        result = call_compatible(
            learn_from_message,
            {
                "text": text,
                "user_id": user_id,
                "username": username,
                "peer_id": peer_id,
            },
            fallback_args=[user_id, text, username, peer_id],
        )

        if isinstance(result, list):
            return result

    except Exception as error:
        diagnostics.event("learning", "error", {"error": f"{type(error).__name__}: {error}"})
        log(f"Ошибка обучения: {error}")

    return []


def add_user_context(peer_id, user_id, text, intent="unknown", emotion="neutral"):
    try:
        call_compatible(
            add_context_message,
            {
                "peer_id": peer_id,
                "user_id": user_id,
                "role": "user",
                "text": text,
                "intent": intent,
                "emotion": emotion,
            },
            fallback_args=[peer_id, user_id, "user", text],
        )
        return True
    except Exception as error:
        log(f"Ошибка сохранения контекста: {error}")
        return False


def add_bot_context(peer_id, user_id, text, intent="unknown", emotion="neutral"):
    try:
        call_compatible(
            add_context_message,
            {
                "peer_id": peer_id,
                "user_id": user_id,
                "role": "assistant",
                "text": text,
                "intent": intent,
                "emotion": emotion,
            },
            fallback_args=[peer_id, user_id, "assistant", text],
        )
        return True
    except Exception as error:
        log(f"Ошибка сохранения контекста бота: {error}")
        return False


def save_action_exchange(
    user_id,
    peer_id,
    username,
    user_text,
    bot_text,
    intent="action_command",
):
    """Сохраняет обычную !команду или RP-действие как полноценный ход диалога."""
    record_chat(peer_id, username, user_text)
    save_user_message(
        user_id,
        peer_id,
        username,
        user_text,
        intent=intent,
        emotion="positive",
    )

    try:
        personality_engine.update_from_interaction(
            user_id=user_id,
            text=user_text,
            intent=intent,
            emotion="positive",
        )
    except Exception as error:
        log(f"Ошибка обновления отношений после действия: {error}")

    save_bot_message(
        user_id,
        peer_id,
        bot_text,
        intent=intent,
        emotion="positive",
    )
    record_chat(peer_id, BOT_NAME, bot_text, is_bot=True)
    add_user_context(
        peer_id,
        user_id,
        user_text,
        intent=intent,
        emotion="positive",
    )
    add_bot_context(
        peer_id,
        user_id,
        bot_text,
        intent=intent,
        emotion="positive",
    )


class _ReplyHolder:
    """Обёртка, если ответ-цитату пришлось дочитать через API."""

    def __init__(self, reply):
        self.reply_message = reply


async def fetch_reply_payload(message):
    """Дочитывает цитируемое сообщение через messages.getById.

    Long Poll не всегда присылает reply_message в событии. Тогда без запроса
    бот не видит, что ему ответили. Возвращает dict/объект цитаты или None.
    """

    msg_id = getattr(message, "id", None)
    ctx_api = getattr(message, "ctx_api", None)

    if msg_id is None or ctx_api is None:
        return None

    try:
        response = await ctx_api.messages.get_by_id(message_ids=[msg_id])
    except Exception as error:
        log(f"Не удалось дочитать цитату {msg_id}: {error}")
        return None

    # У словаря getattr(…, "items") вернул бы метод dict.items, поэтому сначала проверяем dict.
    if isinstance(response, dict):
        items = response.get("items")
    else:
        items = getattr(response, "items", None)

    if not items:
        return None

    item = items[0]
    if isinstance(item, dict):
        return item.get("reply_message")
    return getattr(item, "reply_message", None)


# Когда бот последний раз писал в беседе. Цитату своего сообщения дочитываем
# только в таких беседах, иначе это лишний запрос к API на каждое сообщение.
BOT_SPOKE_WINDOW_SECONDS = 900
_bot_spoke_at: dict = {}


def remember_bot_spoke(peer_id) -> None:
    _bot_spoke_at[str(peer_id)] = time.time()


def bot_spoke_recently(peer_id) -> bool:
    last = _bot_spoke_at.get(str(peer_id))
    return last is not None and time.time() - last <= BOT_SPOKE_WINDOW_SECONDS


# Когда бот последний раз отвечал конкретному человеку в беседе.
# Если человек продолжает разговор короткой репликой, это обращение к боту.
THREAD_WINDOW_SECONDS = 120
_last_bot_talk: dict = {}


def remember_bot_talk(peer_id, user_id=None) -> None:
    """Запоминает ответ человеку или общий вопрос, адресованный всей беседе."""
    user_key = "*" if user_id is None else str(user_id)
    _last_bot_talk[(str(peer_id), user_key)] = time.time()


def continues_thread(peer_id, user_id, text) -> bool:
    """Проверяет короткое продолжение личной или общей беседы."""

    now = time.time()
    user_key = (str(peer_id), str(user_id))
    last = _last_bot_talk.get(user_key)

    if last is not None and now - last <= THREAD_WINDOW_SECONDS:
        return len((text or "").split()) <= 12

    # Инициативный вопрос адресован всей группе. Считаем прямым только
    # первый содержательный ответ, чтобы не перехватывать все сообщения чата.
    group_key = (str(peer_id), "*")
    group_last = _last_bot_talk.get(group_key)
    words = len((text or "").split())

    if group_last is None or now - group_last > THREAD_WINDOW_SECONDS:
        return False
    if not 0 < words <= 20:
        return False

    _last_bot_talk.pop(group_key, None)
    return True


def tags_bot(raw_text, bot_group_id) -> bool:
    """True, если в тексте есть тег сообщества бота: [club{id}|подпись]."""

    if not bot_group_id or not raw_text:
        return False

    return bool(re.search(rf"\[club{abs(int(bot_group_id))}\|", raw_text))


def replied_to_bot(message, bot_group_id=None) -> bool:
    """True only when the reply targets this bot's own VK community."""
    reply = getattr(message, "reply_message", None)
    return is_own_community_message(reply, bot_group_id)


def reply_info(message, bot_group_id=None):
    """Сообщение, на которое ответил собеседник: текст и автор."""

    reply = getattr(message, "reply_message", None)

    if not reply:
        return None

    if isinstance(reply, dict):
        text = reply.get("text")
    else:
        text = getattr(reply, "text", None)

    text = (text or "").strip()

    if not text:
        return None

    return {
        "text": text,
        "from_bot": is_own_community_message(reply, bot_group_id),
    }


def consider_message(text, user_id, peer_id, username, private=False, addressed_extra=False, reply_to=None):
    """
    Общая цепочка: реакция, память, обучение, ответ.
    Возвращает (текст ответа или None, decision).
    """

    started_at = time.perf_counter()
    trace_id = diagnostics.begin(text, user_id=user_id, peer_id=peer_id, username=username)
    diagnostics.event("input", "normalized", {"private": bool(private), "direct_address": bool(addressed_extra), "reply_to": bool(reply_to)}, trace_id)

    # Видим всю беседу, а не только свою пару «пользователь—бот».
    _diagnostic_call("chat_log_write", record_chat, peer_id, username, text)
    chat_history = _diagnostic_call(
        "chat_history_load", recent_chat, peer_id, limit=12,
        matched=lambda items: bool(items),
    )
    diagnostics.event("chat_history", "loaded", {"messages": len(chat_history), "reply_to": bool(reply_to)}, trace_id)
    trace(f"контекст: peer={peer_id} сообщений_в_ленте={len(chat_history)} reply_to={bool(reply_to)}")

    decision = _diagnostic_call(
        "reaction_engine",
        reaction_engine.evaluate,
        text=text,
        user_id=user_id,
        peer_id=peer_id,
        is_own_message=False,
        is_direct_message=private or addressed_extra,
        chat_history=chat_history,
        matched=lambda value: bool(value.should_reply),
    )

    diagnostics.event("reaction_engine", "reply" if decision.should_reply else "ignore", {"reason": decision.reason, "intent": decision.intent, "emotion": decision.emotion, "priority": decision.priority, "delay": decision.delay}, trace_id)
    trace(
        f"решение peer={peer_id} user={username!r} "
        f"should={decision.should_reply} reason={decision.reason} "
        f"intent={decision.intent} emotion={decision.emotion} "
        f"addressed_by_reply={addressed_extra}"
    )

    facts = _diagnostic_call(
        "learning",
        learn_from_user_message,
        text,
        user_id,
        username,
        peer_id,
        matched=lambda value: bool(value),
    )
    diagnostics.event("learning", "facts_found" if facts else "no_facts", {"facts_count": len(facts), "categories": sorted({str(item.get("category", "unknown")) for item in facts if isinstance(item, dict)})}, trace_id)
    trace(f"память/обучение: user={user_id} новых_фактов={len(facts)}")

    memory_saved = _diagnostic_call(
        "user_memory_write",
        save_user_message,
        user_id,
        peer_id,
        username,
        text,
        decision.intent,
        decision.emotion,
    )
    diagnostics.event("memory", "saved" if memory_saved else "error", {"intent": decision.intent, "emotion": decision.emotion}, trace_id)

    try:
        _diagnostic_call(
            "personality_update",
            personality_engine.update_from_interaction,
            user_id=user_id,
            text=text,
            intent=decision.intent,
            emotion=decision.emotion,
        )
    except Exception as error:
        diagnostics.event("personality", "error", {"error": f"{type(error).__name__}: {error}"}, trace_id)
        log(f"Ошибка характера: {error}")
    else:
        diagnostics.event("personality", "updated", {"user_id": str(user_id)}, trace_id)

    context_saved = _diagnostic_call(
        "user_context_write",
        add_user_context,
        peer_id,
        user_id,
        text,
        decision.intent,
        decision.emotion,
    )
    diagnostics.event("short_term_context", "saved" if context_saved else "error", {"role": "user"}, trace_id)

    if not decision.should_reply:
        diagnostics.finish(trace_id, "ignored", {"reason": decision.reason})
        return None, decision

    try:
        style = _diagnostic_call(
            "personality_style_load",
            personality_engine.get_response_style,
            user_id,
        )
    except Exception as error:
        style = None
        diagnostics.event("personality_style", "error", {"error": f"{type(error).__name__}: {error}"}, trace_id)
    diagnostics.event("personality_style", "loaded" if style else "default", {"available": bool(style)}, trace_id)

    generation_started = time.perf_counter()
    response = _diagnostic_call(
        "dialogue_generation",
        generate_response,
        text=text,
        user_id=str(user_id),
        username=username,
        peer_id=str(peer_id),
        style=style,
        new_facts=facts,
        reply_to=reply_to,
        chat_history=chat_history,
        interjection_mode=(decision.reason == "group_interjection"),
        matched=lambda value: bool(value and str(value).strip()),
    )

    generation_ms = (time.perf_counter() - generation_started) * 1000
    diagnostics.event("dialogue_engine", "generated" if response and str(response).strip() else "empty", {"duration_ms": round(generation_ms, 2), "interjection_mode": decision.reason == "group_interjection"}, trace_id)
    trace(f"генерация: {generation_ms:.1f} ms; ответ_получен={bool(response and str(response).strip())}")

    if not response or not str(response).strip():
        trace(f"цепочка завершена без ответа за {(time.perf_counter() - started_at):.3f}s")
        diagnostics.finish(trace_id, "empty_response", {"reason": decision.reason})
        return None, decision

    response = str(response).strip()

    if len(response) > MAX_MESSAGE_LENGTH:
        response = response[:MAX_MESSAGE_LENGTH]

    bot_memory_saved = _diagnostic_call(
        "bot_memory_write",
        save_bot_message,
        user_id,
        peer_id,
        response,
        decision.intent,
        decision.emotion,
    )
    diagnostics.event("memory", "bot_reply_saved" if bot_memory_saved else "bot_reply_save_error", {"intent": decision.intent}, trace_id)

    _diagnostic_call("bot_chat_log_write", record_chat, peer_id, BOT_NAME, response, is_bot=True)

    bot_context_saved = _diagnostic_call(
        "bot_context_write",
        add_bot_context,
        peer_id,
        user_id,
        response,
        decision.intent,
        decision.emotion,
    )
    diagnostics.event("short_term_context", "bot_reply_saved" if bot_context_saved else "bot_reply_save_error", {"role": "assistant"}, trace_id)

    diagnostics.event("output", "ready", {"length": len(response), "truncated": len(response) >= MAX_MESSAGE_LENGTH}, trace_id)
    log(f"{BOT_NAME}: {response[:120]}")
    trace(f"цепочка завершена за {(time.perf_counter() - started_at):.3f}s; intent={decision.intent}; reason={decision.reason}")
    diagnostics.finish(trace_id, "response_ready", {"intent": decision.intent, "reason": decision.reason, "response_length": len(response)})

    return response, decision


def get_bot_statistics():
    try:
        latest_trace = diagnostics.latest(1)
        return {
            "reactions": reaction_engine.get_statistics(),
            "personality": personality_engine.get_debug_info(),
            "database": memory.get_statistics(),
            "context": context_engine.get_statistics(),
            "diagnostics": {
                "stored_traces": len(diagnostics.latest(50)),
                "latest_trace_id": latest_trace[0]["id"] if latest_trace else None,
                "latest_result": latest_trace[0]["result"] if latest_trace else None,
                "latest_duration_ms": latest_trace[0]["duration_ms"] if latest_trace else None,
            },
        }
    except Exception as error:
        log(f"Ошибка получения статистики: {error}")
        return {}


def clear_console_chat(peer_id, user_id):
    """Сбрасывает тестовую переписку и краткосрочное состояние, не удаляя факты."""
    peer_key = str(peer_id)
    user_key = str(user_id)
    clear_chat(peer_key)
    memory.clear_history(user_key, peer_id=peer_key)
    context_engine.clear_context(peer_key, user_key)
    reaction_engine.peer_traffic.pop(peer_key, None)
    reaction_engine.peer_last_reply.pop(peer_key, None)
    reaction_engine.peer_event_reply.pop(peer_key, None)
    reaction_engine.peer_interjection_time.pop(peer_key, None)


def run_console():
    """Запускает интерактивный локальный стенд без подключения к VK."""
    return run_interactive_console(
        consider_message=consider_message,
        get_bot_statistics=get_bot_statistics,
        recent_chat=recent_chat,
        clear_chat=clear_console_chat,
        memory=memory,
        bot_name=BOT_NAME,
        max_message_length=MAX_MESSAGE_LENGTH,
        diagnostics=diagnostics,
    )


def token_is_missing(token: str) -> bool:
    token = (token or "").strip()
    return (not token) or token.startswith("YOUR_")


def run_vk():
    token = os.getenv("VK_TOKEN", "").strip() or VK_TOKEN

    if token_is_missing(token):
        raise SystemExit(
            "Не указан токен сообщества.\n"
            "Задай переменную VK_TOKEN или VK_TOKEN в config.py.\n"
            "Проверить характер без ВК: python bot.py --console"
        )

    try:
        from vkbottle.bot import Bot, Message
    except ImportError:
        from vkbottle import Bot, Message

    # Generated VKBottle response models can retain unresolved Pydantic
    # forward references. Rebuild them before the first VK API request.
    from core.vkbottle_compat import rebuild_message_send_response_models

    rebuild_message_send_response_models()

    # VKBottle uses Loguru and emits every empty Long Poll response at DEBUG.
    # Keep warnings/errors, but hide transport and dispatcher internals.
    try:
        from loguru import logger as vk_logger
        vk_logger.remove()
        vk_logger.add(sys.stderr, level="WARNING")
    except ImportError:
        pass

    bot = Bot(token=token)
    username_cache = {}

    # Не полагаемся на bot.group_id до инициализации Long Poll.
    # Надёжный источник в обработчике — ctx_api текущего события:
    # VKBottle предоставляет через него groups.get_by_id() для токена бота.
    bot_group_id = None
    group_id_warning_logged = False

    async def get_bot_group_id(message=None):
        nonlocal bot_group_id, group_id_warning_logged

        if bot_group_id is not None:
            return bot_group_id

        ctx_api = getattr(message, "ctx_api", None) if message is not None else None
        if ctx_api is not None:
            try:
                response = await ctx_api.groups.get_by_id()
                groups = getattr(response, "groups", None)
                if groups is None and isinstance(response, dict):
                    groups = response.get("groups")

                if groups:
                    first_group = groups[0]
                    raw_group_id = (
                        first_group.get("id")
                        if isinstance(first_group, dict)
                        else getattr(first_group, "id", None)
                    )
                    if raw_group_id is not None:
                        bot_group_id = abs(int(raw_group_id))
                        log(f"Определено сообщество Флаттершай: {bot_group_id}")
                        return bot_group_id
            except Exception as error:
                log(f"Не удалось получить ID сообщества через ctx_api: {error}")

        # Резервный источник — атрибут Bot после запуска Long Poll.
        raw_group_id = getattr(bot, "group_id", None)
        try:
            bot_group_id = abs(int(raw_group_id)) if raw_group_id is not None else None
        except (TypeError, ValueError, OverflowError):
            bot_group_id = None

        if bot_group_id is None and not group_id_warning_logged:
            log(
                "Не удалось определить ID сообщества. Ответы на сообщения "
                "Флаттершай пока не будут распознаваться."
            )
            group_id_warning_logged = True

        return bot_group_id

    async def get_username(user_id):
        user_id = int(user_id)

        if user_id in username_cache:
            return username_cache[user_id]

        try:
            users = await bot.api.users.get(user_ids=[user_id])

            if users:
                user = users[0]
                username = f"{user.first_name} {user.last_name}".strip()
                username_cache[user_id] = username
                return username

        except Exception as error:
            log(f"Не удалось получить имя пользователя: {error}")

        username_cache[user_id] = str(user_id)
        return str(user_id)

    @bot.on.message()
    async def handle_message(message: Message):
        try:
            user_id = getattr(message, "from_id", None)
            peer_id = getattr(message, "peer_id", None)
            text = visible_text(getattr(message, "text", "") or "")

            if user_id is None or peer_id is None:
                return

            user_id = int(user_id)
            peer_id = int(peer_id)

            if IGNORE_OWN_MESSAGES and user_id < 0:
                return

            if not chat_allowed(peer_id, user_id):
                if peer_id not in logged_skips:
                    logged_skips.add(peer_id)
                    log(
                        f"Пропускаю беседу {peer_id}: её нет в VK_PEER_IDS. "
                        "Добавь этот id, если бот должен там отвечать."
                    )
                return

            message_key = getattr(message, "conversation_message_id", None)
            message_key = message_key or getattr(message, "id", None)

            if remember_processed(f"{peer_id}:{message_key}"):
                return

            # Учитываем любую активность человека в группе, даже если это
            # стикер, фото или голосовое сообщение без текстовой подписи.
            if proactive_engine.is_group_peer(peer_id):
                proactive_engine.register_activity(peer_id)

            if not text.strip():
                return

            if len(text) > MAX_MESSAGE_LENGTH:
                return

            username = await get_username(user_id)
            private = peer_id == user_id
            has_reply = bool(getattr(message, "reply_message", None))
            reply_source = message

            # В групповом чате дочитываем цитату, если событие её не содержит.
            if not has_reply and not private and bot_spoke_recently(peer_id):
                fetched_reply = await fetch_reply_payload(message)
                if fetched_reply:
                    reply_source = _ReplyHolder(fetched_reply)
                    has_reply = True
                    trace("цитата дочитана через messages.getById")

            raw_text = getattr(message, "text", "") or ""
            has_club_tag = bool(re.search(r"\[club\d+\|", raw_text))

            # ID сообщества нужен и для ответа боту, и для тега вида [club123|Имя].
            bot_group_id = (
                await get_bot_group_id(message)
                if (has_reply or has_club_tag)
                else None
            )
            reply_context = reply_info(reply_source, bot_group_id=bot_group_id)
            is_reply_to_bot = replied_to_bot(reply_source, bot_group_id=bot_group_id)

            # Тег сообщества: @Флаттершай в VK даёт [club{id}|подпись]. Подпись может
            # не совпасть с алиасами, поэтому смотрим на сам ID.
            is_tagged_bot = tags_bot(raw_text, bot_group_id)
            if has_club_tag and bot_group_id is None:
                trace("тег сообщества есть, но ID сообщества не определён")

            in_thread = continues_thread(peer_id, user_id, text)
            addressed_by_message = is_reply_to_bot or is_tagged_bot or in_thread

            trace(
                f"вход peer={peer_id} from={user_id} private={private} "
                f"reply={has_reply} reply_to_bot={is_reply_to_bot} tagged_bot={is_tagged_bot} "
                f"bot_group_id={bot_group_id} text={text[:80]!r}"
            )

            # Сначала обрабатываем !команды. Затем — RP-действия:
            # *погладил* в ответ на реплику Флаттершай тоже считается действием.
            action_response = handle_action_command(text, user_id=str(user_id))
            action_intent = "action_command"

            if action_response is None:
                action_response = handle_roleplay_action(
                    text,
                    user_id=str(user_id),
                    reply_to_bot=bool(reply_context and reply_context["from_bot"]),
                )
                action_intent = "roleplay_action"

            if action_response is not None:
                save_action_exchange(
                    user_id,
                    peer_id,
                    username,
                    text,
                    action_response,
                    intent=action_intent,
                )
                log(f"{BOT_NAME} [{action_intent}]: {action_response[:120]}")
                delay = random.uniform(MIN_REPLY_DELAY, MAX_REPLY_DELAY)
                await asyncio.sleep(delay)
                await message.answer(action_response)
                remember_bot_talk(peer_id, user_id)
                remember_bot_spoke(peer_id)
                return

            # Тяжёлая синхронная цепочка (SQLite, NLP, диалог) — в отдельном
            # потоке, иначе event loop ВК «затупает» на каждом сообщении.
            response, decision = await asyncio.to_thread(
                consider_message,
                text,
                user_id,
                peer_id,
                username,
                private,
                addressed_by_message,
                reply_to=reply_context,
            )

            if not response:
                trace(f"молчит: reason={getattr(decision, 'reason', '?')}")
                return

            trace(f"отправка: reason={getattr(decision, 'reason', '?')} response_length={len(response)}")

            delay = getattr(decision, "delay", 1.2) or 1.2
            delay = max(MIN_REPLY_DELAY, min(MAX_REPLY_DELAY, delay))

            await asyncio.sleep(delay)
            await message.answer(response)
            remember_bot_talk(peer_id, user_id)
            remember_bot_spoke(peer_id)

        except Exception as error:
            log(f"Критическая ошибка обработки сообщения: {type(error).__name__}: {error}")
            if os.getenv("FLUTTERSHY_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}:
                trace(traceback.format_exc())
            diagnostics.finish_current("error", {"error": f"{type(error).__name__}: {error}"})

    async def proactive_loop():
        """Начинает редкие разговоры в группах после длительной тишины."""
        while True:
            await asyncio.sleep(max(15, int(PROACTIVE_CHECK_INTERVAL)))

            if not ACTIVE_MODE:
                continue

            for peer in proactive_engine.tracked_peers():
                try:
                    peer_id = int(peer)

                    if not chat_allowed(peer_id, 0):
                        continue

                    initiative_modifier = personality_engine.get_initiative_modifier()
                    if not proactive_engine.is_due(
                        peer_id,
                        quiet_hours=reaction_engine.is_quiet_hours(),
                        initiative_modifier=initiative_modifier,
                    ):
                        continue

                    history = recent_chat(peer_id, limit=30)
                    if not history:
                        proactive_engine.register_activity(peer_id)
                        continue

                    starter = proactive_engine.build_message(peer_id, history)
                    await bot.api.messages.send(
                        peer_id=peer_id,
                        message=starter,
                        random_id=random.randint(1, 2**31 - 1),
                    )

                    remember_bot_talk(peer_id)
                    remember_bot_spoke(peer_id)
                    proactive_engine.mark_sent(peer_id)
                    record_chat(peer_id, BOT_NAME, starter, is_bot=True)
                    log(f"{BOT_NAME} [сама начала разговор]: {starter[:140]}")

                except Exception as error:
                    log(f"Не удалось начать разговор в беседе {peer}: {error}")
                    # Не повторяем неудачную попытку каждую минуту.
                    proactive_engine.register_activity(peer)

    peers = ", ".join(str(peer) for peer in ALLOWED_PEER_IDS) or "все"
    log(f"Слушаю ВК. Беседы: {peers}. Личные сообщения включены.")

    if ACTIVE_MODE:
        # VKBottle запускает эту корутину внутри своего event loop.
        bot.loop_wrapper.add_task(proactive_loop())
        log(
            "Самостоятельные темы включены: пауза "
            f"{PROACTIVE_MIN_IDLE}–{PROACTIVE_MAX_IDLE} мин., "
            f"лимит {PROACTIVE_DAILY_LIMIT} сообщений в беседе за день."
        )

    bot.run_forever()


def main():
    if "--console" in sys.argv:
        run_console()
        return

    run_vk()


if __name__ == "__main__":
    main()
