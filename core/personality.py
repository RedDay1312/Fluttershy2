import json
import math
import random
import time
import threading

from config import PERSONALITY
from core.memory import memory


class RelationshipState:
    """Отношение Флаттершай к конкретному пользователю."""

    def __init__(self):
        self.trust = 0.0
        self.affection = 0.0
        self.comfort = 0.0
        self.fear = 0.0
        self.annoyance = 0.0
        self.interactions = 0
        self.last_interaction = time.time()

    def to_dict(self):
        return {
            "trust": self.trust,
            "affection": self.affection,
            "comfort": self.comfort,
            "fear": self.fear,
            "annoyance": self.annoyance,
            "interactions": self.interactions,
            "last_interaction": self.last_interaction,
        }

    @classmethod
    def from_dict(cls, data):
        state = cls()

        for key in (
            "trust",
            "affection",
            "comfort",
            "fear",
            "annoyance",
            "interactions",
            "last_interaction",
        ):
            if key in data:
                setattr(state, key, data[key])

        return state


class PersonalityEngine:
    """
    Модель личности Флаттершай.

    Глобальное настроение относится к персонажу целиком.
    Отношения хранятся отдельно для каждого пользователя.
    """

    RELATIONSHIP_KEY = "fluttershy_relationship"
    MOOD_STATE_KEY = "fluttershy_global_mood"

    def __init__(self, memory_store=None):
        self.lock = threading.RLock()
        self.memory_store = memory_store if memory_store is not None else memory

        self.base = {
            "shyness": PERSONALITY.get("shyness", 0.75),
            "kindness": PERSONALITY.get("kindness", 0.95),
            "confidence": PERSONALITY.get("confidence", 0.35),
            "curiosity": PERSONALITY.get("curiosity", 0.80),
            "sociability": PERSONALITY.get("sociability", 0.75),
            "sensitivity": PERSONALITY.get("sensitivity", 0.90),
            "playfulness": PERSONALITY.get("playfulness", 0.45),
        }

        self.mood = {
            "happiness": 0.55,
            "calmness": 0.75,
            "anxiety": 0.20,
            "energy": 0.75,
            "loneliness": 0.15,
            "confidence": self.base["confidence"],
        }

        self.relationships = {}

        now = time.time()
        self.last_update = now
        self.last_global_interaction = now
        self._load_global_mood()
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()

    # ==========================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ==========================================

    @staticmethod
    def clamp(value, minimum=0.0, maximum=1.0):
        return max(minimum, min(maximum, float(value)))

    def change(self, target, key, amount):
        if isinstance(target, dict):
            if key not in target:
                return

            target[key] = self.clamp(target[key] + amount)
            return

        if not hasattr(target, key):
            return

        setattr(
            target,
            key,
            self.clamp(getattr(target, key) + amount),
        )

    def get_relationship_object(self, user_id):
        user_id = str(user_id)

        if user_id not in self.relationships:
            self.relationships[user_id] = self.load_relationship(user_id)

        return self.relationships[user_id]

    # ==========================================
    # ГЛОБАЛЬНОЕ НАСТРОЕНИЕ
    # ==========================================

    def _load_global_mood(self):
        try:
            saved = self.memory_store.get_system_state(self.MOOD_STATE_KEY, {})
            if not isinstance(saved, dict):
                return
            values = saved.get("mood")
            if isinstance(values, dict):
                for key in self.mood:
                    if key in values:
                        try:
                            self.mood[key] = self.clamp(values[key])
                        except (TypeError, ValueError):
                            continue
            self.last_update = float(saved.get("last_update", self.last_update))
            self.last_global_interaction = float(
                saved.get("last_global_interaction", self.last_global_interaction)
            )
        except Exception as error:
            print(f"[PERSONALITY] Ошибка загрузки настроения: {error}")

    def _save_global_mood(self):
        try:
            self.memory_store.set_system_state(self.MOOD_STATE_KEY, {
                "mood": dict(self.mood),
                "last_update": self.last_update,
                "last_global_interaction": self.last_global_interaction,
            })
        except Exception as error:
            print(f"[PERSONALITY] Ошибка сохранения настроения: {error}")

    def _decay_locked(self, now):
        """Плавно возвращает эмоции к норме с учётом времени офлайн."""
        elapsed = max(0.0, float(now) - self.last_update)
        if elapsed < 1.0:
            return False
        hours = min(elapsed / 3600.0, 24.0 * 7.0)

        def relax(value, target, rate):
            return target + (value - target) * math.exp(-rate * hours)

        self.mood["happiness"] = relax(self.mood["happiness"], 0.55, 0.16)
        self.mood["calmness"] = relax(self.mood["calmness"], 0.75, 0.14)
        self.mood["anxiety"] = relax(self.mood["anxiety"], 0.20, 0.20)
        self.mood["energy"] = relax(self.mood["energy"], 0.75, 0.18)
        self.mood["confidence"] = relax(
            self.mood["confidence"], self.base["confidence"], 0.10
        )

        idle_seconds = max(0.0, float(now) - self.last_global_interaction)
        if idle_seconds > 1800:
            # Применяем затухание только за прошедший с прошлого обновления
            # интервал, иначе повторные проверки ускоряли бы одиночество.
            self.mood["loneliness"] = 1.0 - (
                1.0 - self.mood["loneliness"]
            ) * math.exp(-0.025 * hours)
        else:
            self.mood["loneliness"] = relax(self.mood["loneliness"], 0.15, 0.08)

        self.last_update = float(now)
        return True

    def _mood_state_locked(self):
        happiness = self.mood["happiness"]
        anxiety = self.mood["anxiety"]
        energy = self.mood["energy"]
        loneliness = self.mood["loneliness"]
        if anxiety >= 0.62:
            return "anxious"
        if energy <= 0.28:
            return "tired"
        if happiness >= 0.70 and anxiety < 0.45 and energy > 0.38:
            return "bright"
        if loneliness >= 0.68:
            return "lonely"
        if happiness <= 0.34:
            return "sad"
        return "calm"

    # ==========================================
    # СОХРАНЕНИЕ ОТНОШЕНИЙ
    # ==========================================

    def load_relationship(self, user_id):
        try:
            raw = self.memory_store.get_preference(
                user_id,
                self.RELATIONSHIP_KEY,
            )

            if not raw:
                return RelationshipState()

            # set_preference уже делает json.dumps; get_preference — json.loads.
            # Раньше сюда попадала дважды сериализованная строка — разворачиваем.
            if isinstance(raw, str):
                data = json.loads(raw)
            else:
                data = raw

            if isinstance(data, dict):
                return RelationshipState.from_dict(data)

        except (ValueError, TypeError, json.JSONDecodeError):
            pass
        except Exception as error:
            print(f"[PERSONALITY] Ошибка загрузки отношений: {error}")

        return RelationshipState()

    def save_relationship(self, user_id):
        try:
            state = self.get_relationship_object(user_id)

            # Передаём dict: memory.set_preference сам сериализует в JSON.
            # Раньше вызывали json.dumps здесь → в БД лежала строка в кавычках.
            self.memory_store.set_preference(
                user_id,
                self.RELATIONSHIP_KEY,
                state.to_dict(),
            )

        except Exception as error:
            print(f"[PERSONALITY] Ошибка сохранения отношений: {error}")

    # ==========================================
    # ОБНОВЛЕНИЕ ЭМОЦИЙ
    # ==========================================

    def update_mood(self, emotion=None, intent=None):
        """Обновляет общее настроение по эмоции и смыслу входящего сообщения."""
        with self.lock:
            now = time.time()
            self._decay_locked(now)

            if emotion in ("positive", "pos"):
                self.change(self.mood, "happiness", 0.025)
                self.change(self.mood, "anxiety", -0.020)
                self.change(self.mood, "calmness", 0.018)
            elif emotion in ("negative", "neg"):
                self.change(self.mood, "happiness", -0.025)
                self.change(self.mood, "anxiety", 0.035)
                self.change(self.mood, "calmness", -0.025)

            if intent == "compliment":
                self.change(self.mood, "happiness", 0.070)
                self.change(self.mood, "confidence", 0.035)
                self.change(self.mood, "anxiety", -0.040)
            elif intent == "thanks":
                self.change(self.mood, "happiness", 0.025)
                self.change(self.mood, "calmness", 0.010)
            elif intent == "anger":
                self.change(self.mood, "anxiety", 0.050)
                self.change(self.mood, "calmness", -0.040)
            elif intent == "sadness":
                self.change(self.mood, "happiness", -0.025)
                self.change(self.mood, "anxiety", 0.025)
                self.change(self.mood, "calmness", -0.015)
            elif intent == "joke":
                self.change(self.mood, "happiness", 0.040)
                self.change(self.mood, "calmness", 0.012)
            elif intent == "greeting":
                self.change(self.mood, "loneliness", -0.006)
            elif intent == "apology":
                self.change(self.mood, "calmness", 0.015)
                self.change(self.mood, "anxiety", -0.010)

            self.last_global_interaction = now
            self.last_update = now
            self._save_global_mood()

    # ==========================================
    # ОТНОШЕНИЕ К ПОЛЬЗОВАТЕЛЮ
    # ==========================================

    def update_relationship(self, user_id, intent=None, emotion=None):
        with self.lock:
            relation = self.get_relationship_object(user_id)

            relation.interactions += 1
            relation.last_interaction = time.time()

            # Постепенное привыкание
            self.change(relation, "comfort", 0.006)
            self.change(relation, "trust", 0.003)

            if intent == "greeting":
                self.change(relation, "affection", 0.008)
                self.change(relation, "comfort", 0.012)

            elif intent == "compliment":
                self.change(relation, "affection", 0.025)
                self.change(relation, "trust", 0.015)
                self.change(relation, "fear", -0.025)

            elif intent == "thanks":
                self.change(relation, "affection", 0.012)
                self.change(relation, "trust", 0.01)

            elif intent == "apology":
                self.change(relation, "trust", 0.012)
                self.change(relation, "annoyance", -0.04)

            elif intent == "sadness":
                self.change(relation, "affection", 0.012)

            elif intent == "anger":
                self.change(relation, "comfort", -0.025)
                self.change(relation, "fear", 0.035)
                self.change(relation, "annoyance", 0.025)

            elif intent == "joke":
                self.change(relation, "comfort", 0.008)

            elif intent == "farewell":
                self.change(relation, "affection", 0.005)

            if emotion in ("positive", "pos"):
                self.change(relation, "trust", 0.006)
                self.change(relation, "affection", 0.004)

            elif emotion in ("negative", "neg"):
                self.change(relation, "comfort", -0.004)

            # Раздражение постепенно проходит
            self.change(relation, "annoyance", -0.003)

            self.save_relationship(user_id)

    # ==========================================
    # ОБЩЕЕ ОБНОВЛЕНИЕ
    # ==========================================

    def update_from_interaction(
        self,
        user_id,
        text="",
        intent=None,
        emotion=None,
    ):
        self.update_mood(emotion, intent)
        self.update_relationship(user_id, intent, emotion)

        with self.lock:
            self.change(self.mood, "energy", -0.0015)
            self.change(self.mood, "loneliness", -0.012)
            self._save_global_mood()

    # ==========================================
    # ЕСТЕСТВЕННОЕ ИЗМЕНЕНИЕ СОСТОЯНИЯ
    # ==========================================

    def decay(self):
        """Обновляет состояние с учётом прошедшего времени."""
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()

    # ==========================================
    # СТИЛЬ ОБЩЕНИЯ
    # ==========================================

    def get_response_style(self, user_id):
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()
            relation = self.get_relationship_object(user_id)

            shyness = self.clamp(
                self.base["shyness"]
                + self.mood["anxiety"] * 0.24
                + (1.0 - self.mood["calmness"]) * 0.08
                - relation.comfort * 0.30
                - relation.trust * 0.10
            )
            confidence = self.clamp(
                self.mood["confidence"]
                + relation.trust * 0.20
                - relation.fear * 0.15
            )
            warmth = self.clamp(
                self.base["kindness"] * 0.58
                + self.mood["calmness"] * 0.12
                + relation.affection * 0.20
                + relation.trust * 0.10
            )
            playfulness = self.clamp(
                self.base["playfulness"]
                + (self.mood["happiness"] - 0.55) * 0.35
                + self.mood["energy"] * 0.10
                + relation.comfort * 0.10
            )

            return {
                "shyness": shyness,
                "confidence": confidence,
                "warmth": warmth,
                "playfulness": playfulness,
                "happiness": self.mood["happiness"],
                "calmness": self.mood["calmness"],
                "anxiety": self.mood["anxiety"],
                "energy": self.mood["energy"],
                "loneliness": self.mood["loneliness"],
                "mood_state": self._mood_state_locked(),
                "annoyance": relation.annoyance,
                "trust": relation.trust,
                "affection": relation.affection,
                "comfort": relation.comfort,
            }

    # ==========================================
    # САМОСТОЯТЕЛЬНАЯ ИНИЦИАТИВА
    # ==========================================

    def get_initiative_modifier(self, user_id=None):
        """Коэффициент инициативы: 1.0 — обычная активность."""
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()
            modifier = 1.0
            modifier += (self.base["sociability"] - 0.75) * 0.25
            modifier += (self.mood["happiness"] - 0.55) * 0.32
            modifier += (self.mood["loneliness"] - 0.15) * 0.35
            modifier += (self.mood["energy"] - 0.75) * 0.22
            modifier -= (self.base["shyness"] - 0.75) * 0.22
            modifier -= (self.mood["anxiety"] - 0.20) * 0.40

            if user_id is not None:
                relation = self.get_relationship_object(user_id)
                modifier += relation.comfort * 0.12
                modifier += relation.affection * 0.10
                modifier += relation.trust * 0.10
                modifier -= relation.fear * 0.15
            return max(0.65, min(1.35, modifier))

    # ==========================================
    # ИНФОРМАЦИЯ О ПЕРСОНАЖЕ
    # ==========================================

    def get_relationship(self, user_id):
        with self.lock:
            relation = self.get_relationship_object(user_id)

            return relation.to_dict()

    def get_mood_description(self):
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()
            labels = {
                "bright": "радостное",
                "anxious": "тревожное",
                "tired": "уставшее",
                "lonely": "одинокое",
                "sad": "подавленное",
                "calm": "спокойное",
            }
            return labels[self._mood_state_locked()]

    def get_debug_info(self):
        with self.lock:
            if self._decay_locked(time.time()):
                self._save_global_mood()
            return {
                "mood": dict(self.mood),
                "mood_description": self.get_mood_description(),
                "mood_state": self._mood_state_locked(),
                "relationships_count": len(self.relationships),
                "base_personality": dict(self.base),
                "last_global_interaction": self.last_global_interaction,
                "idle_seconds": round(max(0.0, time.time() - self.last_global_interaction), 1),
                "initiative_modifier": self.get_initiative_modifier(),
            }


# ==========================================
# ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР
# ==========================================

personality_engine = PersonalityEngine()


def update_from_interaction(user_id, text="", intent=None, emotion=None):
    personality_engine.update_from_interaction(
        user_id, text, intent, emotion
    )


def get_response_style(user_id):
    return personality_engine.get_response_style(user_id)


def get_initiative_modifier(user_id=None):
    return personality_engine.get_initiative_modifier(user_id)


def get_relationship(user_id):
    return personality_engine.get_relationship(user_id)
