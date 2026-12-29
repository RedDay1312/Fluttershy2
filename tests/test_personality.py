import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.memory import Memory
from core.personality import PersonalityEngine


class FakeMemoryStore:
    def __init__(self, system_state=None):
        self.system_state = system_state or {}
        self.preferences = {}

    def get_system_state(self, key, default=None):
        return self.system_state.get(key, default)

    def set_system_state(self, key, value):
        self.system_state[key] = value

    def get_preference(self, user_id, key, default=None):
        return self.preferences.get((str(user_id), key), default)

    def set_preference(self, user_id, key, value):
        self.preferences[(str(user_id), key)] = value


class PersonalityMoodTests(unittest.TestCase):
    def test_global_mood_survives_engine_recreation(self):
        store = FakeMemoryStore()
        with patch("core.personality.time.time", return_value=1000.0):
            first = PersonalityEngine(memory_store=store)
            first.update_from_interaction(
                "user-1",
                intent="compliment",
                emotion="positive",
            )
            saved_happiness = first.mood["happiness"]
            second = PersonalityEngine(memory_store=store)

        self.assertAlmostEqual(second.mood["happiness"], saved_happiness)
        self.assertGreater(second.mood["happiness"], 0.55)

    def test_positive_interactions_change_the_visible_mood_style(self):
        engine = PersonalityEngine(memory_store=FakeMemoryStore())
        with patch("core.personality.time.time", return_value=2000.0):
            for _ in range(3):
                engine.update_from_interaction(
                    "user-2",
                    intent="compliment",
                    emotion="positive",
                )
            style = engine.get_response_style("user-2")

        self.assertEqual(style["mood_state"], "bright")
        self.assertGreater(style["happiness"], 0.75)
        self.assertGreater(style["playfulness"], 0.45)

    def test_repeated_negative_interactions_raise_anxiety(self):
        engine = PersonalityEngine(memory_store=FakeMemoryStore())
        with patch("core.personality.time.time", return_value=3000.0):
            for _ in range(6):
                engine.update_from_interaction(
                    "user-3",
                    intent="anger",
                    emotion="negative",
                )
            style = engine.get_response_style("user-3")

        self.assertEqual(style["mood_state"], "anxious")
        self.assertGreater(style["anxiety"], 0.62)
        self.assertLess(style["calmness"], 0.75)

    def test_mood_recovers_based_on_elapsed_time_after_restart(self):
        now = 50_000.0
        store = FakeMemoryStore({
            PersonalityEngine.MOOD_STATE_KEY: {
                "mood": {
                    "happiness": 0.95,
                    "calmness": 0.25,
                    "anxiety": 0.85,
                    "energy": 0.20,
                    "loneliness": 0.15,
                    "confidence": 0.90,
                },
                "last_update": now - 6 * 3600,
                "last_global_interaction": now - 6 * 3600,
            }
        })

        with patch("core.personality.time.time", return_value=now):
            engine = PersonalityEngine(memory_store=store)

        expected_anxiety = 0.20 + (0.85 - 0.20) * math.exp(-0.20 * 6)
        self.assertAlmostEqual(engine.mood["anxiety"], expected_anxiety, places=5)
        self.assertGreater(engine.mood["energy"], 0.20)
        self.assertGreater(engine.mood["loneliness"], 0.15)

    def test_system_state_is_stored_in_sqlite_without_fake_users(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Memory(Path(directory) / "mood.db")
            database.set_system_state("mood-test", {"happiness": 0.8})

            self.assertEqual(
                database.get_system_state("mood-test"),
                {"happiness": 0.8},
            )
            self.assertEqual(database.get_all_users(), [])


if __name__ == "__main__":
    unittest.main()
