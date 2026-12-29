from core.dialogue import DIALOGUES


def test_core_intents_have_substantially_larger_reply_pools():
    expected_minimums = {
        "greeting": 15, "farewell": 13, "thanks": 13, "apology": 10,
        "compliment": 10, "help": 14, "sadness": 16, "anger": 12,
        "joke": 12, "identity": 12, "mood": 12, "food": 12,
        "animal": 15, "invitation": 12, "agreement": 12,
        "disagreement": 12, "question": 12, "positive_statement": 12,
        "negative_statement": 11, "unknown": 14,
    }
    for intent, minimum in expected_minimums.items():
        assert len(DIALOGUES[intent]) >= minimum, (
            intent, len(DIALOGUES[intent]), minimum
        )


def test_dialogue_variations_are_unique_within_each_intent():
    for intent, replies in DIALOGUES.items():
        normalized = [reply.strip().casefold() for reply in replies]
        assert len(normalized) == len(set(normalized)), intent


def test_variations_keep_fluttershys_character_voice():
    replies = DIALOGUES["animal"] + DIALOGUES["sadness"] + DIALOGUES["help"]
    assert any("звер" in reply.lower() or "живот" in reply.lower() for reply in replies)
    assert any("не тороп" in reply.lower() or "не спеш" in reply.lower() for reply in replies)
