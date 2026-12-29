"""Runtime compatibility fixes for generated VKBottle/Pydantic response models."""

from __future__ import annotations


def rebuild_message_send_response_models() -> None:
    """Resolve the generated forward reference used by messages.send(peer_ids=...)."""

    from vkbottle_types.codegen import objects as codegen_objects
    from vkbottle_types.codegen.responses import messages as codegen_messages
    from vkbottle_types.responses.messages import MessagesSendPeerIdsResponse

    namespace = {
        **vars(codegen_objects),
        **vars(codegen_messages),
    }

    item_model = codegen_objects.MessagesSendUserIdsResponseItem
    base_response_model = codegen_messages.MessagesSendUserIdsResponse

    # The item itself contains a forward reference to BaseMessageError.
    item_model.model_rebuild(force=True, _types_namespace=namespace)
    base_response_model.model_rebuild(force=True, _types_namespace=namespace)
    MessagesSendPeerIdsResponse.model_rebuild(
        force=True,
        _types_namespace=namespace,
    )
