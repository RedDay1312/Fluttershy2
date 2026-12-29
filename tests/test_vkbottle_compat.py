"""Regression tests for VKBottle generated Pydantic response models."""

from core.vkbottle_compat import rebuild_message_send_response_models


def test_messages_send_peer_ids_response_is_fully_defined():
    rebuild_message_send_response_models()

    from vkbottle_types.responses.messages import MessagesSendPeerIdsResponse

    assert MessagesSendPeerIdsResponse.__pydantic_complete__ is True
