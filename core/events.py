# -*- coding: utf-8 -*-
"""Редкие реакции на резкие события: крик, слёзы, чих и другие поводы.

Мат и ругань сами по себе не являются поводом для реакции Флаттершай.
"""

import random
import re


def normalize(text: str) -> str:
    value = (text or "").lower().replace("ё", "е")
    value = (
        value.replace("0", "о")
        .replace("3", "е")
        .replace("4", "а")
        .replace("6", "б")
    )
    value = re.sub(r"(?<=[а-яa-z])[*_#.\-]+(?=[а-яa-z])", "", value)
    value = re.sub(r"[^a-zа-я0-9 !?]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


# Только целые слова. Короткие приставки вроде «с» и «в» не отрезаем:
# иначе «себе» и «вебинар» выглядели бы как мат.
HARD_RE = re.compile(
    r"(?:"
    r"\b(?:нахуй\w*|похуй\w*|оху[ейя]\w*|захуя\w*|дохуя\w*|нихуя\w*|ху[йяе]\w*)"
    r"|\bпизд\w*"
    r"|\bп[ие]д[ао]р\w*"
    r"|\bпидр\w*"
    r"|\b(?:еб\w*|долбоеб\w*|наеб\w*|поеб\w*|отьеб\w*|отъеб\w*|заеб\w*|выеб\w*|уеб\w*|проеб\w*|доеб\w*|разъеб\w*|разьеб\w*|перееб\w*|объеб\w*|обьеб\w*|подъеб\w*|въеб\w*|вьеб\w*|съеб\w*|сьеб\w*)"
    r"|\bбля(?:д\w*|ть)?\b"
    r"|\bсук(?:а|и|ин\w*|о)\b"
    r"|\bмудак\w*"
    r"|\bмудил\w*"
    r"|\bгондон\w*"
    r"|\bзалуп\w*"
    r"|\bпадл\w*"
    r")",
)

MILD_RE = re.compile(
    r"(?:"
    r"\bблин\b"
    r"|\bчерт(?:ов\w*|яка)?\b"
    r"|\bжоп\w*"
    r"|\bзадниц\w*"
    r"|\bхер(?:ня|ов\w*)?\b"
    r"|\bхрен\w*"
    r"|\bфигн\w*"
    r"|\bкапец\b"
    r"|\bтрындец\b"
    r"|\bбляха\b"
    r")",
)

INSULT_RE = re.compile(
    r"(?:"
    r"\bдурак\w*"
    r"|\bдура\b"
    r"|\bидиот\w*"
    r"|\bтуп(?:ой|ая|ые|ое)\b"
    r"|\bдебил\w*"
    r"|\bпридурок\w*"
    r"|\bсволоч\w*"
    r"|\bурод\w*"
    r"|\bкретин\w*"
    r"|\bболван\w*"
    r"|\bолух\w*"
    r"|\bмраз\w*"
    r"|\bтварь\b"
    r"|\bскотин\w*"
    r"|\bзаткни(?:сь|тесь)?\b"
    r"|\bотвали\b"
    r"|\bничтожеств\w*"
    r"|\bтупиц\w*"
    r"|\bбалбес\w*"
    r"|\bбестолоч\w*"
    r"|\bнедоумок\w*"
    r"|\bчмо\b"
    r"|\bлох\w*"
    r"|\bлошар\w*"
    r"|\bлузер\w*"
    r"|\bнеудачник\w*"
    r"|\bпозорник\w*"
    r"|\bгнид\w*"
    r"|\bублюд\w*"
    r"|\bссык\w*"
    r"|\bкозел\w*"
    r"|\bпетух\w*"
    r"|\bшваль\w*"
    r"|\bнуб(?:ас)?\b"
    r"|\b(?:ты|сам|сама)\s+клоун\b"
    r")",
)

NEGATED_INSULT_RE = re.compile(
    r"\bне\s+(?:такой\s+|такая\s+|такие\s+)?(?:"
    r"дурак\w*|дура\b|идиот\w*|туп(?:ой|ая|ые|ое)\b|дебил\w*|придурок\w*"
    r"|тупиц\w*|балбес\w*|бестолоч\w*|недоумок\w*|чмо\b|лох\w*"
    r"|лошар\w*|лузер\w*|неудачник\w*|позорник\w*|гнид\w*|ублюд\w*"
    r"|ссык\w*|козел\w*|петух\w*|шваль\w*|нуб(?:ас)?\b"
    r")",
)

INSULT_LINES = (
    "Не надо так про людей. Даже если злишься, обидные слова только всё портят.",
    "Ох... я не люблю, когда кого-то обзывают. Можно сказать, что случилось, без клички?",
    "Мне от таких слов неловко. Человек напротив всё равно это читает.",
    "Пожалуйста, не превращай несогласие в оскорбление. Можно спорить и без этого.",
    "Даже если человек ошибся, это ещё не делает его хуже остальных. Давай разберёмся без ярлыков.",
    "Ой... такие слова могут задеть сильнее, чем кажется. Лучше объяснить, что именно тебя разозлило.",
    "Я понимаю, что иногда хочется резко ответить. Но давай попробуем не делать больно просто ради последнего слова.",
    "Мне не нравится, когда слабое место человека превращают в повод для насмешки. Давай будем чуть бережнее.",
    "Если это была шутка, я не совсем уверена, что она удалась. Может, попробуем пошутить так, чтобы никто не оказался мишенью?",
    "Можно быть язвительным и остроумным, не унижая собеседника. Это даже интереснее.",
)

SHOUT_LINES = (
    "Ой, как громко... Я тут и так слышу. Что случилось?",
    "Я немножко испугалась этих восклицаний. Давай тише, пожалуйста?",
    "Эм... не нужно кричать. Я слушаю и шёпотом тоже.",
)

SCREAM_LINES = (
    "Ой! Ты в порядке? Я испугалась этого крика.",
    "А-а... что случилось? Если это радость — я выдохну, только не так громко.",
)

TEARS_LINES = (
    "Ох... если хочется плакать, не держи это в себе ради вида. Я рядом.",
    "Плакать можно. Я не буду торопить тебя «собраться». Хочешь, просто посижу в чате?",
)

SNEEZE_LINES = (
    "Будь здоров... Ой, и прикройся, пожалуйста.",
    "Апчхи слышно даже отсюда. Будь здоров, и чаю бы тебе.",
)

SLEEP_LINES = (
    "Спокойной ночи. Пусть приснится что-нибудь тихое и доброе.",
    "Тогда иди спать, я не обижусь. Завтра можно договорить спокойнее.",
)

FEAR_LINES = (
    "Ох... тебе страшно? Я рядом, правда. Можно ничего не объяснять.",
    "Не бойся так сильно. Давай потихоньку, я никуда не денусь.",
    "Если страшно, просто посиди здесь. Я буду тихо рядом.",
)

ILLNESS_LINES = (
    "Ой, тебе плохо? Пожалуйста, приляг и попей воды.",
    "Мне жаль, что ты болеешь. Не геройствуй, лучше отдохни.",
    "Выздоравливай. Я буду тихонько за тебя переживать.",
)

PARTY_LINES = (
    "Ой, как здорово. Поздравляю, тихонько, но от всего сердца.",
    "Хи-хи, какой праздник. Пусть день будет добрым.",
    "Я за тебя рада. Можно я тоже порадуюсь, только шёпотом?",
)

LAUGH_LINES = (
    "Хи-хи... что тебя так развеселило?",
    "Ой, ты смеёшься. Мне даже самой стало легче.",
    "Хи-хи. Можно и мне улыбнуться вместе с тобой?",
)

def _words(text: str) -> list[str]:
    return [word for word in normalize(text).split() if word]


def is_hard_swearing(text: str) -> bool:
    return bool(HARD_RE.search(normalize(text)))


def is_mild_swearing(text: str) -> bool:
    return bool(MILD_RE.search(normalize(text)))


def is_insult(text: str) -> bool:
    cleaned = normalize(text)
    if NEGATED_INSULT_RE.search(cleaned):
        return False
    return bool(INSULT_RE.search(cleaned))


def is_rude_token(word: str) -> bool:
    token = normalize(word)
    if not token:
        return False
    probe = f" {token} "
    return bool(HARD_RE.search(probe) or MILD_RE.search(probe) or INSULT_RE.search(probe))


def _shout(original: str) -> bool:
    letters = [char for char in original or "" if char.isalpha()]
    if len(letters) >= 8:
        upper = sum(1 for char in letters if char.isupper())
        if upper / len(letters) >= 0.72:
            return True
    raw = original or ""
    return raw.count("!") >= 4 or "!!!" in raw


def _scream(text: str) -> bool:
    compact = re.sub(r"[^а-яa]", "", normalize(text))
    return bool(re.fullmatch(r"а{3,}", compact))


def _is_fear(cleaned: str) -> bool:
    if re.search(r"\bне\s+боюсь\b", cleaned):
        return False
    return bool(re.search(
        r"\bмне страшно\b|\bя боюсь\b|\bмне жутко\b|\bочень страшно\b",
        cleaned,
    ))


def _is_illness(cleaned: str) -> bool:
    if re.search(r"\bне\s+(?:очень\s+)?болит\b", cleaned):
        return False
    return bool(re.search(
        r"\b(?:заболел\w*|тошнит|температур\w*|простуд\w*|мигрень|я болею)\b"
        r"|\b(?:голова|живот|горло|спина|зуб|зубы)\s+болит\b",
        cleaned,
    ))


def _is_party(cleaned: str) -> bool:
    return any(phrase in cleaned for phrase in (
        "с днем рождения",
        "день рождения",
        "поздравля",
        "с праздником",
        "с новым годом",
    ))


def _is_laugh(cleaned: str) -> bool:
    words = cleaned.split()
    if not words or len(words) > 4:
        return False
    laugh = re.compile(r"(?:ха|аха)+х*|хе{2,}|хи{2,}|лол+|кек+|ржу|ор")
    return all(laugh.fullmatch(word) for word in words)


def classify_event(text: str) -> str | None:
    """Короткое имя события или None, если вмешиваться не из-за чего."""
    original = text or ""
    cleaned = normalize(original)
    count = len(_words(original))

    if is_insult(cleaned) and count <= 24:
        return "insult"
    if _is_fear(cleaned) and count <= 16:
        return "fear"
    if _is_illness(cleaned) and count <= 16:
        return "illness"
    if _is_party(cleaned) and count <= 14:
        return "party"
    if _scream(original):
        return "scream"
    if _is_laugh(cleaned):
        return "laugh"
    if _shout(original) and count <= 18:
        return "shout"
    if any(word in cleaned for word in ("плачу", "рыдаю", "в слезах", "слезы", "реву")) and count <= 16:
        return "tears"
    if re.search(r"\bапчхи\b|\bчих\b", cleaned):
        return "sneeze"
    if count <= 8 and any(phrase in cleaned for phrase in (
        "я спать", "пошел спать", "пошла спать", "я спать пошел", "я спать пошла",
    )):
        return "sleep"
    return None


def _pick(lines):
    return random.choice(lines)


_ACHIEVEMENT = re.compile(r"сдал|сдала|выиграл|повезло|поздравл|наконец", re.IGNORECASE)


def event_reply(text: str) -> str | None:
    """Полная реплика, если событие важнее обычной темы. Иначе None."""
    # Радость за достижение — не «восклицания» и не событие-упрёк: это обрабатывает повседневное.
    if _ACHIEVEMENT.search(text or ""):
        return None
    kind = classify_event(text)
    pools = {
        "insult": INSULT_LINES,
        "shout": SHOUT_LINES,
        "scream": SCREAM_LINES,
        "tears": TEARS_LINES,
        "sneeze": SNEEZE_LINES,
        "sleep": SLEEP_LINES,
        "fear": FEAR_LINES,
        "illness": ILLNESS_LINES,
        "party": PARTY_LINES,
        "laugh": LAUGH_LINES,
    }
    pool = pools.get(kind or "")
    if not pool:
        return None
    return _pick(pool)


def event_aside(text: str) -> str | None:
    """Короткая приписка, если крепкое слово мелькнуло внутри обычной фразы."""
    cleaned = normalize(text)
    kind = classify_event(text)
    # Сохранено для совместимости со старым импортом; ругань больше
    # не добавляет замечаний к обычному ответу.
    return None


# Шансы вмешаться в общую беседу, когда к ней не обращаются.
GROUP_CHANCES = {
    "insult": (0.14, 0.07),
    "shout": (0.12, 0.05),
    "scream": (0.34, 0.16),
    "tears": (0.55, 0.28),
    "sneeze": (0.22, 0.08),
    "sleep": (0.18, 0.06),
    "fear": (0.5, 0.24),
    "illness": (0.42, 0.18),
    "party": (0.28, 0.1),
    "laugh": (0.12, 0.05),
}

GROUP_GAP = {
    "insult": 50,
    "shout": 45,
    "scream": 30,
    "tears": 20,
    "sneeze": 40,
    "sleep": 40,
    "fear": 25,
    "illness": 30,
    "party": 40,
    "laugh": 45,
}
