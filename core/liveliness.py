# ============================================================
# FLUTTERSHY — ЖИВЫЕ РЕАКЦИИ
# Короткие эмоциональные реплики в чате: смех, восторг, благодарность,
# удивление, усталость. Отвечает не на каждое, а с небольшим шансом
# и с кулдауном, чтобы не превращаться в спам.
# Работает правилами, поэтому доступна и без языковой модели.
# ============================================================

import random
import re
import time

REACTION_CHANCE = 0.45
COOLDOWN_SECONDS = 90

_last_reaction_at: dict[str, float] = {}
_last_line: dict[str, str] = {}

# (шаблон, список реплик). Шаблоны — по очищенному тексту (нижний регистр).
REACTIONS = [
    (
        re.compile(r"\b(ахах\w*|хаха\w*|хех\w*|ржу|лол|lol|кек)\b"),
        [
            "Хи-хи... ты меня рассмешил!",
            "Ой, ахаха... мне тоже стало весело!",
            "Хи-хи, как мило. Я немножко засмеялась.",
        ],
    ),
    (
        re.compile(r"\b(ого|вау|ничего себе|офигеть|ух ты|ну ничего себе)\b"),
        [
            "Ого... Ой, я аж вздрогнула от удивления!",
            "Правда? Ничего себе! Расскажешь подробнее?",
        ],
    ),
    (
        re.compile(r"\b(спасибо|спс|благодарю)\b"),
        [
            "Ой, не за что... Мне правда приятно.",
            "Всегда рада помочь! ♡",
        ],
    ),
    (
        re.compile(r"\b(устал\w*|устала|вымотал\w*|вымоталась|не спал\w*|не спала)\b"),
        [
            "Ох... Тебе надо отдохнуть. Может, водички попьёшь и немножко полежишь?",
            "Бедненький... Пусть сегодня будет поспокойнее.",
        ],
    ),
    (
        re.compile(r"\b(класс|круто|супер|ура|наконец|получилось)\b"),
        [
            "Ура! Я так рада за тебя!",
            "Ой, как здорово! Ты молодец.",
        ],
    ),
]


def _cooled_down(key: str, now: float) -> bool:
    last = _last_reaction_at.get(key, 0.0)
    return now - last >= COOLDOWN_SECONDS


try:
    import emoji as _emoji_pkg
except ImportError:
    _emoji_pkg = None

_LAUGH_EMOJI = set("😂🤣😆😄😁😹")
_SAD_EMOJI = set("😢😭😔😞🥺💔")
_EMOJI_LINES = {
    "laugh": ["Хи-хи! Это так смешно, что я тоже улыбаюсь.", "Ой, ты меня рассмешил! ♡"],
    "sad": ["Ох... мне жаль, что тебе грустно. Я рядом.", "Не грусти так сильно. Хочешь рассказать?"],
}


def _emoji_mood(text: str) -> str | None:
    if _emoji_pkg is not None:
        found = set(_emoji_pkg.distinct_emoji_list(text or ""))
    else:
        found = {ch for ch in (text or "") if ord(ch) > 0x1F000}
    if found & _LAUGH_EMOJI:
        return "laugh"
    if found & _SAD_EMOJI:
        return "sad"
    return None


def liveliness_reply(text: str, key: str = "default", rng: random.Random | None = None,
                     chance: float = REACTION_CHANCE, now: float | None = None) -> str | None:
    """Живая реплика на эмоцию в сообщении или None, если не стоит отвечать."""

    rng = rng or random
    now = time.time() if now is None else now

    mood = _emoji_mood(text)
    if mood:
        if not _cooled_down(key, now) or rng.random() > chance:
            return None
        line = rng.choice(_EMOJI_LINES[mood])
        _last_reaction_at[key] = now
        return line

    lowered = (text or "").lower()

    for pattern, lines in REACTIONS:
        if not pattern.search(lowered):
            continue

        if not _cooled_down(key, now):
            return None

        if rng.random() > chance:
            return None

        choices = [line for line in lines if line != _last_line.get(key)] or lines
        line = rng.choice(choices)

        _last_line[key] = line
        _last_reaction_at[key] = now
        return line

    return None
