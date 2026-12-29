import unittest

from core.actions import (
    ACTION_REPLIES,
    handle_action_command,
    handle_roleplay_action,
)


class RoleplayActionTests(unittest.TestCase):

    def test_existing_bang_command_still_works(self):
        reply = handle_action_command("!погладить Флаттершай", user_id="rp-bang")
        self.assertTrue(reply)
        self.assertIn(reply, ACTION_REPLIES["pat"])

    def test_roleplay_action_without_bang_works_as_reply_to_fluttershy(self):
        reply = handle_roleplay_action(
            "*погладил*",
            user_id="rp-pat",
            reply_to_bot=True,
        )
        self.assertTrue(reply)
        self.assertIn(reply, ACTION_REPLIES["pat"])

    def test_roleplay_action_requires_bot_reply_or_explicit_target(self):
        self.assertIsNone(
            handle_roleplay_action("*погладил*", user_id="rp-unaddressed")
        )
        reply = handle_roleplay_action(
            "*погладил Флаттершай*",
            user_id="rp-explicit-target",
        )
        self.assertTrue(reply)
        self.assertIn(reply, ACTION_REPLIES["pat"])

    def test_plain_action_is_allowed_when_replying_to_the_bot(self):
        reply = handle_roleplay_action(
            "погладил",
            user_id="rp-plain-reply",
            reply_to_bot=True,
        )
        self.assertTrue(reply)
        self.assertIn(reply, ACTION_REPLIES["pat"])

    def test_actions_are_not_stolen_from_other_ponies(self):
        self.assertIsNone(
            handle_roleplay_action(
                "*погладил Твайлайт*",
                user_id="rp-other-pony",
                reply_to_bot=True,
            )
        )

    def test_more_action_commands_are_available(self):
        cases = {
            "!бупнуть Флаттершай": "boop",
            "!датьпять Флаттершай": "highfive",
            "!расчесать Флаттершай": "brush",
            "!укрытьпледом Флаттершай": "tuck",
            "!пикник Флаттершай": "picnic",
            "!подмигнуть Флаттершай": "wink",
            "!поддержать Флаттершай": "cheer",
            "!привет Флаттершай": "wave",
            "!подаритьцветы Флаттершай": "flowers",
        }
        for command, action in cases.items():
            reply = handle_action_command(command, user_id=action)
            self.assertTrue(reply, command)
            self.assertIn(reply, ACTION_REPLIES[action])

    def test_short_alias_does_not_match_inside_an_unrelated_word(self):
        self.assertIsNone(
            handle_roleplay_action("*погладил, не мешай*", user_id="rp-false-target")
        )

        reply = handle_action_command("!чай не мешай", user_id="command-false-target")
        self.assertTrue(reply)
        self.assertNotIn(reply, ACTION_REPLIES["tea"])


if __name__ == "__main__":
    unittest.main()
