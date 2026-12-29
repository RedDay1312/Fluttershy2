"""Small helpers for identifying messages sent by our own VK community."""

from __future__ import annotations


def _field(value, name: str):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def is_own_community_message(message, community_id) -> bool:
    """Return True only for messages sent by this bot's community.

    VK uses negative from_id values for all community accounts. A negative
    value alone is not enough: it must match this bot's own community ID.
    """
    if message is None or community_id is None:
        return False

    from_id = _field(message, "from_id")
    if from_id is None:
        return False

    try:
        expected_from_id = -abs(int(community_id))
        return int(from_id) == expected_from_id
    except (TypeError, ValueError, OverflowError):
        return False
