from bot import chat_allowed


def test_empty_chat_whitelist_allows_private_and_group_chats(monkeypatch):
    monkeypatch.setattr("bot.ALLOWED_PEER_IDS", [])
    assert chat_allowed(12345, 12345)
    assert chat_allowed(2_000_000_003, 12345)


def test_chat_whitelist_also_restricts_private_messages(monkeypatch):
    monkeypatch.setattr("bot.ALLOWED_PEER_IDS", [2_000_000_003, 12345])
    assert chat_allowed(2_000_000_003, 12345)
    assert chat_allowed(12345, 12345)
    assert not chat_allowed(67890, 67890)
    assert not chat_allowed(2_000_000_004, 67890)
