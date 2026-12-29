# -*- coding: utf-8 -*-
"""Persistent conversational memories and natural callbacks for Fluttershy."""

from __future__ import annotations

import re
import time


_PIN_RE = re.compile(
    r"^\s*(?:запомни|запиши\s+себе|не\s+забудь|сохрани(?:\s+себе)?)"
    r"\s*(?:[,!:—–-]\s*|\s+)(?P<value>.+?)\s*$",
    re.IGNORECASE,
)

_MEMORY_QUESTION_EXACT = {
    "что ты помнишь",
    "что ты запомнила",
    "что ты запомнил",
    "что я тебе рассказывал",
    "что я тебе рассказывала",
}

_MEMORY_QUESTION_MARKERS = (
    "что ты помнишь обо мне",
    "что ты помнишь про меня",
    "что ты обо мне помнишь",
    "что ты запомнила обо мне",
    "что ты запомнил обо мне",
    "что я тебе рассказывал обо мне",
    "что ты знаешь обо мне",
    "что у тебя записано обо мне",
)

_CALLBACK_COOLDOWN = 18 * 60 * 60
_PIN_MIN_AGE = 6 * 60 * 60
_PLAN_MIN_AGE = 8 * 60 * 60
_PLAN_MAX_AGE = 30 * 24 * 60 * 60


def _normalize(text: str) -> str:
    return re.sub(r"[^a-zа-яё0-9 ]+", " ", (text or "").casefold()).strip()


class ConversationMemory:
    """A small, user-controlled episodic memory layer built on the existing SQLite store."""

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _is_private(user_id, peer_id) -> bool:
        return peer_id is None or str(peer_id) == str(user_id)

    @staticmethod
    def _pin_payload(text: str) -> str | None:
        match = _PIN_RE.match(text or "")
        if not match:
            return None
        value = match.group("value").strip(" \t\r\n.,!?")
        if len(value) < 4:
            return None
        return value[:700]

    @staticmethod
    def _is_memory_question(text: str) -> bool:
        normalized = _normalize(text)
        return (
            normalized in _MEMORY_QUESTION_EXACT
            or any(marker in normalized for marker in _MEMORY_QUESTION_MARKERS)
        )

    def handle_request(self, text: str, user_id, peer_id=None) -> str | None:
        """Handle explicit save/recall requests. Personal summaries stay private."""
        payload = self._pin_payload(text)
        if payload:
            return self.remember(user_id, payload, peer_id=peer_id)

        if self._is_memory_question(text):
            if not self._is_private(user_id, peer_id):
                return (
                    "Я помню некоторые личные детали, но не хочу перечислять их "
                    "в общей беседе. Спроси меня об этом в личных сообщениях."
                )
            return self.summary(user_id, peer_id=peer_id)

        return None

    def remember(self, user_id, description: str, peer_id=None) -> str:
        """Save a user-requested memory once, marked separately from inferred facts."""
        description = str(description or "").strip()[:700]
        if len(description) < 4:
            return "Я не совсем поняла, что именно нужно сохранить. Скажи чуть подробнее."

        try:
            existing = self.store.get_events(user_id, limit=50)
        except Exception:
            existing = []

        normalized = _normalize(description)
        current_scope = str(peer_id) if peer_id is not None else None
        is_private = peer_id is None or str(peer_id) == str(user_id)
        for event in existing:
            metadata = event.get("metadata") or {}
            event_scope = metadata.get("peer_id")
            same_scope = (
                str(event_scope) == current_scope
                or (event_scope is None and is_private)
            )
            if (
                same_scope
                and metadata.get("kind") == "pinned_memory"
                and _normalize(event.get("description", "")) == normalized
            ):
                return "Это у меня уже записано. Не волнуйся, я не потеряла эту деталь."

        self.store.add_event(
            user_id=user_id,
            description=description,
            importance=5,
            metadata={
                "kind": "pinned_memory",
                "source": "explicit_user_request",
                "peer_id": str(peer_id) if peer_id is not None else None,
            },
        )
        return f"Хорошо, я постараюсь это не забыть: «{description}»."

    def summary(self, user_id, peer_id=None) -> str:
        """Summarize global profile facts plus memories scoped to this private chat."""
        try:
            facts = self.store.get_facts(user_id, limit=24)
        except Exception:
            facts = []
        try:
            events = self.store.get_events(user_id, limit=24)
        except Exception:
            events = []

        details = []
        seen = set()

        labels = {
            "name": lambda value: f"тебя зовут {value}",
            "interest": lambda value: f"тебе нравится {value}",
            "dislike": lambda value: f"тебе не нравится {value}",
            "pet": lambda value: f"у тебя есть питомец: {value.split(': ', 1)[-1]}",
            "plan": lambda value: f"ты собирался {value}",
            "experience": lambda value: f"ты рассказывал, что {value}",
            "personal": lambda value: f"ты рассказывал, что {value}",
            "family": lambda value: f"ты упоминал: {value}",
        }

        for fact in facts:
            category = str(fact.get("category") or "")
            value = str(fact.get("fact") or "").strip()
            formatter = labels.get(category)
            if not value or formatter is None:
                continue
            detail = formatter(value)
            normalized = _normalize(detail)
            if normalized and normalized not in seen:
                details.append(detail)
                seen.add(normalized)
            if len(details) >= 3:
                break

        current_scope = str(peer_id) if peer_id is not None else str(user_id)
        pinned = [
            event for event in events
            if (
                (event.get("metadata") or {}).get("kind") == "pinned_memory"
                and (
                    str((event.get("metadata") or {}).get("peer_id")) == current_scope
                    or (event.get("metadata") or {}).get("peer_id") is None
                )
            )
        ]
        for event in pinned[:2]:
            value = str(event.get("description") or "").strip()
            detail = f"ты просил меня сохранить: «{value}»" if value else ""
            normalized = _normalize(detail)
            if detail and normalized not in seen:
                details.append(detail)
                seen.add(normalized)
            if len(details) >= 4:
                break

        if not details:
            return (
                "Пока я не накопила достаточно надёжных воспоминаний. "
                "Но могу запомнить важные для тебя вещи, когда ты сам попросишь."
            )

        if len(details) == 1:
            return f"Я помню, что {details[0]}. Надеюсь, я ничего не перепутала."
        return (
            "Я помню несколько вещей: "
            + "; ".join(details[:-1])
            + f" и {details[-1]}. Надеюсь, я ничего не перепутала."
        )

    def maybe_callback(self, user_id, peer_id=None, intent="unknown") -> str | None:
        """Bring up one old plan or pinned memory on a private-chat greeting."""
        if intent != "greeting" or not self._is_private(user_id, peer_id):
            return None

        now = time.time()
        peer_key = str(peer_id if peer_id is not None else user_id)
        preference_key = f"conversation_memory_callback:{peer_key}"

        try:
            state = self.store.get_preference(user_id, preference_key, {}) or {}
        except Exception:
            state = {}
        if not isinstance(state, dict):
            state = {}

        last_at = float(state.get("last_at", 0.0) or 0.0)
        if now - last_at < _CALLBACK_COOLDOWN:
            return None

        recalled = set(str(item) for item in state.get("recalled", []))
        candidate_key = None
        callback = None

        try:
            events = self.store.get_events(user_id, limit=30)
        except Exception:
            events = []

        for event in events:
            metadata = event.get("metadata") or {}
            if metadata.get("kind") != "pinned_memory":
                continue
            event_scope = metadata.get("peer_id")
            if event_scope is not None and str(event_scope) != peer_key:
                continue
            created_at = float(event.get("created_at", 0.0) or 0.0)
            event_id = str(event.get("id", ""))
            key = f"event:{event_id}"
            description = str(event.get("description") or "").strip()
            if (
                not event_id
                or not description
                or key in recalled
                or now - created_at < _PIN_MIN_AGE
            ):
                continue
            callback = (
                "О, рада тебя видеть. Я помню, ты просил меня сохранить: "
                f"«{description}». Это всё ещё важно для тебя?"
            )
            candidate_key = key
            break

        if callback is None:
            try:
                facts = self.store.get_facts(user_id, limit=40)
            except Exception:
                facts = []
            for fact in facts:
                if fact.get("category") != "plan":
                    continue
                fact_id = str(fact.get("id", ""))
                key = f"fact:{fact_id}"
                value = str(fact.get("fact") or "").strip()
                created_at = float(fact.get("created_at", 0.0) or 0.0)
                age = now - created_at
                if (
                    not fact_id
                    or not value
                    or key in recalled
                    or age < _PLAN_MIN_AGE
                    or age > _PLAN_MAX_AGE
                ):
                    continue
                callback = (
                    "О, рада тебя видеть. Ты раньше рассказывал о плане: "
                    f"«{value}». Удалось уже продвинуться с этим?"
                )
                candidate_key = key
                break

        if callback is None or candidate_key is None:
            return None

        recalled.add(candidate_key)
        self.store.set_preference(
            user_id,
            preference_key,
            {
                "last_at": now,
                "recalled": sorted(recalled)[-40:],
            },
        )
        return callback
