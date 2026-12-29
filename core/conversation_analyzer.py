# -*- coding: utf-8 -*-
"""Разбор ситуации в диалоге и ответы, которые держатся за тему и прошлый ход.

Без внешних API: только текущая реплика, недавняя переписка и карточка беседы.
"""

import random
import re

from core.nlp import lemmatize
from core.events import is_rude_token


TOPIC_KEYWORDS = {
    "животные": {
        "животное", "животные", "питомец", "кот", "кошка", "собака", "пес", "щенок",
        "котенок", "кролик", "попугай", "лошадь", "зверек", "енот", "белка", "еж",
        "ёжик", "птица", "рыбка", "хомяк", "котенок", "котёнок", "щенок", "зверь",
    },
    "игры": {
        "игра", "игры", "играть", "играю", "играл", "играла", "гейм", "геймплей",
        "прохождение", "сюжет", "персонаж", "террария", "майнкрафт", "скайрим",
        "уровень", "босс",
    },
    "разработка": {
        "код", "кодить", "программирование", "программист", "скрипт", "unity",
        "юнити", "python", "питон", "ошибка", "баг", "бот", "разработка", "проект",
        "сервер", "коммит",
    },
    "творчество": {
        "рисую", "рисовать", "рисунок", "арт", "дизайн", "анимация", "монтаж",
        "видео", "эдит", "обложка", "фото", "фотография",
    },
    "музыка": {
        "музыка", "песня", "песню", "трек", "фонк", "мелодия", "альбом",
        "исполнитель", "слушаю", "плейлист",
    },
    "учеба и работа": {
        "работа", "работаю", "учеба", "учусь", "школа", "универ", "экзамен",
        "задание", "коллега", "начальник", "дедлайн", "пара", "лекция",
    },
    "самочувствие": {
        "устал", "устала", "усталость", "грустно", "плохо", "тревожно", "страшно",
        "одиноко", "рад", "рада", "счастлив", "скучно", "болею", "простуда",
    },
    "еда": {
        "еда", "есть", "ем", "поел", "поела", "готовить", "готовлю", "плов",
        "пицца", "чай", "кофе", "ужин", "завтрак", "обед",
    },
    "погода и улица": {
        "дождь", "снег", "жара", "холодно", "погода", "ветер", "гроза", "улица",
        "парк", "прогулка",
    },
    "сон": {
        "сон", "спать", "бессонница", "уснуть", "проснулся", "проснулась", "ночь",
    },
    "люди и отношения": {
        "друг", "подруга", "парень", "девушка", "ссора", "поругались", "расстались",
        "игнор", "семья", "мама", "папа",
    },
    "планы": {
        "завтра", "планы", "собираюсь", "поеду", "встречу", "выходные",
    },
}

YES = {"да", "ага", "угу", "конечно", "точно", "верно", "ладно", "хорошо", "ок", "окей", "давай"}
NO = {"нет", "неа", "не", "нельзя", "не хочу", "не надо"}
FOLLOWUP_MARKERS = (
    "а ты", "а у тебя", "а сам", "а сама", "почему", "зачем",
    "как именно", "что имеешь в виду", "что ты имеешь в виду",
    "расскажи подробнее", "и что дальше", "а потом", "и как",
)

# Служебные слова, которые не могут быть темой разговора.
WEAK = {
    "это", "этот", "эта", "эти", "тот", "та", "те", "вот", "ну", "типа", "как",
    "что", "кто", "где", "когда", "почему", "зачем", "куда", "откуда", "какой",
    "какая", "какие", "какое", "сколько", "можно", "нужно", "надо", "хотеть",
    "хочу", "мочь", "могу", "знать", "думать", "считаешь", "считать", "мнение",
    "сказать", "рассказать", "говорить", "посоветовать", "выбрать", "просто",
    "очень", "ещё", "еще", "уже", "тоже", "вообще", "сейчас", "сегодня", "вчера",
    "завтра", "тут", "там", "здесь", "тебе", "тебя", "мне", "меня", "тебя",
    "свой", "твой", "мой", "наш", "ваш", "его", "её", "ее", "их", "она", "они",
    "оно", "если", "или", "либо", "потому", "чтобы", "будто", "вроде", "кажеться",
    "казаться", "понять", "поняла", "понял", "иметь", "виду", "имеешь",
    "дальше", "потом", "подробнее", "продолжай", "помнить", "помнишь",
    "помни", "про", "для",
    "без", "под", "над", "при", "обо", "флаттершай", "флатти", "пожалуйста",
    "давай", "ладно", "хорошо", "спасибо", "привет", "пока",
}


def normalize(text):
    text = (text or "").lower().replace("ё", "е")
    return re.sub(r"[^a-zа-я0-9 ]+", " ", text).strip()


def words(text):
    return [word for word in normalize(text).split() if word]


def word_set(text):
    return {word for word in words(text) if len(word) > 2}


def detect_topic(text):
    tokens = word_set(text)
    try:
        tokens |= set(lemmatize(text))
    except Exception:
        pass
    if not tokens:
        return None
    scores = {
        topic: len(tokens & keywords)
        for topic, keywords in TOPIC_KEYWORDS.items()
    }
    topic, score = max(scores.items(), key=lambda item: item[1])
    return topic if score else None


def last_message(history, role=None):
    for item in reversed(history or []):
        if role is None or item.get("role") == role:
            return item
    return None


def focus_word(text):
    """Самое предметное слово реплики в той форме, как его написали."""
    raw_words = words(text)
    if not raw_words:
        return ""
    try:
        lemmas = lemmatize(text)
    except Exception:
        lemmas = raw_words
    best = ""
    best_score = 0
    for surface, lemma in zip(raw_words, lemmas):
        lemma = (lemma or surface).replace("ё", "е")
        if lemma in WEAK or surface in WEAK or len(surface) < 3 or surface.isdigit():
            continue
        if is_rude_token(surface) or is_rude_token(lemma):
            continue
        score = 1 + min(len(surface), 12) / 50
        if any(lemma in keywords or surface in keywords for keywords in TOPIC_KEYWORDS.values()):
            score += 5
        if score >= best_score:
            best_score = score
            best = surface
    return best


def clip(text, limit=72):
    value = re.sub(r"\s+", " ", (text or "")).strip()
    if len(value) <= limit:
        return value
    short = value[:limit].rsplit(" ", 1)[0].rstrip(" .,!?:;")
    return (short or value[:limit]) + "…"


def pick(options):
    return random.choice(options)


def merged_history(history, conversation):
    """История движка диалога, а если её ещё нет — карточка беседы без текущего хода."""
    if history:
        return list(history)
    if not conversation:
        return []
    items = []
    for msg in conversation.get("history") or []:
        items.append({
            "role": msg.get("role") or msg.get("author") or "user",
            "text": msg.get("text") or "",
        })
    if items and items[-1].get("role") == "user":
        items = items[:-1]
    return items


def thread_word(history, conversation, current_text):
    """Тема, которую уже обсуждали, если в текущей реплике её нет."""
    current = focus_word(current_text)
    if current:
        return current
    if conversation:
        topic = conversation.get("current_topic") or ""
        if topic and topic not in WEAK:
            return str(topic)
        recent = conversation.get("recent_topics") or []
        if recent:
            name = recent[0].get("name") if isinstance(recent[0], dict) else recent[0]
            if name:
                return str(name)
    for item in reversed(history or []):
        if item.get("role") != "user":
            continue
        word = focus_word(item.get("text", ""))
        if word:
            return word
    return ""


def analyze_context(text, history):
    """Возвращает только факты, вычисленные из локальной истории."""
    normalized = normalize(text)
    tokens = word_set(text)
    previous_assistant = last_message(history, "assistant")
    previous_user = None

    for item in reversed(history or []):
        if item.get("role") == "user" and normalize(item.get("text", "")) != normalized:
            previous_user = item
            break

    recent_topics = []
    for item in reversed((history or [])[-8:]):
        if item.get("role") == "user":
            topic = detect_topic(item.get("text", ""))
            if topic and topic not in recent_topics:
                recent_topics.append(topic)

    topic = detect_topic(text)
    if not topic and any(marker in normalized for marker in FOLLOWUP_MARKERS):
        topic = recent_topics[0] if recent_topics else None

    return {
        "previous_assistant": previous_assistant,
        "previous_user": previous_user,
        "topic": topic,
        "recent_topics": recent_topics,
        "is_short": len(tokens) <= 5,
        "is_yes": normalized in YES or (len(tokens) <= 3 and bool(tokens & YES)),
        "is_no": normalized in NO or (len(tokens) <= 3 and bool(tokens & {"нет", "неа"})),
        "is_followup": any(marker in normalized for marker in FOLLOWUP_MARKERS),
        "normalized": normalized,
        "focus": focus_word(text),
    }


def _about(word, fallback):
    return f"«{word}»" if word else fallback


def reply_echo(ctx):
    topic = ctx["topic"]
    word = focus_word((ctx["previous_user"] or {}).get("text", "")) or ctx["focus"]
    named = _about(word, "этом")
    by_topic = {
        "животные": [
            f"Я тоже неравнодушна к животным. Если речь про {named}, мне сразу хочется узнать, какой у них характер.",
            f"Про {named} я могла бы слушать долго. Сама я живу рядом с целой компанией зверят, и каждый со своим норовом.",
        ],
        "игры": [
            f"Сама я больше гуляю и играю со зверятами, чем в игры. Но про {named} мне правда любопытно — что тебя там держит?",
            "Я не очень азартная, зато люблю истории. Если тебе это нравится, расскажи, без спойлеров, если не хочешь.",
        ],
        "разработка": [
            f"С кодом я обращаюсь осторожно, как с пугливым зверьком: лучше маленькими шагами. Про {named} расскажешь, на чём ты остановился?",
        ],
        "еда": [
            "Я люблю что-нибудь простое: чай, ягоды, морковку. Если ты про вкусное — я вся внимание, только не слишком остро.",
        ],
        "музыка": [
            "Мне ближе тихие мелодии, под которые не страшно дремать белочкам. А тебе что ближе — громкое или спокойное?",
        ],
        "учеба и работа": [
            "У меня «работа» — это зверята, сад и друзья, которые иногда теряются. Если у тебя день тяжёлый, я не буду торопить.",
        ],
        "погода и улица": [
            "Я люблю выходить, когда не слишком шумно. Дождь, кстати, совсем не враг — если есть тёплый плащ и никуда не надо бежать.",
        ],
        "сон": [
            "Мне тоже иногда трудно уснуть, если я переживаю за кого-нибудь. Тишина и тёплый чай обычно помогают больше, чем уговоры.",
        ],
    }
    if topic in by_topic:
        return pick(by_topic[topic])
    if word:
        return pick([
            f"Если про {named} — я скорее слушатель, чем знаток. Но мне нравится, когда об этом говорят спокойно. А тебе что в этом важнее всего?",
            f"Про {named} я думаю бережно: сначала понять, потом уже советовать. Расскажешь, как ты к этому пришёл?",
        ])
    return pick([
        "Мне нравится спокойная обстановка, прогулки и забота о животных. И ещё когда друзьям рядом становится чуть легче.",
        "Я обычно тихо сижу среди зверят и думаю о мелочах. А если честно — мне интересно, что нравится тебе, не только «а ты».",
    ])


def reply_why(previous_text, word, from_bot=True):
    snippet = clip(previous_text)
    if snippet:
        if from_bot:
            return pick([
                f"Я имела в виду вот эту часть: «{snippet}». Давай разберём её подробнее{', особенно то, что касается ' + _about(word, '') if word else ''}.",
                f"Хм... Я опиралась на свою прошлую реплику: «{snippet}». Что именно в ней хочется уточнить?",
            ])
        return pick([
            f"Ты отвечаешь на фразу «{snippet}». Я не хочу додумывать за другого собеседника, но мы можем разобрать саму мысль. Какая часть тебя смутила?",
            f"Речь о реплике «{snippet}», верно? Лучше не приписывать её автору чужие мотивы. Что именно ты хочешь обсудить?",
        ])
    return "Хороший вопрос. Уточни, к какой именно реплике он относится, чтобы я не гадала."


def reply_yes_no(is_no, word, previous_text):
    hook = f", насчёт {_about(word, '')}" if word else ""
    if is_no:
        return pick([
            f"Хорошо, я не буду настаивать{hook}. Спасибо, что сказал прямо.",
            "Поняла, значит не то. Скажи, в какую сторону смотреть — я подстроюсь.",
            "Ох, ладно. Тогда оставим эту мысль и возьмём ту, которая тебе ближе.",
        ])
    if previous_text:
        return pick([
            f"Хорошо, тогда я тебя поняла{hook}. ♡",
            "Договорились. Если по дороге передумаешь — тоже нормально.",
            f"Принято, поняла, что ты сказал «да»{hook}.",
        ])
    return "Хорошо, я рядом. Можешь продолжать, когда будет удобно."


def reply_continue(word, topic):
    named = word or topic
    if named:
        return pick([
            f"Я слушаю. Что было дальше после того, как всплыло {_about(named, 'это')}? Можно без красивого рассказа, как получится.",
            f"О, не обрывай на {_about(named, 'этом')}. Мне как раз интересно, чем это кончилось.",
            f"Давай по порядку, от {_about(named, 'того места')}. Что случилось сразу после?",
        ])
    return pick([
        "Я вся внимание. Расскажи чуть подробнее — не торопись.",
        "Хорошо, я не перебиваю. Что было самым важным в этой истории?",
    ])


def reply_opinion(word):
    if not word:
        return pick([
            "Мне нужно за что-то зацепиться. О чём именно спросить моё мнение — одним словом?",
            "Я могу сказать, как мне видится, только уточни предмет. Иначе я опять отвечу слишком общо.",
        ])
    return pick([
        f"Ты написал {_about(word, 'это')}. Я думаю так: сначала не навредить и не смеяться над тем, кто слабее. А тебе самому это нравится или скорее беспокоит?",
        f"Если честно про {_about(word, 'это')} — я осторожная. Мне важно, становится ли от этого кому-то теплее. Ты за какую сторону?",
        f"{_about(word, 'Это')}... Звучит живо. Я бы не ставила оценку сразу, а спросила, что ты в этом уже успел увидеть.",
    ])


def reply_advice(word):
    if word:
        return pick([
            f"Про {_about(word, 'это')} я бы не решала за тебя. Маленький шаг: выбери то, после чего тебе не будет стыдно завтра. Какой вариант уже крутится в голове?",
            f"Совет про {_about(word, 'это')} у меня тихий. Не хватай первое, что орёт громче всех. Что для тебя здесь самое доброе — к себе тоже?",
            f"Если дело в {_about(word, 'этом')}, давай сузим: что уже пробовал и что точно не хочешь повторять?",
        ])
    return pick([
        "Я помогу подумать, но мне нужна зацепка. Что выбрать или что уже пошло не так?",
        "Давай без геройства. Скажи, между чем ты застрял — и я скажу, как бы поступила сама.",
    ])


def reply_choice(left, right):
    return pick([
        f"Между «{left}» и «{right}» я бы сначала спросила, где тебе спокойнее. Если выбирать мне — я склонюсь к тому, что добрее и тише, и это скорее «{left}». Но твой день может просить «{right}».",
        f"Ох, выбор. «{left.capitalize()}» греет, «{right}» тоже имеет голос. Я бы взяла первое, если хочется уюта, и второе, если нужно взбодриться. А ты к чему клонишься?",
        f"Я не судья, но скажу по-честному: «{left}» мне ближе. «{right}» я не вычёркиваю — просто спросила бы, зачем он тебе именно сейчас?",
    ])


def reply_clarify(previous_text):
    if previous_text:
        snippet = clip(previous_text)
        return pick([
            f"Ой, прости, я мутно сказала. Вот что я имела в виду: «{snippet}». Какую часть разобрать ещё проще?",
            f"Давай иначе. Я говорила про это: «{snippet}». Если не туда — ткни, где я свернула.",
        ])
    return "Я попробую другими словами. Напиши, какой кусок был непонятным — одно слово тоже сойдёт."


def reply_not_that(word):
    named = f" Не {word}, да?" if word else ""
    return pick([
        f"Ох, значит я не туда пошла.{named} Поправь одним словом, о чём речь на самом деле.",
        "Поняла, это была не та нитка. Я её отпускаю. О чём ты хотел сказать?",
        "Прости, я додумала лишнее. Скажи прямо, и я отвечу уже про это, а не про соседнюю тему.",
    ])


def reply_me_too(word, previous_text):
    if word:
        return pick([
            f"Правда? Тогда мы с тобой на одной стороне, рядом с {_about(word, 'этим')}. Расскажи, как это у тебя устроено.",
            f"Мне приятно, что у нас сходится насчёт {_about(word, 'этого')}. Не обязательно одинаково — просто рядом.",
        ])
    if previous_text:
        return "Я тоже так чувствую, раз ты это подхватил. Хочешь, останемся на этой мысли ещё на одну реплику?"
    return "Я тоже. Скажи только, к чему именно «тоже» — чтобы я не кивнула не туда."


def reply_remember(word, previous_user):
    if previous_user:
        snippet = clip(previous_user)
        return pick([
            f"Вот что было сказано: «{snippet}». Продолжаем{(' с ' + _about(word, '')) if word else ''}?",
            f"Да, ты уже говорил: «{snippet}». Я не хочу делать вид, что чат начался заново.",
        ])
    if word:
        return f"Про {word} я пока держу в голове только то, что ты скажешь сейчас. Напомни одним предложением?"
    return "Расскажи, с какого места продолжить. Так я точно пойму, о чём речь."


def situational_reply(text, history, conversation=None, emotion="neutral"):
    """Ответ, если реплика понятна только вместе с темой или прошлым ходом.

    None — пусть говорит обычный характерный шаблон.
    """
    history = merged_history(history, conversation)
    ctx = analyze_context(text, history)
    normalized = ctx["normalized"]
    tokens = words(text)
    previous = ctx["previous_assistant"]
    previous_raw = str(previous.get("text", "")).strip() if previous else ""
    if not previous_raw and conversation:
        previous_raw = str(conversation.get("last_bot_message") or "").strip()
    previous_user_text = str((ctx["previous_user"] or {}).get("text", "")).strip()
    quoted_message = next(
        (item for item in reversed(history) if item.get("quoted")),
        None,
    )
    word = thread_word(history, conversation, text)
    focus = ctx["focus"]
    asked = previous_raw.endswith(("?", "？")) or bool(
        conversation and conversation.get("pending_question")
    )

    if normalized in {"а ты", "а ты?", "а у тебя", "а у тебя?", "а сам", "а сама", "а сама?"} or normalized in {
        "а ты как", "а у тебя как",
    }:
        return reply_echo(ctx)

    if any(phrase in normalized for phrase in (
        "что имеешь в виду", "что ты имеешь в виду", "не понял", "не поняла",
        "поясни", "в смысле", "я не понял", "я не поняла",
    )):
        return reply_clarify(previous_raw)

    if normalized in {
        "почему", "зачем", "с чего", "с чего ты взяла", "с чего ты взял",
        "почему так", "и почему", "а почему",
    }:
        if quoted_message:
            return reply_why(
                quoted_message.get("text", ""),
                word,
                from_bot=quoted_message.get("role") == "assistant",
            )
        return reply_why(previous_raw or previous_user_text, word, from_bot=bool(previous_raw))

    if any(phrase in normalized for phrase in (
        "не про это", "я не про это", "не то", "ты не поняла", "ты не понял",
        "я не это", "не об этом", "я не это имел", "я не это имела",
    )):
        return reply_not_that(focus or word)

    if normalized.startswith(("я имел в виду", "я имела в виду", "я про ")):
        target = focus or word
        if target:
            return pick([
                f"А, ты про {_about(target, 'это')}. Теперь вижу. Расскажи с этого места, я больше не буду цепляться за старое.",
                f"Поняла: {target}. Давай заново, только уже про это.",
            ])

    if normalized in {"и что дальше", "а потом", "расскажи подробнее", "продолжай", "и дальше", "ну и"}:
        return reply_continue(word, ctx["topic"])

    if ctx["is_short"] and (ctx["is_yes"] or ctx["is_no"]) and (asked or previous_raw):
        return reply_yes_no(ctx["is_no"], word, previous_raw)

    if normalized in {"я тоже", "и я", "у меня тоже", "я также", "аналогично", "взаимно"}:
        return reply_me_too(word, previous_raw or previous_user_text)

    if normalized in {"не знаю", "хз", "без понятия", "понятия не имею", "может быть", "возможно", "наверное"} and ctx["is_short"]:
        hook = f" насчёт {_about(word, '')}" if word else ""
        return pick([
            f"Ничего, можно не знать{hook}. Давай оставим развилку и возьмём то, в чём ты увереннее.",
            "Хм... Тогда не будем притворяться, что ответ уже есть. Что ты точно чувствуешь, даже если решения нет?",
            "Я тоже иногда зависаю на «не знаю». Это не тупик, просто пауза.",
        ])

    if any(phrase in normalized for phrase in ("помнишь", "ты говорила", "ты сказала", "ты писал", "ты писала")):
        return reply_remember(word, previous_user_text)

    if normalized in {"я вернулся", "я вернулась", "я тут", "я снова здесь", "я снова тут"}:
        hook = f" Мы остановились на {word}." if word else ""
        return pick([
            f"О, ты здесь.{hook} Я никуда не делась.",
            f"Рада, что вернулся.{hook} Можно с того же места или совсем с другого.",
        ])

    if any(phrase in normalized for phrase in ("скучаю", "соскучил", "соскучила")):
        return pick([
            "Мне тоже бывает тихо без знакомых голосов. Я здесь, можешь просто посидеть в переписке.",
            "Это тёплое «скучаю». Я его не пропущу мимо. Как ты сейчас, правда?",
        ])

    if "скучно" in normalized or normalized in {"нечем заняться", "скукота"}:
        return pick([
            "Скука иногда просто просит тихого дела, а не шума. Хочешь, я загадаю зверька, или расскажешь, что обычно тебя вытаскивает?",
            "Ох, знаю это чувство. Можно пойти маленьким шагом: чай, окно, одно смешное воспоминание. Что из этого не раздражает?",
            "Я не буду развлекать тебя громко. Но могу послушать, от чего именно скучно — от пустоты или от того, что всё одно и то же?",
        ])

    if any(phrase in normalized for phrase in ("что делаешь", "чем занята", "чем занимаешься", "ты тут", "ты где")):
        return pick([
            "Я на месте: проверяю, все ли зверята спокойны, и читаю чат. А ты откуда пишешь — с дивана или уже на бегу?",
            "Ничего шумного. Сижу, слушаю и иногда теряю ленточку, которую Энджел куда-то дел. Что у тебя сейчас за кадром?",
        ])

    if any(phrase in normalized for phrase in ("что нового", "как жизнь", "че как", "чо как")):
        hook = f" Кроме {word}, если это ещё актуально." if word else ""
        return pick([
            f"У меня тихо и по-хорошему обычно: сад, зверята, иногда чья-то тревога, которую надо придержать.{hook} А у тебя что настоящим новшеством было?",
            "Нового немного, и это даже приятно. Расскажи лучше ты — одна живая деталь, не отчёт.",
        ])

    if " или " in f" {normalized} " and len(tokens) <= 10:
        match = re.search(r"(.{2,32}) или (.{2,32})", normalized)
        if match:
            left = match.group(1).strip()
            right = match.group(2).strip()
            if left and right and left not in WEAK:
                return reply_choice(left, right)

    if any(phrase in normalized for phrase in ("посоветуй", "что выбрать", "как быть", "что делать")):
        return reply_advice(focus or word)

    if any(phrase in normalized for phrase in (
        "что думаешь", "как считаешь", "твое мнение", "как тебе", "что скажешь",
    )):
        return reply_opinion(focus or word)

    if normalized in {"серьёзно", "серьезно", "правда", "да ладно", "не может быть", "ого"}:
        return pick([
            "Серьёзно, насколько я поняла. Если я слишком поверила шутке — моргни, я поправлюсь.",
            "Ого для меня тоже. Это хорошая новость, странная или та, от которой лучше присесть?",
        ])

    if normalized in {"ахах", "ахха", "ахаха", "лол", "кек", "ору", "ржу", "ха", "хаха", "ахахха"}:
        return pick([
            "Хи-хи... Я не сразу поняла, что смешное, но заразилась. Из-за чего именно?",
            "Ой. Если это добрая шутка — я с тобой. Если кого-то задела, я лучше переспрошу.",
        ])

    if normalized in {"понял", "поняла", "ясно", "ясненько", "принято", "ок", "окей", "ладно", "хорошо"} and not asked:
        hook = f" — и это про {_about(word, '')}" if word else ""
        return pick([
            f"Хорошо{hook}. Я на этом не закрываю дверь — можно вернуться.",
            "Принято. Если «ясно» на самом деле «устал объяснять», так и скажи, я упрощу.",
        ])

    if any(phrase in normalized for phrase in ("забей", "забудь", "проехали", "неважно", "не важно")):
        return pick([
            "Хорошо, отпускаю. Не буду докапываться. О чём тогда хочется говорить вместо этого?",
            "Проехали, договорились. Я не стану возвращать эту тему, пока ты сам не позовёшь.",
        ])

    if any(phrase in normalized for phrase in ("болею", "заболел", "заболела", "простуд", "температур", "горло болит")):
        return pick([
            "Ох, поправляйся. Тёплый чай, тишина и не геройствовать — это не лень, это лечение. Есть рядом кто-то, кто может принести воду?",
            "Мне жаль, что ты расклеился. Не читай это как приказ, но правда отдохни. Написать, если станет хуже, тоже можно.",
        ])

    if any(phrase in normalized for phrase in ("не сплю", "не могу уснуть", "бессонниц", "хочу спать", "устал спать")):
        return pick([
            "Если не спится, не надо себя стыдить. Иногда помогает скучная добрая мысль: кто из зверят уже сопит. Тебе сейчас больше нужно уснуть или чтобы тебя послушали?",
            "Сон не обязан приходить по команде. Хочешь, поговорим тихо, пока не начнёт клонить, или лучше я отпущу тебя в темноту?",
        ])

    if any(phrase in normalized for phrase in ("дождь", "снег", "жара", "гроза", "на улице холод", "погода ужас", "льёт", "льет")):
        return pick([
            "Погода сегодня сама по себе персонаж. Я люблю слушать дождь из дома, но если тебе надо куда-то идти — одевайся так, будто я уже волнуюсь.",
            "Улица капризничает. Ты из тех, кто в такую погоду гуляет, или из тех, кто честно остаётся под пледом?",
        ])

    if any(phrase in normalized for phrase in ("боюсь", "мне страшно", "страшно что", "страшно, что", "я в ужасе")):
        scary = focus or word
        hook = f" из-за {scary}" if scary else ""
        return pick([
            f"Страх{hook} — не повод делать вид, что тебя нет. Я рядом. Это уже происходит или пока только в голове?",
            "Ох. Давай уменьшим это до одного конкретного куска, а не до всего сразу. Чего ты боишься в первую минуту?",
        ])

    if any(phrase in normalized for phrase in ("поругал", "поссорил", "мы расстал", "он меня игнор", "она меня игнор", "поругались")):
        return pick([
            "Ссоры оставляют гул даже после тишины. Ты хочешь понять, кто прав, или просто чтобы это перестало саднить?",
            "Мне жаль. Я не буду назначать виноватого с порога. Что было последней фразой, после которой стало плохо?",
        ])

    if "день рождения" in normalized or "днем рождения" in normalized or "днём рождения" in normalized:
        if "у меня" in normalized or "мой" in normalized:
            return pick([
                "Ой, с днём рождения! Пусть день будет тихим ровно настолько, насколько тебе приятно, и шумным ровно там, где ты этого хочешь.",
                "Поздравляю. Я не умею громкие тосты, зато умею искренне радоваться. Что тебе сегодня хочется на самом деле?",
            ])
        return pick([
            "С-спасибо... Я сразу смущаюсь от поздравлений. Но мне очень тепло, правда.",
            "Ой. Спасибо, что вспомнил. Я, наверное, покраснела даже в переписке.",
        ])

    if any(phrase in normalized for phrase in ("у меня получилось", "я смог", "я смогла", "я сдал", "я сдала", "я выиграл", "я выиграла")):
        return pick([
            "Вот это да! Я правда рада. Не уменьшай это до «да ерунда» — хотя бы одну минуту порадуйся.",
            "Я за тебя улыбаюсь. Расскажи, в какой момент ты понял, что получилось?",
        ])

    if any(phrase in normalized for phrase in ("какие планы", "что будешь делать", "что планируешь", "собираюсь завтра")):
        return pick([
            "У меня планы тихие: проверить кормушки и никого не потерять. А у тебя завтра есть что-то, чего ты ждёшь, или только список дел?",
            "Планы я люблю мягкие, с запасом на «вдруг устану». Твой день больше про обязанность или про что-то приятное?",
        ])

    if ctx["is_short"] and ctx["topic"] and ctx["is_followup"]:
        return f"Ты всё ещё про «{ctx['topic']}», да? Я слушаю, рассказывай."

    if (
        previous_user_text
        and normalized
        and normalized == normalize(previous_user_text)
    ):
        return pick([
            "Кажется, это пришло ещё раз. Я всё равно здесь — можешь продолжить следующую мысль, не повторяя.",
            "Я это уже видела. Если мессенджер задвоил, ничего. Если хотел подчеркнуть — я услышала.",
        ])

    if emotion == "negative" and ctx["is_short"] and word and normalized not in YES | NO:
        return pick([
            "Слышу, что тебе непросто. Не обязательно сразу объяснять красиво. Что случилось самым первым?",
            "Ох... звучит тяжело. Я не буду отмахиваться. Хочешь выговориться или чтобы я просто посидела в чате?",
        ])

    if normalized in {"спасибо", "спс", "благодарю"} and (previous_raw or previous):
        hook = f" Если это про {_about(word, '')} — " if word else " "
        return pick([
            f"Ой, пожалуйста!{hook}мне приятно, что от этого стало хоть чуть легче.",
            "Не за что. Я рада, что не прошла мимо.",
        ])

    return None


def contextual_reply(text, history, username="", emotion="neutral", conversation=None):
    """Точечные ответы на реплики, смысл которых зависит от предыдущего хода."""
    del username  # имя подставляет движок диалога, чтобы не дублировать обращение
    return situational_reply(
        text,
        history,
        conversation=conversation,
        emotion=emotion,
    )


def ground_open_reply(text, intent, history, conversation=None, emotion="neutral"):
    """Если вопрос остался без ситуации — ответить про конкретное слово, а не «я подумаю»."""
    if intent != "question":
        return None
    if situational_reply(text, history, conversation, emotion):
        return None
    history = merged_history(history, conversation)
    word = focus_word(text) or thread_word(history, conversation, text)
    if not word:
        return None
    topic = detect_topic(text)
    if topic == "животные":
        return pick([
            f"Про {word} я сразу теплею. У каждого зверька свой нрав, и его лучше спрашивать, а не угадывать. Что тебя в нём зацепило?",
            "Про питомцев мне всегда интересно. Расскажешь, кто у тебя есть?",
        ])
    return pick([
        f"Если вопрос про {_about(word, 'это')}, я не стану отделываться паузой. Мне важно, с какой стороны ты смотришь: это тебе нравится, бесит или просто не даёт покоя?",
        f"Про {word} отвечу прямо, как умею: я за мягкий вариант, пока никто не просит твёрдости. Что ты уже сам об этом решил?",
        f"{word.capitalize()}... Расскажи, что именно ты хочешь о этом узнать?",
    ])
