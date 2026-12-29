import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bot
from core.mlp_conversations import mlp_conversation_engine


def test_no_monologue_about_self_without_question():
    mlp_conversation_engine.reset()
    assert mlp_conversation_engine.respond("Флатти классная", user_id="spam-no-q") is None


def test_question_about_self_is_answered():
    mlp_conversation_engine.reset()
    assert mlp_conversation_engine.respond("Флатти, расскажи о себе", user_id="spam-q") is not None


class _FakeMessages:
    def __init__(self, payload):
        self._payload = payload

    async def get_by_id(self, message_ids):
        return self._payload


class _FakeAPI:
    def __init__(self, payload):
        self.messages = _FakeMessages(payload)


class _FakeMessage:
    def __init__(self, payload, msg_id=7):
        self.id = msg_id
        self.ctx_api = _FakeAPI(payload)


def test_fetch_reply_payload_reads_quoted_message():
    payload = {"items": [{"reply_message": {"from_id": -5, "text": "привет"}}]}
    reply = asyncio.run(bot.fetch_reply_payload(_FakeMessage(payload)))
    assert reply == {"from_id": -5, "text": "привет"}


def test_reply_to_community_is_detected_after_fetch():
    reply = {"from_id": -5, "text": "привет"}
    holder = bot._ReplyHolder(reply)
    assert bot.replied_to_bot(holder, bot_group_id=5) is True
    assert bot.replied_to_bot(holder, bot_group_id=6) is False


def test_fetch_returns_none_without_reply():
    payload = {"items": [{"text": "без цитаты"}]}
    assert asyncio.run(bot.fetch_reply_payload(_FakeMessage(payload))) is None


def test_tag_of_bot_community_is_detected_by_id():
    assert bot.tags_bot("[club241724978|Флаттершай] привет", 241724978) is True


def test_tag_of_other_community_is_not_the_bot():
    assert bot.tags_bot("[club999|Кто-то] привет", 241724978) is False


def test_tag_without_known_group_id_is_not_detected():
    assert bot.tags_bot("[club241724978|Флаттершай] привет", None) is False


def test_plain_text_is_not_a_tag():
    assert bot.tags_bot("Флаттершай привет", 241724978) is False


def test_short_follow_up_after_bot_reply_continues_thread():
    bot.remember_bot_talk("peer-thread", "user-thread")
    assert bot.continues_thread("peer-thread", "user-thread", "а ты?") is True


def test_other_user_is_not_in_thread():
    bot.remember_bot_talk("peer-thread2", "user-a")
    assert bot.continues_thread("peer-thread2", "user-b", "а ты?") is False


def test_long_message_is_not_a_thread_follow_up():
    bot.remember_bot_talk("peer-thread3", "user-long")
    long_text = " ".join(["слово"] * 20)
    assert bot.continues_thread("peer-thread3", "user-long", long_text) is False


def test_no_thread_without_previous_reply():
    assert bot.continues_thread("peer-never", "user-never", "а ты?") is False


def test_bot_spoke_recently_gate():
    bot.remember_bot_spoke("peer-spoke")
    assert bot.bot_spoke_recently("peer-spoke") is True
    assert bot.bot_spoke_recently("peer-never-spoke") is False


def test_math_does_not_fire_on_version_or_date_or_time():
    from core.reply_guard import simple_math_reply
    assert simple_math_reply("версия 3-2?") is None
    assert simple_math_reply("во сколько 10:30?") is None
    assert simple_math_reply("дата 2026-12-29?") is None


def test_math_still_answers_real_questions():
    from core.reply_guard import simple_math_reply
    assert simple_math_reply("сколько будет 2+2?") is not None
    assert simple_math_reply("2+2=?") is not None



def test_proactive_group_thread_is_consumed_by_first_reply():
    bot.remember_bot_talk("peer-proactive", None)
    reply = " ".join(["слово"] * 18)

    assert bot.continues_thread("peer-proactive", "user-a", reply) is True
    assert bot.continues_thread("peer-proactive", "user-b", "а ты?") is False


def test_proactive_group_thread_does_not_consume_long_unrelated_message():
    bot.remember_bot_talk("peer-proactive-long", None)
    unrelated = " ".join(["слово"] * 25)

    assert bot.continues_thread("peer-proactive-long", "user-a", unrelated) is False
    assert bot.continues_thread("peer-proactive-long", "user-b", "а ты?") is True


def test_trace_logging_is_disabled_by_default(monkeypatch, capsys):
    monkeypatch.delenv("FLUTTERSHY_DEBUG", raising=False)

    bot.trace("подробная информация")
    assert capsys.readouterr().out == ""


def test_trace_logging_can_be_enabled(monkeypatch, capsys):
    monkeypatch.setenv("FLUTTERSHY_DEBUG", "1")

    bot.trace("подробная информация")
    assert "[DEBUG] подробная информация" in capsys.readouterr().out
