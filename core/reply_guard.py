# ============================================================
# FLUTTERSHY — ФИЛЬТР ОТВЕТОВ И ПРОСТЫЕ ТОЧНЫЕ ФАКТЫ
# 1) simple_math_reply: «сколько будет 2+2» отвечаем точно, а не отговоркой.
# 2) guard_reply: последний контрольный пункт перед отправкой. Ловит
#    шаблоны-отговорки и вставки случайного слова из вопроса
#    («Про франции отвечу прямо…», «Голубое… Расскажи, что именно…»).
# ============================================================

import random
import re
from collections import deque
from fractions import Fraction

# Только явные арифметические знаки. Дефис и двоеточие не берём: это даты и время.
_MATH = re.compile(
    r"(?<![\w.:-])(\d+(?:[.,]\d+)?)\s*([+*/x×])\s*(\d+(?:[.,]\d+)?)(?![\w.:-])",
    re.IGNORECASE,
)
_MATH_ASK = re.compile(r"сколько\s+(будет|получится|равно|составит)|посчита|чему\s+равно|=\s*\?")

_BAD = re.compile(
    r"отвечу прямо|не стану отделываться|что именно ты хочешь о этом узнать"
    r"|держу в голове|нет готового ответа|понимаешь\.{3}|если вопрос про"
    r"|«\s*(такое|этом|это|этого|этим|этой|том|такой|этих)\s*»"
    r"|\b(про|насчёт|насчет)\s+(такое|этом|этих|этого|этим)\b"
    r"|голубое\.{3}|не буду выдумывать|я обычно тихо сижу|любимый поворот|ты написал «"
    r"|непросто с «|тебе непросто с «",
    re.IGNORECASE,
)

# Замена неподходящему ответу: берём из общего пула, где нет отговорок.
from core.generic_pool import GENERIC as _GENERIC, without_stalls as _without_stalls

_SAFE = _without_stalls(_GENERIC["unknown"])

# Память на последние фразы: не выдаём одну и ту же отговорку подряд.
_recent_safe = deque(maxlen=5)


def _to_number(raw: str) -> Fraction:
    return Fraction(raw.replace(",", "."))


_WORD_OPS = [
    (re.compile(r"\bразделить на\b|\bделить на\b"), "/"),
    (re.compile(r"\bумножить на\b|\bмножить на\b"), "*"),
    (re.compile(r"\bплюс\b"), "+"),
]


def _equation_reply(low: str) -> str | None:
    """x+2=5 → x = 3 (только для простого линейного вида)."""
    m = re.search(r"x\s*([+-])\s*(\d+)\s*=\s*(\d+)", low)
    if not m:
        return None
    sign, a, b = m.group(1), int(m.group(2)), int(m.group(3))
    value = b - a if sign == "+" else b + a
    return f"Получается x = {value}."


def simple_math_reply(text: str) -> str | None:
    """Точный ответ на простой пример: «сколько будет 2+2?»."""

    low = (text or "").lower()

    equation = _equation_reply(low)
    if equation:
        return equation

    for pattern, symbol in _WORD_OPS:
        low = pattern.sub(symbol, low)

    match = _MATH.search(low)
    if not match:
        return None

    a, op, b = match.groups()
    try:
        x, y = _to_number(a), _to_number(b)
    except (ValueError, ZeroDivisionError):
        return None

    if op == "+":
        result = x + y
    elif op == "-":
        result = x - y
    elif op in ("*", "x", "×"):
        result = x * y
    else:  # деление
        if y == 0:
            return "На ноль делить нельзя, это я точно знаю. Проверь, пожалуйста, пример."
        result = x / y

    if result.denominator == 1:
        shown = str(result.numerator)
        try:
            from num2words import num2words
            if abs(result.numerator) < 1000:
                shown = num2words(result.numerator, lang="ru")
        except ImportError:
            pass
    else:
        shown = f"{float(result):.4g}".replace(".", ",")

    # Отвечаем на явный вопрос, на пример со знаком «=» или на короткий пример
    # без слов. Одного «?» мало: «версия 3-2?» не должна давать «Будет один».
    short_example = len(low.split()) <= 3
    if not _MATH_ASK.search(low) and "=" not in low and not short_example:
        return None

    return random.choice([
        f"Будет {shown}.",
        f"Ой, это же просто! Получится {shown}.",
    ])


_STRIP = re.compile(
    r"\*[^*]{1,60}\*"
    r"|[^.!?]*тебе нравится (тебя|тебе|ты|меня|себя)\?"
    r"|[^.!?]*Ой, какие лапочки[^.!?]*[.!?]?"
    r"|[^.!?]*Главное — дать ему самому решить[^.!?]*[.!?]?"
    r"|[^.!?]*Какой милый малыш[^.!?]*[.!?]?"
    r"|[^.!?]*Ой\.\.\. тебе нравится[^.!?]*\?"
    r"|[^.!?]*тебе нравится [а-яё]+\?"
    r"|[^.!?]*Можно я поздороваюсь[^.!?]*[.!?]?"
    r"|\s+Ой\.\.\.\s*$",
    re.IGNORECASE,
)


def guard_reply(reply: str, intent: str = "unknown") -> str:
    """Заменяет отговорки и нелепые подстановки на нейтральную реплику."""

    if not reply:
        return reply

    # Лишние многоточия и знаки: «.....» → «...», «!..» → «!».
    reply = re.sub(r"\.{4,}", "...", reply)
    reply = re.sub(r"([!?])\.{2,}", r"\1", reply)

    # Убираем сценические ремарки и бессмысленные кусочки, остальное оставляем.
    cleaned = _STRIP.sub("", reply).strip()
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    if cleaned and cleaned != reply:
        reply = cleaned

    if _BAD.search(reply):
        choices = [line for line in _SAFE if line not in _recent_safe] or _SAFE
        line = random.choice(choices)
        _recent_safe.append(line)
        return line

    return reply


def tidy_punctuation(reply: str) -> str:
    """Финальная чистка знаков: «.....» → «...», «!..» → «!», двойные пробелы."""

    if not reply:
        return reply
    reply = re.sub(r"\.{4,}", "...", reply)
    reply = re.sub(r"([!?])\.{2,}", r"\1", reply)
    reply = re.sub(r"[ \t]{2,}", " ", reply)
    return reply.strip()
