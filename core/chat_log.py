# ============================================================
# FLUTTERSHY — ЖУРНАЛ БЕСЕДЫ
# Общая лента сообщений каждого чата: видны реплики ВСЕХ участников,
# а не только того, кому отвечает бот. Нужна, чтобы понимать,
# о чём идёт разговор, когда в беседе несколько людей.
# ============================================================

import time

from collections import defaultdict, deque
from threading import Lock

MAX_LOG_PER_PEER = 60

_logs = defaultdict(lambda: deque(maxlen=MAX_LOG_PER_PEER))
_lock = Lock()


def record(peer_id, name: str, text: str, is_bot: bool = False) -> None:
    """Добавляет реплику в ленту чата (от участника или от бота)."""

    text = (text or "").strip()

    if not text:
        return

    with _lock:
        _logs[str(peer_id)].append({
            "name": (name or "").strip() or "собеседник",
            "text": text,
            "is_bot": bool(is_bot),
            "timestamp": time.time(),
        })


def recent(peer_id, limit: int = 20) -> list[dict]:
    """Последние реплики чата в хронологическом порядке."""

    with _lock:
        items = list(_logs.get(str(peer_id), []))

    return items[-limit:]


def clear(peer_id) -> None:
    with _lock:
        _logs.pop(str(peer_id), None)
