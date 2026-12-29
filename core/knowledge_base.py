# ============================================================
# FLUTTERSHY — БАЗА ФАКТОВ (data/knowledge.json)
# Факты лежат в JSON, а не в коде: их можно добавлять без правки
# программы. Каждая запись: keywords (все должны встретиться в начале слов),
# answer и source. Если подходящей записи нет — возвращаем None.
# ============================================================

import json
import os
import re
from functools import lru_cache

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "knowledge.json")


@lru_cache(maxsize=1)
def _items() -> list[dict]:
    try:
        with open(_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    return [item for item in data.get("items", []) if item.get("keywords") and item.get("answer")]


def _words(text: str) -> list[str]:
    return re.findall(r"[а-яa-z0-9]+", (text or "").lower().replace("ё", "е"))


def _matches(keyword: str, words: list[str]) -> bool:
    return any(word.startswith(keyword) for word in words)


def knowledge_reply(text: str) -> str | None:
    """Лучший ответ из базы: у записи должны совпасть все ключевые слова."""

    words = _words(text)
    if not words:
        return None

    best, best_score = None, 0
    for item in _items():
        keywords = [k.lower().replace("ё", "е") for k in item["keywords"]]
        if all(_matches(k, words) for k in keywords):
            score = sum(len(k) for k in keywords)
            if score > best_score:
                best, best_score = item, score

    return best["answer"] if best else None
