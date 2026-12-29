import time
import unittest

from core.context import ContextEngine, PENDING_QUESTION_TTL
from core.learning import LearningEngine


class LearningNegationRegressionTests(unittest.TestCase):
    def setUp(self):
        self.engine = LearningEngine(memory=None)

    def test_negated_like_is_not_saved_as_positive_interest(self):
        facts = self.engine.extract_facts("Я не люблю кошек")
        self.assertIn(("dislike", "кошек"), {(f.category, f.value) for f in facts})
        self.assertNotIn("interest", {f.category for f in facts})

    def test_negated_preference_is_not_saved_as_positive_interest(self):
        facts = self.engine.extract_facts("Мне не нравится Рэйнбоу Дэш")
        self.assertIn("dislike", {f.category for f in facts})
        self.assertNotIn("interest", {f.category for f in facts})

    def test_positive_interest_is_still_saved(self):
        facts = self.engine.extract_facts("Я люблю кошек")
        self.assertIn(("interest", "кошек"), {(f.category, f.value) for f in facts})


class PendingQuestionRegressionTests(unittest.TestCase):
    def test_fresh_question_accepts_short_followup(self):
        engine = ContextEngine()
        engine.add_message("2000000003", "123", "assistant", "Ты хочешь продолжить?")
        relation = engine.analyze_relation("2000000003", "123", "да")
        self.assertTrue(relation["related_to_question"])

    def test_stale_question_does_not_capture_unrelated_yes(self):
        engine = ContextEngine()
        engine.add_message(
            "2000000003", "123", "assistant", "Ты хочешь продолжить?"
        )
        state = engine.get_state("2000000003", "123")
        state.pending_question_at = time.time() - PENDING_QUESTION_TTL - 1

        relation = engine.analyze_relation("2000000003", "123", "да")

        self.assertFalse(relation["related_to_question"])
        self.assertEqual(state.pending_question, "")
        self.assertFalse(state.unanswered_question)

    def test_non_question_reply_clears_pending_question(self):
        engine = ContextEngine()
        engine.add_message(
            "2000000003", "123", "assistant", "Ты хочешь продолжить?"
        )
        state = engine.get_state("2000000003", "123")
        engine.add_message("2000000003", "123", "assistant", "Хорошо, поняла.")
        self.assertEqual(state.pending_question, "")
        self.assertEqual(state.pending_question_at, 0.0)


if __name__ == "__main__":
    unittest.main()
