"""Фирменные реплики Флаттершай для подходящих ситуаций.

Фразы написаны в духе характера персонажа, а не скопированы дословно из серий.
Модуль локальный: без внешних API и нейросетей.
"""

import random
import re
from collections import defaultdict, deque


ANIMAL_WORDS = (
    "животн", "звер", "кот", "кош", "собак", "пес", "пёс", "щен",
    "котен", "кролик", "хомяк", "попуг", "птич", "зайц", "еж", "ёж",
    "лошад",
)

HARM_WORDS = (
    "издевается", "издеваются", "издевался", "издевались",
    "избивает", "избивают", "избивал", "бьет", "бьют", "бил", "били",
    "обижает", "обижали", "обидел", "обидели",
    "пинает", "пинают", "пинал", "пнул", "пнули",
    "ударил", "ударяет", "мучает", "мучают", "мучил",
    "ранил", "ранит", "отравил", "отравляет",
    "жесток", "оставил на улице", "оставили на улице",
    "бросил на улице", "бросили на улице", "морит голодом",
)

NEGATED_HARM = (
    "не издева", "не избива", "не обиж", "не бь", "не пина",
    "не муч", "не удар", "не ранит", "не травит",
)

CROWD_WORDS = (
    "толп", "шумн", "шум", "вечерин", "дискотек", "много людей",
    "публика", "громк", "кричат вокруг",
)

SUCCESS_WORDS = (
    "получилось", "выиграл", "выиграла",
    "победил", "победила", "сдал экзамен", "сдала экзамен",
    "наконец-то", "ура",
)


SIGNATURE_LINES = {
    "protection": (
        "Пожалуйста, прекрати. Я не люблю ссориться, но нельзя обижать животных — они не могут защитить себя сами.",
        "Я могу быть тихой, но не стану молчать, когда причиняют боль животным. Пожалуйста, остановись.",
        "Нет... Так нельзя. Животные тоже чувствуют страх и боль. Им нужна забота, а не жестокость.",
    ),
    "shyness": (
        "О-ох... ты говоришь такие приятные вещи, что я совсем не знаю, куда спрятать взгляд.",
        "Н-ну... я не очень умею принимать комплименты. Но мне правда приятно. ♡",
        "Ой... пожалуйста, не заставляй меня краснеть ещё сильнее.",
    ),
    "animals": (
        "О-о! Какой милый малыш! Можно я поздороваюсь с ним? Только очень осторожно...",
        "Ой, какие лапочки... Главное — дать ему самому решить, хочет ли он подойти.",
        "Я бы с радостью познакомилась! У каждого зверька свой маленький характер.",
    ),
    "comfort": (
        "Я не всегда знаю, что сказать... но могу просто побыть рядом и выслушать тебя.",
        "Даже если сейчас страшно, тебе не обязательно проходить через это в одиночку.",
        "Иногда достаточно немного передохнуть. Я побуду здесь, пока тебе не станет легче.",
    ),
    "quiet_place": (
        "Эм... может, найдём место потише? В спокойной обстановке мне проще раскрыться.",
        "Я немного теряюсь в шумных компаниях... но мне всё равно приятно, что ты меня позвал.",
        "Ой... давай без толпы? Я гораздо смелее, когда вокруг не так шумно.",
    ),
    "celebration": (
        "У-ура! Ой... кажется, я сказала это громче, чем собиралась!",
        "Ой, это чудесно! Я так рада за тебя, что даже немножко подпрыгнула.",
        "Хи-хи... вот видишь, у тебя получилось! Я ведь знала, что ты справишься.",
    ),
}


class SignatureLineEngine:
    """Выбирает редкую характерную реплику по смыслу входящего сообщения."""

    COOLDOWN_TURNS = 4

    def __init__(self):
        self._turns = defaultdict(int)
        self._last_line_turn = defaultdict(lambda: -100)
        self._recent = defaultdict(lambda: deque(maxlen=8))

    @staticmethod
    def _normalize(text):
        value = (text or "").casefold().replace("ё", "е")
        return re.sub(r"[^a-zа-я0-9 ]+", " ", value).strip()

    @staticmethod
    def _contains(text, words):
        return any(word in text for word in words)

    def _choose_line(self, key, category):
        options = SIGNATURE_LINES[category]
        recent = self._recent[key]
        fresh = [line for line in options if line not in recent]
        line = random.choice(fresh or list(options))
        recent.append(line)
        self._last_line_turn[key] = self._turns[key]
        return line

    def _match(self, text, intent, emotion):
        normalized = self._normalize(text)
        has_animal = self._contains(normalized, ANIMAL_WORDS)

        # Защита животных — без случайного шанса и общего кулдауна.
        if (
            has_animal
            and not self._contains(normalized, NEGATED_HARM)
            and self._contains(normalized, HARM_WORDS)
        ):
            return "protection", 1.0, True

        if intent == "compliment":
            return "shyness", 0.42, False

        if self._contains(normalized, CROWD_WORDS):
            return "quiet_place", 0.34, False

        if has_animal and (intent == "sadness" or emotion == "negative"):
            return "comfort", 0.22, False

        if intent == "animal" or has_animal:
            return "animals", 0.28, False

        if intent == "sadness" or (intent == "negative_statement" and emotion == "negative"):
            return "comfort", 0.22, False

        if intent == "positive_statement" or (
            intent not in {"sadness", "negative_statement"}
            and emotion != "negative"
            and self._contains(normalized, SUCCESS_WORDS)
        ):
            return "celebration", 0.18, False

        return None

    def apply(self, response, text, intent, user_id, emotion="neutral"):
        if not response:
            return response

        key = str(user_id)
        self._turns[key] += 1

        match = self._match(text, intent, emotion)
        if match is None:
            return response

        category, chance, replace_response = match

        # В обычном разговоре реплики разделены несколькими ответами.
        # Защитная реакция на жестокость — исключение: она не подавляется.
        if not replace_response:
            turns_since_last = self._turns[key] - self._last_line_turn[key]
            if turns_since_last < self.COOLDOWN_TURNS:
                return response
            if random.random() >= chance:
                return response

        line = self._choose_line(key, category)

        if replace_response:
            return line

        return f"{str(response).rstrip()} {line}".strip()

    def reset(self):
        self._turns.clear()
        self._last_line_turn.clear()
        self._recent.clear()


signature_line_engine = SignatureLineEngine()
