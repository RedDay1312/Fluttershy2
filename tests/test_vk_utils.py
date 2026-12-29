import unittest

from core.vk_utils import is_own_community_message


class OwnCommunityMessageTests(unittest.TestCase):

    def test_matches_own_community_id(self):
        self.assertTrue(is_own_community_message({"from_id": -12345}, 12345))
        self.assertTrue(is_own_community_message({"from_id": -12345}, -12345))

    def test_does_not_match_another_community_bot(self):
        self.assertFalse(is_own_community_message({"from_id": -54321}, 12345))

    def test_does_not_treat_any_negative_id_as_our_bot(self):
        self.assertFalse(is_own_community_message({"from_id": -999}, None))
        self.assertFalse(is_own_community_message({"from_id": -999}, "bad-id"))

    def test_user_message_is_not_a_community_message(self):
        self.assertFalse(is_own_community_message({"from_id": 12345}, 12345))

    def test_supports_vkbottle_like_objects(self):
        class MessageStub:
            from_id = -12345

        self.assertTrue(is_own_community_message(MessageStub(), 12345))


if __name__ == "__main__":
    unittest.main()
