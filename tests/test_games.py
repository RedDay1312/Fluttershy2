import unittest
from unittest.mock import patch

from core.games import QuietGameEngine, quiet_games
from core.dialogue import generate_response


class GameTests(unittest.TestCase):

    def test_explicit_request_starts_a_shy_game(self):
        engine = QuietGameEngine()
        line = engine.offer(
            "Флаттершай, давай поиграем",
            user_id="g1",
            peer_id="room",
            intent="invitation",
            emotion="positive",
        )
        self.assertIsNotNone(line)
        self.assertTrue(any(piece in line for piece in ("морков", "колюч", "мят", "ручь")))

    def test_correct_guess_closes_the_game(self):
        engine = QuietGameEngine()
        engine._pending["room:g2"] = engine_game_bunny()
        first = engine.offer("это кролик", "g2", "room", "unknown", "neutral")
        second = engine.offer("и ещё кролик", "g2", "room", "unknown", "neutral")
        self.assertIn("кролик", first.lower())
        self.assertNotIn("так и думала", (second or "").lower())

    def test_sadness_never_offers(self):
        engine = QuietGameEngine()
        with patch("core.games.random.random", return_value=0.0):
            line = engine.offer("мне грустно", "g3", "room", "sadness", "negative")
        self.assertIsNone(line)

    def test_spontaneous_offer_is_rare_and_then_cooled_down(self):
        engine = QuietGameEngine()
        with patch("core.games.random.random", return_value=0.0):
            first = engine.offer("привет", "g4", "room", "greeting", "neutral")
        second = engine.offer("как дела", "g4", "room", "mood", "neutral")
        third = engine.offer("просто сижу", "g4", "room", "unknown", "neutral")
        # Случайных загадок больше нет: без просьбы игра сама не начинается.
        self.assertIsNone(first)
        # Короткая реплика не по теме снимает незаконченную загадку без новой загадки:
        # раньше «нет»-реплика сама была загадкой и выглядела как бред.
        self.assertIsNone(second)
        self.assertIsNone(third)

    def test_dialogue_answers_an_open_riddle(self):
        quiet_games._pending["9:9"] = engine_game_bunny()
        reply = generate_response("кролик", "9", "Аня", peer_id="9")
        self.assertIn("кролик", reply.lower())
        self.assertNotIn("9:", quiet_games._pending)


def engine_game_bunny():
    from core.games import GAMES
    return GAMES[0]


if __name__ == "__main__":
    unittest.main()
