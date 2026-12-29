from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MAX_KNOWLEDGE_CONTEXT_CHARS = 6000


class KnowledgeBase:
    """Читает личность, профили людей и воспоминания из каталога data."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.data_dir = Path(data_dir) if data_dir is not None else project_root / "data"

    def build_context(self, sender_id: int | None, user_text: str) -> str:
        """Собирает сведения об авторе по VK ID и о людях, упомянутых в сообщении."""
        sections: list[str] = []
        people_data = self._read_json("people.json", {"people": {}})
        people = people_data.get("people", {})
        if not isinstance(people, dict):
            logger.warning("Поле 'people' в data/people.json должно быть объектом.")
            people = {}

        relevant_ids: set[str] = set()
        if sender_id is not None:
            sender_value = str(sender_id)
            for person_key, person in people.items():
                if not isinstance(person, dict):
                    continue
                profile_vk_id = person.get("vk_id")
                if str(person_key) == sender_value or (
                    profile_vk_id is not None and str(profile_vk_id) == sender_value
                ):
                    relevant_ids.add(str(person_key))

        for person_id, person in people.items():
            if not isinstance(person, dict):
                continue
            aliases = self._as_string_list(person.get("aliases"))
            name = person.get("name")
            if isinstance(name, str):
                aliases.insert(0, name)
            if any(self._contains_name(user_text, alias) for alias in aliases if alias):
                relevant_ids.add(str(person_id))

        person_sections: list[str] = []
        for person_key in sorted(relevant_ids):
            person = people.get(person_key)
            if not isinstance(person, dict):
                continue
            profile_vk_id = person.get("vk_id", person_key)
            lines = [
                f"Участник (VK ID: {profile_vk_id}): "
                f"{person.get('name') or 'Имя не указано'}"
            ]
            self._append_field(lines, "Характер", person.get("personality"))
            self._append_field(lines, "Отношения с Флаттершай", person.get("relationship_with_fluttershy"))
            self._append_list(lines, "Интересы", person.get("interests"))
            self._append_list(lines, "Известные факты", person.get("known_facts"))
            person_sections.append("\n".join(lines))

        if person_sections:
            sections.append(
                "ЛЮДИ, ОТНОСЯЩИЕСЯ К ЭТОМУ СООБЩЕНИЮ:\n"
                + "\n\n".join(person_sections)
            )

        memories_data = self._read_json("memories.json", {"memories": []})
        memories = memories_data.get("memories", [])
        if not isinstance(memories, list):
            logger.warning("Поле 'memories' в data/memories.json должно быть списком.")
            memories = []

        relevant_memories: list[str] = []
        for memory in memories:
            if not isinstance(memory, dict):
                continue
            memory_people = {str(value) for value in self._as_string_list(memory.get("people_ids"))}
            keywords = self._as_string_list(memory.get("keywords"))
            linked_to_person = bool(memory_people.intersection(relevant_ids))
            matched_keyword = any(self._contains_name(user_text, keyword) for keyword in keywords if keyword)
            is_general = memory.get("global") is True
            if (linked_to_person or matched_keyword or is_general) and isinstance(memory.get("content"), str):
                relevant_memories.append(memory["content"].strip())

        if relevant_memories:
            sections.append(
                "ПОДХОДЯЩИЕ ВОСПОМИНАНИЯ И СОБЫТИЯ:\n- "
                + "\n- ".join(item for item in relevant_memories if item)
            )

        # Relevant participant profiles and memories must come first. The personality
        # file is intentionally long and used to consume the entire context limit,
        # silently removing the very profiles the model needs to identify people.
        personality = self._read_personality()
        if personality:
            sections.append("ЛИЧНОСТЬ ПЕРСОНАЖА:\n" + personality)

        context = "\n\n".join(section for section in sections if section.strip())
        if len(context) > MAX_KNOWLEDGE_CONTEXT_CHARS:
            context = context[:MAX_KNOWLEDGE_CONTEXT_CHARS].rsplit("\n", 1)[0]
        if context:
            context += (
                "\n\nИспользуй эти сведения как контекст, а не как текст для пересказа. "
                "Не перечисляй их без повода. Не придумывай отсутствующие факты; "
                "если информации нет или она неоднозначна, уточни или честно скажи, что не знаешь."
            )
        return context

    def _read_personality(self) -> str:
        path = self.data_dir / "personality.md"
        try:
            return path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            logger.warning("Файл личности не найден: %s", path)
        except OSError:
            logger.exception("Не удалось прочитать файл личности: %s", path)
        return ""

    def _read_json(self, filename: str, fallback: dict[str, Any]) -> dict[str, Any]:
        path = self.data_dir / filename
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("корневое значение должно быть JSON-объектом")
            return data
        except FileNotFoundError:
            logger.debug("Локальная база знаний ещё не создана: %s", path)
        except (OSError, json.JSONDecodeError, ValueError):
            logger.exception("Не удалось прочитать базу знаний: %s", path)
        return fallback

    @staticmethod
    def _contains_name(text: str, value: str) -> bool:
        """Ищет имя и несколько распространённых русских падежных форм."""
        value = value.strip()
        if not value:
            return False

        variants = {value}
        lower_value = value.lower()
        endings = {
            "а": ("у", "ой", "е", "ы", "и"),
            "я": ("ю", "ей", "е", "и"),
            "й": ("я", "ю", "ем", "е"),
            "ь": ("я", "ю", "ем", "е", "и"),
        }
        ending = lower_value[-1]
        if ending in endings:
            stem = value[:-1]
            variants.update(stem + suffix for suffix in endings[ending])

        return any(
            re.search(r"(?<!\w)" + re.escape(variant) + r"(?!\w)", text, re.IGNORECASE)
            for variant in variants
        )

    @staticmethod
    def _as_string_list(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value.strip()] if value.strip() else []
        if isinstance(value, list):
            return [item.strip() for item in value if isinstance(item, str) and item.strip()]
        return []

    @staticmethod
    def _append_field(lines: list[str], label: str, value: Any) -> None:
        if isinstance(value, str) and value.strip():
            lines.append(f"{label}: {value.strip()}")

    def _append_list(self, lines: list[str], label: str, value: Any) -> None:
        items = self._as_string_list(value)
        if items:
            lines.append(f"{label}: {', '.join(items)}")
