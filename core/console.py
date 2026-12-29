"""Интерактивная консоль для ручной проверки Fluttershy-bot без VK API."""

import json
import os
from datetime import datetime


def _print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def _print_history(items):
    if not items:
        print("История пуста.")
        return

    for item in items:
        timestamp = item.get("timestamp")
        clock = datetime.fromtimestamp(timestamp).strftime("%H:%M:%S") if timestamp else "--:--:--"
        name = item.get("name") or item.get("role") or "?"
        content = item.get("text") or item.get("content") or ""
        marker = "BOT" if item.get("is_bot") or item.get("role") == "assistant" else "USER"
        print(f"[{clock}] [{marker}] {name}: {content}")


def run_console(consider_message, get_bot_statistics, recent_chat, clear_chat,
                memory, bot_name, max_message_length, diagnostics=None):
    """Запускает локальный интерактивный стенд. Никаких запросов к VK не делает."""
    state = {
        "user_id": "console",
        "peer_id": "console",
        "username": "друг",
        "mode": "private",
        "addressed": False,
        "reply_to": None,
    }

    print(f"\n{'=' * 62}")
    print(f" {bot_name} — ИНТЕРАКТИВНАЯ КОНСОЛЬ")
    print(f"{'=' * 62}")
    print("Локальный режим: сообщения обрабатываются движком, но не отправляются в VK.")
    print("Введите /help для списка команд. Обычный текст отправляется в диалог.\n")

    def show_state():
        print(
            f"Режим: {state['mode']} | user_id: {state['user_id']} | "
            f"peer_id: {state['peer_id']} | имя: {state['username']} | "
            f"прямое обращение: {'да' if state['addressed'] else 'нет'}"
        )

    def help_text():
        print("""
КОМАНДЫ КОНСОЛИ
  /help                 показать эту справку
  /stats                статистика движка и SQLite
  /lasttrace [N]        подробный разбор последних N сообщений
  /history [N]          последние N сообщений общей ленты чата
  /dbhistory [N]        история сообщений из SQLite
  /memory               сводка памяти текущего пользователя
  /debug on|off         включить/выключить подробную трассировку
  /mode private|group   переключить режим лички/общей беседы
  /address on|off       считать сообщения прямым обращением к боту
  /reply ТЕКСТ          следующий ввод будет ответом на реплику Флаттершай
  /user ID              задать тестовый VK user_id
  /peer ID              задать тестовый peer_id
  /name ИМЯ             задать отображаемое имя собеседника
  /whoami               показать текущие параметры теста
  /clear                очистить историю текущего тестового диалога
  /quit                 выйти

Примеры:
  /mode group
  /user 12345
  /peer 2000000003
  /name Александр
  /address off
  Почему Рэйнбоу Дэш так любит соревнования?
  /reply Ты говорила, что любишь животных.
  А каких именно?
""".strip())

    while True:
        try:
            raw = input(f"[{state['mode']}] > ")
        except (EOFError, KeyboardInterrupt):
            print("\nВыход из консоли.")
            return

        raw = raw.strip()
        if not raw:
            continue

        command, _, argument = raw.partition(" ")
        command = command.lower()
        argument = argument.strip()

        if command in {"/quit", "/exit", "выход"}:
            print("Консоль завершена.")
            return

        if command == "/help":
            help_text()
            continue

        if command == "/whoami":
            show_state()
            continue

        if command in {"/lasttrace", "/trace"}:
            if diagnostics is None:
                print("Диагностика не подключена.")
                continue
            try:
                limit = int(argument) if argument else 1
                if not 1 <= limit <= 20:
                    raise ValueError
            except ValueError:
                print("Количество трассировок должно быть от 1 до 20.")
                continue
            traces = diagnostics.latest(limit)
            if not traces:
                print("Пока нет обработанных сообщений.")
                continue
            for item in traces:
                started = datetime.fromtimestamp(item["started_at"]).strftime("%H:%M:%S")
                duration = f'{item["duration_ms"]:.2f} ms' if item["duration_ms"] is not None else "в процессе"
                print(f'\n=== TRACE #{item["id"]} | {started} | {duration} | результат: {item["result"] or "в процессе"} ===')
                print(f'Пользователь: {item["username"]} ({item["user_id"]}) | peer: {item["peer_id"]} | длина входа: {item["input_length"]}')
                for event in item["events"]:
                    clock = datetime.fromtimestamp(event["time"]).strftime("%H:%M:%S.%f")[:-3]
                    details = json.dumps(event["details"], ensure_ascii=False, default=str)
                    print(f'[{clock}] {event["stage"]} -> {event["status"]} | {details}')
            continue

        if command == "/stats":
            try:
                _print_json(get_bot_statistics())
            except Exception as error:
                print(f"[CONSOLE ERROR] Не удалось получить статистику: {type(error).__name__}: {error}")
            continue

        if command == "/debug":
            value = argument.lower()
            if value not in {"on", "off", "1", "0", "true", "false"}:
                print("Использование: /debug on или /debug off")
            else:
                enabled = value in {"on", "1", "true"}
                os.environ["FLUTTERSHY_DEBUG"] = "1" if enabled else "0"
                print(f"Подробная трассировка: {'ВКЛЮЧЕНА' if enabled else 'ВЫКЛЮЧЕНА'}")
            continue

        if command == "/mode":
            value = argument.lower()
            if value not in {"private", "group"}:
                print("Использование: /mode private|group")
            else:
                state["mode"] = value
                print(f"Режим переключён: {value}")
                show_state()
            continue

        if command == "/address":
            value = argument.lower()
            if value not in {"on", "off"}:
                print("Использование: /address on|off")
            else:
                state["addressed"] = value == "on"
                print(f"Прямое обращение: {'да' if state['addressed'] else 'нет'}")
            continue

        if command in {"/user", "/peer"}:
            try:
                identifier = int(argument)
                if identifier <= 0:
                    raise ValueError
            except ValueError:
                print(f"Укажите положительный числовой ID: {command} 12345")
                continue
            key = "user_id" if command == "/user" else "peer_id"
            state[key] = str(identifier)
            print(f"{key} = {identifier}")
            continue

        if command == "/name":
            if not argument:
                print("Использование: /name Имя собеседника")
            else:
                state["username"] = argument[:80]
                print(f"Имя собеседника: {state['username']}")
            continue

        if command == "/reply":
            if not argument:
                print("Использование: /reply Текст сообщения Флаттершай")
            else:
                state["reply_to"] = {"text": argument, "from_bot": True}
                print("Следующее сообщение будет обработано как ответ на Флаттершай.")
            continue

        if command in {"/history", "/dbhistory"}:
            try:
                limit = int(argument) if argument else 12
                if not 1 <= limit <= 100:
                    raise ValueError
            except ValueError:
                print("Количество должно быть от 1 до 100.")
                continue
            try:
                if command == "/history":
                    items = recent_chat(state["peer_id"], limit=limit)
                else:
                    items = memory.get_history(state["user_id"], limit=limit, peer_id=state["peer_id"])
                _print_history(items)
            except Exception as error:
                print(f"[CONSOLE ERROR] История недоступна: {type(error).__name__}: {error}")
            continue

        if command == "/memory":
            try:
                summary = memory.get_user_summary(state["user_id"])
                _print_json(summary or {"user": None, "message": "Для этого ID пока нет сохранённой памяти."})
            except Exception as error:
                print(f"[CONSOLE ERROR] Память недоступна: {type(error).__name__}: {error}")
            continue

        if command == "/clear":
            try:
                clear_chat(state["peer_id"], state["user_id"])
                state["reply_to"] = None
                print("История и краткосрочный контекст очищены. Долгосрочные факты и настройки пользователя сохранены.")
            except Exception as error:
                print(f"[CONSOLE ERROR] Не удалось очистить историю: {type(error).__name__}: {error}")
            continue

        if command == "/say":
            raw = argument
            if not raw:
                print("Использование: /say ТЕКСТ")
                continue
        elif raw.startswith("/"):
            print(f"Неизвестная команда: {command}. Введите /help.")
            continue

        if len(raw) > max_message_length:
            print(f"Сообщение слишком длинное: {len(raw)} символов; лимит {max_message_length}.")
            continue

        reply_to = state["reply_to"]
        addressed = state["addressed"] or bool(reply_to)
        state["reply_to"] = None

        print(f"[USER] {state['username']}: {raw}")
        try:
            response, decision = consider_message(
                raw,
                state["user_id"],
                state["peer_id"],
                state["username"],
                private=state["mode"] == "private",
                addressed_extra=addressed,
                reply_to=reply_to,
            )

            if decision is not None:
                print(
                    "[DECISION] "
                    f"should_reply={decision.should_reply} | "
                    f"reason={decision.reason} | intent={decision.intent} | "
                    f"emotion={decision.emotion} | priority={decision.priority:.3f} | "
                    f"delay={decision.delay:.2f}s"
                )

            if response:
                print(f"[{bot_name}] {response}")
            else:
                print(f"[{bot_name}] (решила промолчать)")
        except Exception as error:
            print(f"[CONSOLE ERROR] {type(error).__name__}: {error}")
            if diagnostics is not None:
                diagnostics.finish_current("error", {"error": f"{type(error).__name__}: {error}"})
            print("Подробности: используйте /lasttrace для просмотра этапов обработки.")
        print()
