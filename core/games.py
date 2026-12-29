# -*- coding: utf-8 -*-
"""Редкие тихие игры. Флаттершай почти никогда не зовёт первой."""

from __future__ import annotations

import random
import re
from collections import defaultdict


def _norm(text: str) -> str:
    text = (text or "").lower().replace("ё", "е")
    return re.sub(r"[^a-zа-я0-9 ]+", " ", text).strip()


PLAY_REQUESTS = (
    "давай поиграем",
    "сыграем",
    "поиграем",
    "загадай",
    "хочу игру",
    "давай игру",
    "еще игру",
    "ещё игру",
)

# Шанс предложить игру самой, когда она и так отвечает. Редко.
OFFER_CHANCE = 0.0
COOLDOWN_TURNS = 18

QUIET_INTENTS = {
    "greeting",
    "mood",
    "animal",
    "food",
    "unknown",
    "positive_statement",
    "invitation",
    "joke",
    "agreement",
}

GAMES = (
    {
        "id": "bunny",
        "offer": "Эм... если тебе не сложно... я загадала зверька. Он маленький, длинноухий и очень любит морковку. Кто это?",
        "answers": ("кролик", "кролика", "зайчик", "заяц", "зайца"),
        "yes": "Хи-хи... да, кролик. Я так и думала, что ты догадаешься.",
        "no": "Не совсем... это был кролик. Ничего страшного, я и сама часто молчу, когда не уверена.",
    },
    {
        "id": "hedge",
        "offer": "М-можно я загадаю ещё одного? Он колючий, но совсем добрый, и любит тишину. Кто это?",
        "answers": ("ежик", "ёжик", "ежа"),
        "yes": "Да... ёжик. Мне приятно, что ты угадал.",
        "no": "Это был ёжик. Я не обижаюсь, правда.",
    },
    {
        "id": "tea",
        "offer": "Если хочешь, совсем тихая игра: что тебе ближе сейчас — чай с мятой или прогулка у ручья? Просто скажи одно.",
        "answers": ("чай", "мята", "мятой", "прогулка", "ручей", "ручья"),
        "yes": "Хорошо... мне нравится и то и другое. Спасибо, что подыграл.",
        "no": "Можно просто «чай» или «прогулка». Впрочем, ничего страшного, если не хочется играть.",
    },
)


class QuietGameEngine:

    def __init__(self):
        self._pending = {}
        self._turns = defaultdict(int)
        self._last_offer = defaultdict(lambda: -100)

    def _key(self, user_id, peer_id) -> str:
        return f"{peer_id or 'dm'}:{user_id}"

    def pending(self, user_id, peer_id=None):
        return self._pending.get(self._key(user_id, peer_id))

    def wants_game(self, text: str) -> bool:
        normalized = _norm(text)
        return any(phrase in normalized for phrase in PLAY_REQUESTS)

    def _start(self, key: str) -> str:
        game = random.choice(GAMES)
        self._pending[key] = game
        self._last_offer[key] = self._turns[key]
        return game["offer"]

    def offer(
        self,
        text: str,
        user_id,
        peer_id=None,
        intent: str = "unknown",
        emotion: str = "neutral",
    ) -> str | None:
        """Либо продолжение игры, либо очень редкое приглашение. Иначе None."""
        key = self._key(user_id, peer_id)
        self._turns[key] += 1
        normalized = _norm(text)

        current = self._pending.get(key)
        if current:
            tokens = set(normalized.split())
            answers = {_norm(word) for word in current["answers"]}
            self._pending.pop(key, None)
            if tokens & answers:
                return current["yes"]
            # Короткая реплика не по теме — просто снимаем игру, без «нет»-реплики.
            return None

        if emotion == "negative" or intent in {"sadness", "anger", "apology", "help"}:
            return None

        asked = self.wants_game(text)
        if not asked:
            if intent not in QUIET_INTENTS:
                return None
            if self._turns[key] - self._last_offer[key] < COOLDOWN_TURNS:
                return None
            if random.random() >= OFFER_CHANCE:
                return None

        return (
            "Ой... хорошо, только тихонечко. " + self._start(key)
            if asked
            else "Кстати... я почти никогда так не делаю, но... " + self._start(key)
        )


quiet_games = QuietGameEngine()
