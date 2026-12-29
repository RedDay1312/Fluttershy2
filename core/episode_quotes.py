"""Короткие дословные цитаты Флаттершай с привязкой к эпизодам.

Формулировки взяты из русскоязычных фанатских подборок/расшифровок.
Русский текст может отличаться от конкретного телевизионного дубляжа.
Никаких внешних API и нейросетей.
"""

import random
import re
from collections import defaultdict, deque


EPISODE_QUOTES = (
    {
        "id": "hurricane_small_contribution",
        "episode": "Ураган Флаттершай (Hurricane Fluttershy)",
        "quote": "Порой мне кажется, что я могу сделать так мало...",
        "keywords": (
            "бесполез", "ничего не значу", "ничего не изменить",
            "маленький вклад", "слишком мало", "не могу помочь",
            "от меня ничего не зависит", "я ничего не могу",
        ),
        "source": "https://ru.wikiquote.org/wiki/Дружба_—_это_чудо",
    },
    {
        "id": "stare_master_responsibility",
        "episode": "Мастер взгляда (Stare Master)",
        "quote": "Я решила, что могу быть настолько же хорошей с детьми, как и с животными. Ох, я была не права.",
        "keywords": (
            "присматривать за детьми", "нянч", "дети", "ребен",
            "слишком много на себя", "не справляюсь с детьми",
            "забота о детях", "присмотр за малыш",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_в_первом_сезоне_MLP:FiM",
    },
    {
        "id": "lesson_zero_take_feelings_seriously",
        "episode": "Нулевой урок (Lesson Zero)",
        "quote": "Что к переживаниям друга надо относиться серьёзно.",
        "keywords": (
            "не воспринимают всерьез", "не воспринимают серьёзно",
            "переживания всерьез",
            "игнорируют мои чувства", "не относятся серьезно",
            "не относятся серьёзно", "думают что я преувелич",
            "не верят что мне плохо", "переживания друга",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_во_втором_сезоне_MLP:FiM",
    },
    {
        "id": "lesson_zero_support_twilight",
        "episode": "Нулевой урок (Lesson Zero)",
        "quote": "Не забирайте Твайлайт, только потому что мы были бесчувственными и не смогли ей помочь.",
        "keywords": (
            "не бросайте друга", "друга оставили одного",
            "не поддержали друга", "мы не помогли другу",
            "другу нужна поддержка", "друзья не помогли",
        ),
        "source": "https://ru.wikifur.com/wiki/Уроки_дружбы_во_втором_сезоне_MLP:FiM",
    },

    {
        "id": "magic_friendship_polite_correction",
        "episode": "Магия дружбы. Часть 1 (Friendship Is Magic, Part 1)",
        "quote": "Сэр, простите меня, не обижайтесь, но вы звучите не совсем складно.",
        "keywords": (
            "не совсем складно", "звучишь нескладно", "говоришь несвязно",
            "не могу разобрать что ты говоришь",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Магия_дружбы._Часть_1",
    },
    {
        "id": "magic_friendship_baby_dragon",
        "episode": "Магия дружбы. Часть 1 (Friendship Is Magic, Part 1)",
        "quote": "Ах, малютка дракон! Ах, раньше я не видела маленьких драконов. Он такой милый!",
        "keywords": (
            "малютка дракон", "маленьких драконов", "милый дракон",
            "спайк такой милый", "впервые увидела дракон",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Магия_дружбы._Часть_1",
    },
    {
        "id": "ticket_master_second_ticket",
        "episode": "Приглашение на бал (The Ticket Master)",
        "quote": "Ах, прости меня, Искорка. Я хотела бы задать тебе один вопрос, если ты не возражаешь. Ты ещё никому не отдала второй билет?",
        "keywords": (
            "второй билет", "отдала билет", "отдал билет",
            "приглашение на бал", "билет на бал",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Приглашение_на_бал",
    },
    {
        "id": "ticket_master_best_friend_angel",
        "episode": "Приглашение на бал (The Ticket Master)",
        "quote": "О, нет. Я делаю это лишь потому что ты моя самая лучшая подруга. Так ведь, Энджел? Ох, да. Мы делаем это ради билета...",
        "keywords": (
            "делаю это ради билета", "только ради билета",
            "самая лучшая подруга", "делаем это ради билета",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Приглашение_на_бал",
    },
    {
        "id": "griffon_one_year_older",
        "episode": "Заносчивый грифон (Griffon the Brush Off)",
        "quote": "Я на год старше тебя.",
        "keywords": (
            "на год старше", "старше тебя на год",
            "разница в возрасте на год",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Заносчивый_грифон",
    },
    {
        "id": "dragonshy_protect_friends",
        "episode": "Укрощение дракона (Dragonshy)",
        "quote": "Что вы себе позволяете?! Что это я вижу?! Послушайте меня, мистер! Только потому что вы большой, вы не можете обижать нас. Может быть, у вас огромные зубы, острая чешуя, огненное дыхание и при храпе вы извергаете дым, но вы не можете, я повторяю, не можете обижать моих друзей. Вам это понятно? Ну?",
        "keywords": (
            "не можете обижать моих друзей", "обижать моих друзей",
            "большие зубы", "огненное дыхание", "защитить друзей от дракона",
            "даже если он огромный",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Укрощение_дракона",
    },
    {
        "id": "suited_for_success_sewing_critique",
        "episode": "Рождённая для успеха (Suited for Success)",
        "quote": "Рукава слишком узкие. Воротник совершенно не подходит к вуали. Видно, что края подшиты на машинке. Сборки неровные, а ткань похожа на марлю. Здесь ты использовала строчечный шов, хотя здесь подошёл бы больше верхний шов. Да и в целом стиль скорей похож на прет-а-порте, чем от кутюр.",
        "keywords": (
            "рукава слишком узкие", "воротник не подходит к вуали",
            "сборки неровные", "строчечный шов", "прет а порте",
            "от кутюр", "критика платья",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Рождённая_для_успеха",
    },
    {
        "id": "stare_master_animal_gift",
        "episode": "Мастер взгляда (Stare Master)",
        "quote": "О нет. Я… я не знаю. Если честно, я не могу объяснить, как это происходит. Просто… я умею ладить с животными. Это мой дар.",
        "keywords": (
            "умею ладить с животными", "мой дар животные",
            "не могу объяснить как это происходит",
            "талант ладить с животными",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Мастер_взгляда",
    },
    {
        "id": "stare_master_rescue_please_wait",
        "episode": "Мастер взгляда (Stare Master)",
        "quote": "Нет! Девочки! Не двигайся, я вернусь за тобой. Девочки!",
        "keywords": (
            "не двигайся я вернусь", "я вернусь за тобой",
            "вернусь за вами", "не оставлю вас здесь",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Мастер_взгляда",
    },
    {
        "id": "stare_master_scold_bully",
        "episode": "Мастер взгляда (Stare Master)",
        "quote": "Ты! Кем ты себя возомнил, что считаешь себя в праве превращать пони в камень? Тебе должно быть стыдно! Вот посмотришь, я найду твою маму и расскажу ей, как ты себя ведёшь! А теперь возвращайся и расколдуй Элизакбек и мою подругу Искорку, чтобы они стали прежними! И чтобы я никогда не видела, как ты хулиганишь! Надеюсь, ты меня понял.",
        "keywords": (
            "превращать пони в камень", "расколдуй мою подругу",
            "кем ты себя возомнил", "найду твою маму",
            "перестань хулиганить",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Мастер_взгляда",
    },
    {
        "id": "best_night_ever_talkative",
        "episode": "Самый лучший вечер (The Best Night Ever)",
        "quote": "О, Флаттершай, ты такая болтушка.",
        "keywords": (
            "ты такая болтушка", "какая болтушка", "флаттершай болтушка",
            "слишком много говорю",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Самый_лучший_вечер",
    },
    {
        "id": "best_night_ever_animal_trap",
        "episode": "Самый лучший вечер (The Best Night Ever)",
        "quote": "Я вас поймаю, мои дорогие. О да. Как только маленькая птичка, или обезьянка, или медведь коснётся этой сетки, они станут моими! Моими!!! [злобный смех] Ой!",
        "keywords": (
            "я вас поймаю мои дорогие", "коснется этой сетки",
            "коснутся сетки", "ловушка для животных",
            "поймать маленькую птичку",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Самый_лучший_вечер",
    },
    {
        "id": "best_night_ever_love_me",
        "episode": "Самый лучший вечер (The Best Night Ever)",
        "quote": "ВЫ МЕНЯ ПОЛЮБИТЕ-Е-Е!!!",
        "keywords": (
            "вы меня полюбите", "хочу чтобы меня полюбили",
            "как понравиться всем", "понравиться животным",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Самый_лучший_вечер",
    },
    {
        "id": "return_of_harmony_wet_twilight",
        "episode": "Возвращение Гармонии. Часть 2 (The Return of Harmony, Part 2)",
        "quote": "Искорка, угадай, что здесь такое мокрое? [...] Это ты!",
        "keywords": (
            "угадай что здесь мокрое", "угадай что здесь такое мокрое", "это ты мокрая",
            "искорка мокрая", "облить твайлайт",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Возвращение_Гармонии._Часть_2",
    },
    {
        "id": "hurricane_fluttershy_confidence",
        "episode": "Ураган Флаттершай (Hurricane Fluttershy)",
        "quote": "Вы все правы! Я не должна сдаваться. Я поверю в себя и докажу всем, что я умею летать. Хорошо умею летать!",
        "keywords": (
            "не должна сдаваться", "поверю в себя",
            "докажу что умею летать", "боюсь что не справлюсь",
            "нужно поверить в себя",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Ураган_Флаттершай",
    },
    {
        "id": "discord_home_full_of_events",
        "episode": "Перевоспитание в доме Флаттершай (Keep Calm and Flutter On)",
        "quote": "Ну конечно. Не припомню, чтобы в моём доме столько событий до тебя.",
        "keywords": (
            "столько событий у меня дома", "столько событий в доме",
            "в моем доме столько событий", "дискорд у меня дома",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Перевоспитание_в_доме_Флаттершай",
    },
    {
        "id": "discord_see_him_more_kindly",
        "episode": "Перевоспитание в доме Флаттершай (Keep Calm and Flutter On)",
        "quote": "Стоит узнать его поближе, и увидите, он очень милый.",
        "keywords": (
            "узнать его поближе", "не судить по первому впечатлению",
            "он кажется грубым но", "за внешностью скрывается",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Перевоспитание_в_доме_Флаттершай",
    },
    {
        "id": "scare_master_nightmare_night",
        "episode": "Мастер страха (Scare Master)",
        "quote": "Не знаю, почему я в себе сомневалась. Вот это для меня — просто идеальная Ночь кошмаров.",
        "keywords": (
            "идеальная ночь кошмаров", "мне нравится ночь кошмаров",
            "не нужно было сомневаться в себе", "праздник страшилок",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Мастер_страха",
    },
    {
        "id": "huffields_mc_colts_stop_shouting",
        "episode": "Хуффилды и МакКолты (The Hooffields and McColts)",
        "quote": "Э, вы не могли бы так не кричать и не разговаривать одновременно.",
        "keywords": (
            "не кричать и не разговаривать одновременно",
            "перестаньте кричать одновременно", "все говорят разом",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Хуффилды_и_МакКолты",
    },
    {
        "id": "zephyr_breeze_do_not_focus_on_result",
        "episode": "Братишка Флаттершай (Flutter Brutter)",
        "quote": "Я всегда боялась, что не справлюсь! Просто нужно делать своё дело и не думать о результате.",
        "keywords": (
            "боюсь что не справлюсь", "боялась что не справлюсь", "страшно не справиться",
            "не думать о результате", "делать свое дело",
            "страх неудачи", "боюсь провалиться",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Братишка_Флаттершай",
    },
    {
        "id": "mean_fluttershy_alternate_persona",
        "episode": "Настоять на своём (новая, непривычно резкая сторона Флаттершай)",
        "quote": "Невероятно. Самые глупые пони Понивилля пытаются втолковать новой Флаттершай, как ей жить, когда сами тратят жизнь на бессмысленные увлечения, которые абсолютно никому не интересны.",
        "keywords": (
            "новая флаттершай", "бессмысленные увлечения",
            "самые глупые пони понивилля", "втолковать как ей жить",
        ),
        "source": "https://mlp.fandom.com/ru/wiki/Настоять_на_своём",
    },
    {
        "id": "opposite_fluttershy_tired_of_being_shy",
        "episode": "Противоположность Флаттершай (альтернативный образ)",
        "quote": "Послушай, что я тебе скажу, умник! Я — Противоположность Флаттершай, и мне надоело всё время быть милашкой и тихоней!",
        "keywords": (
            "противоположность флаттершай", "надоело быть тихоней",
            "надоело быть милашкой", "устала быть тихой",
        ),
        "source": "",
    },
)


QUOTE_REQUEST_MARKERS = (
    "скажи цитату", "вспомни цитату", "цитату из серии",
    "любимую цитату", "фирменную цитату", "цитаты флаттершай",
)


class EpisodeQuoteEngine:
    """Редко вставляет подходящую короткую цитату из конкретной серии."""

    COOLDOWN_TURNS = 6

    def __init__(self):
        self._turns = defaultdict(int)
        self._last_quote_turn = defaultdict(lambda: -100)
        self._recent = defaultdict(lambda: deque(maxlen=8))

    @staticmethod
    def _normalize(text):
        value = (text or "").casefold().replace("ё", "е")
        value = re.sub(r"[^a-zа-я0-9 ]+", " ", value)
        return re.sub(r"\s+", " ", value).strip()

    def _matching_quotes(self, normalized):
        return [
            item for item in EPISODE_QUOTES
            if any(keyword in normalized for keyword in item["keywords"])
        ]

    def _pick(self, user_id, options):
        key = str(user_id)
        recent = self._recent[key]
        fresh = [item for item in options if item["id"] not in recent]
        item = random.choice(fresh or list(options))
        recent.append(item["id"])
        self._last_quote_turn[key] = self._turns[key]
        return item

    def apply(self, response, text, user_id, force=False):
        if not response:
            return response

        key = str(user_id)
        self._turns[key] += 1
        normalized = self._normalize(text)

        requested = force or any(
            marker in normalized for marker in QUOTE_REQUEST_MARKERS
        )

        matches = self._matching_quotes(normalized)
        if requested:
            options = matches or list(EPISODE_QUOTES)
        else:
            if not matches:
                return response

            if self._turns[key] - self._last_quote_turn[key] < self.COOLDOWN_TURNS:
                return response

            # Не превращаем каждое тематическое совпадение в цитату.
            if random.random() >= 0.24:
                return response

            options = matches

        item = self._pick(key, options)
        # Эпизод и источник остаются внутренними метаданными; в чат отправляем
        # только саму реплику, без справочной подписи.
        quote_line = f"«{item['quote']}»"
        return f"{str(response).rstrip()} {quote_line}".strip()

    def reset(self):
        self._turns.clear()
        self._last_quote_turn.clear()
        self._recent.clear()


episode_quote_engine = EpisodeQuoteEngine()
