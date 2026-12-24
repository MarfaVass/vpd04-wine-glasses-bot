# -*- coding: utf-8 -*-
"""Бот «Бокальчик» ВКонтакте на vkbottle (LongPoll).

Клавиатура-кнопки, хендлеры команд и собственная машина состояний:
подбор бокала, квиз, погодная рекомендация.
"""

import json

from vkbottle import Keyboard, Text
from vkbottle.bot import Bot, Message

from wine import (
    ANTATOMY_TEXT,
    QUIZ_QUESTIONS,
    STARTER_SET_TEXT,
    WINE_TYPES,
    build_glass_text,
    build_quiz_verdict,
    find_wine_type,
    quiz_hint,
    wine_for_weather,
)
import storage
import weather_api

# --- Кнопки -----------------------------------------------------------------

CMD_PICK = "🍷 Подбор бокала"
CMD_QUIZ = "🥂 Квиз «Знаток»"
CMD_WEATHER = "🌤 Вино по погоде"
CMD_LIKEBEZ = "🧭 Ликбез"
CMD_SET = "🛒 Стартовый набор"
CMD_HELP = "ℹ️ Помощь"
CMD_CANCEL = "❌ Отмена"

DZEN_CHANNEL = "https://dzen.ru/razborexpert"
VK_COMMUNITY = "https://vk.ru/razborexpert"

START_TEXTS = ["старт", "начать", "Начать"]
HELP_TEXTS = ["помощь", "help", CMD_HELP, "ссылки", "канал"]

# Обычная клавиатура: цепляется ОДИН раз к welcome и живёт в баре чата,
# а сообщения в диалогах идут чистым текстом
BASE_KEYBOARD = (
    Keyboard(inline=False)
    .add(Text(CMD_PICK))
    .add(Text(CMD_QUIZ))
    .row()
    .add(Text(CMD_WEATHER))
    .add(Text(CMD_LIKEBEZ))
    .row()
    .add(Text(CMD_SET))
    .row()
    .add(Text(CMD_HELP))
)

WINE_NAMES = list(WINE_TYPES)
WINE_TYPE_PROMPT_PARTS = [" · ".join(WINE_NAMES[i : i + 2]) for i in range(0, len(WINE_NAMES), 2)]

# Коды стран для читаемых вариантов городов (ISO alpha-2 -> по-русски)
COUNTRY_NAMES = {
    "RU": "Россия", "BY": "Беларусь", "KZ": "Казахстан", "UA": "Украина",
    "ET": "Эфиопия", "GB": "Великобритания", "US": "США", "CA": "Канада",
    "DE": "Германия", "FR": "Франция", "IT": "Италия", "ES": "Испания",
    "CN": "Китай", "JP": "Япония", "TR": "Турция", "AZ": "Азербайджан",
    "UZ": "Узбекистан", "KG": "Кыргызстан", "GE": "Грузия", "AM": "Армения",
    "PL": "Польша", "FI": "Финляндия", "SE": "Швеция", "LV": "Латвия",
    "LT": "Литва", "EE": "Эстония", "MD": "Молдова",
}

CIS_COUNTRIES = {"RU", "BY", "KZ", "UA", "UZ", "KG", "GE", "AM", "AZ", "MD", "TJ", "TM"}

# Популярные субъекты и регионы OSM в английском виде -> по-русски
STATES_RU = {
    "bashkortostan": "Башкортостан",
    "tatarstan": "Татарстан",
    "chuvashia": "Чувашия",
    "udmurtia": "Удмуртия",
    "mordovia": "Мордовия",
    "mari el": "Марий Эл",
    "perm krai": "Пермский край",
    "krasnoyarsk krai": "Красноярский край",
    "krasnodar krai": "Краснодарский край",
    "stavropol krai": "Ставропольский край",
    "kamchatka krai": "Камчатский край",
    "zabaykalsky krai": "Забайкальский край",
    "tyumen oblast": "Тюменская область",
    "sverdlovsk oblast": "Свердловская область",
    "chelyabinsk oblast": "Челябинская область",
    "novosibirsk oblast": "Новосибирская область",
    "omsk oblast": "Омская область",
    "kurgan oblast": "Курганская область",
    "orenburg oblast": "Оренбургская область",
    "samara oblast": "Самарская область",
    "saratov oblast": "Саратовская область",
    "ulyanovsk oblast": "Ульяновская область",
    "volgograd oblast": "Волгоградская область",
    "rostov oblast": "Ростовская область",
    "moscow oblast": "Московская область",
    "leningrad oblast": "Ленинградская область",
    "smolensk oblast": "Смоленская область",
    "volgograd oblast": "Волгоградская область",
    "penza oblast": "Пензенская область",
    "tambov oblast": "Тамбовская область",
    "lipetsk oblast": "Липецкая область",
    "voronezh oblast": "Воронежская область",
    "kursk oblast": "Курская область",
    "belgorod oblast": "Белгородская область",
    "kaluga oblast": "Калужская область",
    "vladimir oblast": "Владимирская область",
    "ivanovo oblast": "Ивановская область",
    "yaroslavl oblast": "Ярославская область",
    "kostroma oblast": "Костромская область",
    "kirov oblast": "Кировская область",
    "nizhny novgorod oblast": "Нижегородская область",
    "arkhangelsk oblast": "Архангельская область",
    "vologda oblast": "Вологодская область",
    "pskov oblast": "Псковская область",
    "novgorod oblast": "Новгородская область",
    "tver oblast": "Тверская область",
    "bryansk oblast": "Брянская область",
    "oryol oblast": "Орловская область",
    "tomsk oblast": "Томская область",
    "irkutsk oblast": "Иркутская область",
    "altai krai": "Алтайский край",
    "north kazakhstan region": "Северо-Казахстанская область",
    "almaty region": "Алматинская область",
    "shymkent city": "Шымкент",
    "amur oblast": "Амурская область",
    "saratov region": "Саратовская область",
}

def display_place(candidate: dict) -> str:
    """Имя кандидата + регион/страна в читаемом виде; для СНГ — всё по-русски."""
    country = candidate.get("country") or ""
    state = (candidate.get("state") or "").strip().lower()
    name = candidate["name"]
    if country in CIS_COUNTRIES:
        # У OWM почти всегда есть русское локализованное имя
        name = (candidate.get("local_names") or {}).get("ru", name)
        # Одинаковые тёзки внутри одной страны различаем регионом
        region = STATES_RU.get(state) or COUNTRY_NAMES.get(country)
    else:
        region = candidate.get("state") or COUNTRY_NAMES.get(country)
    suffix = f" ({region})" if region else ""
    return f"{name}{suffix}"


def _split_rows(names: list[str], per_row: int) -> list[list[str]]:
    """Разбивает имена на строки для inline-клавиатуры."""
    return [names[i : i + per_row] for i in range(0, len(names), per_row)]


def wine_keyboard() -> Keyboard:
    """Inline-выбор вина: 3 кнопки в ряд, отмена в последнем ряду."""
    rows = _split_rows(WINE_NAMES, 3)
    if len(rows[-1]) < 3:
        rows[-1].append(CMD_CANCEL)
    else:
        rows.append([CMD_CANCEL])
    kb = Keyboard(inline=True)
    for index, row in enumerate(rows):
        if index:
            kb.row()
        for label in row:
            kb.add(Text(label))
    return kb


def numbers_keyboard(count: int) -> Keyboard:
    """Inline-выбор цифрой (варианты городов) + отмена."""
    rows = _split_rows([str(number) for number in range(1, count + 1)], 3)
    if len(rows[-1]) < 3:
        rows[-1].append(CMD_CANCEL)
    else:
        rows.append([CMD_CANCEL])
    kb = Keyboard(inline=True)
    for index, row in enumerate(rows):
        if index:
            kb.row()
        for label in row:
            kb.add(Text(label))
    return kb


OCCASION_OPTIONS = ("дома", "в подарок", "пикник")

def occasion_keyboard() -> Keyboard:
    """Inline-выбор повода + отмена."""
    return (
        Keyboard(inline=True)
        .add(Text(OCCASION_OPTIONS[0]))
        .add(Text(OCCASION_OPTIONS[1]))
        .add(Text(OCCASION_OPTIONS[2]))
        .row()
        .add(Text(CMD_CANCEL))
    )


def welcome_text() -> str:
    """Приветствие при старте: что за бот и зачем; кнопки закреплены внизу чата."""
    return (
        "👋 Я «Бокальчик» — бот сообщества «РазборExpert».\n\n"
        "Выберу бокал под твоё любимое вино, подскажу, что налить по погоде "
        "и устрою маленький экзамен на знатока. Кнопки закреплены внизу чата 👆"
    )


def help_text() -> str:
    return (
        "👋 Полезно знать, где про бокалы и вино узнают ещё больше:\n\n"
        f"🍷 Канал эксперта в Дзене — разборы бокалов и вина:\n{DZEN_CHANNEL}\n\n"
        f"🥂 Сообщество «РазборExpert» — много интересного о посуде и всё вокруг неё:\n{VK_COMMUNITY}"
    )


def create_bot(token: str) -> Bot:
    """Собирает бота с хендлерами; отдельно — чтобы импорт не требовал токена."""
    bot = Bot(token)

    # Диалоги в памяти: {user_id: {"flow", "step", "data"}}
    dialogs: dict[int, dict] = {}

    # --- Дедупликация событий: VK иногда пере-доставляет message_new --------
    seen_events: set[tuple[int, int]] = set()

    def is_duplicate(message: Message) -> bool:
        """True, если это событие уже обрабатывали (в пределах окна наблюдения)."""
        key = (message.from_id, message.conversation_message_id or 0)
        if key in seen_events:
            print(f"[dedup] повтор события: user={key[0]} msg={key[1]}")
            return True
        seen_events.add(key)
        if len(seen_events) > 5000:
            seen_events.clear()
        return False

    def log_event(message: Message) -> None:
        print(f"[event] user={message.from_id} msg={message.conversation_message_id} "
              f"text={message.text[:40]!r}")

    def with_dedup(func):
        """Обёртка-декоратор: дубли события не доходят до хендлера."""
        async def wrapper(message: Message) -> None:
            log_event(message)
            if is_duplicate(message):
                return
            await func(message)
        return wrapper

    async def send(message: Message, text: str) -> None:
        await message.answer(text)

    # --- Команды --------------------------------------------------------------

    @bot.on.message(text=[CMD_PICK, "подбор"])
    @with_dedup
    async def start_pick(message: Message) -> None:
        prompt = "\n".join(WINE_TYPE_PROMPT_PARTS)
        dialogs[message.from_id] = {"flow": "wine", "step": 0, "data": {}}
        await message.answer(
            f"Какое вино пьёшь чаще всего? Выбирай кнопку:\n{prompt}",
            keyboard=wine_keyboard(),
        )

    @bot.on.message(text=[CMD_QUIZ, "квиз", "тест"])
    @with_dedup
    async def start_quiz(message: Message) -> None:
        dialogs[message.from_id] = {
            "flow": "quiz",
            "step": 0,
            "data": {"points": 0, "correct": []},
        }
        await message.answer(
            f"{quiz_hint()}\n\n1. {QUIZ_QUESTIONS[0][0]}",
            keyboard=numbers_keyboard(3),
        )

    @bot.on.message(text=[CMD_WEATHER, "погода"])
    @with_dedup
    async def start_weather(message: Message) -> None:
        dialogs[message.from_id] = {"flow": "weather_city", "step": 0, "data": {}}
        await send(message, "О каком городе узнать погоду? По погоде подскажу вино.")

    @bot.on.message(text=[CMD_LIKEBEZ, "ликбез", "анатомия"])
    @with_dedup
    async def send_anatomy(message: Message) -> None:
        await send(message, ANTATOMY_TEXT)

    @bot.on.message(text=[CMD_SET, "набор", "стартовый"])
    @with_dedup
    async def send_starter(message: Message) -> None:
        await send(message, STARTER_SET_TEXT)

    @bot.on.message(text=START_TEXTS)
    @with_dedup
    async def send_welcome(message: Message) -> None:
        await message.answer(welcome_text(), keyboard=BASE_KEYBOARD)

    @bot.on.message(text=HELP_TEXTS)
    @with_dedup
    async def send_help_links(message: Message) -> None:
        await message.answer(help_text(), keyboard=BASE_KEYBOARD)

    @bot.on.message(text=[CMD_CANCEL, "отмена", "стоп", "cancel"])
    @with_dedup
    async def cancel_dialog(message: Message) -> None:
        dialogs.pop(message.from_id, None)
        await send(message, "Ок, отменил. Что дальше?")

    # --- Любой другой текст = ответ на текущий шаг диалога --------------------

    @bot.on.message()
    @with_dedup
    async def dialog_step(message: Message) -> None:
        # Кнопка «Начать» (бар под диалогом) шлёт payload {"command":"start"}
        # и текст «Начать»; payload приходит JSON-строкой - парсим
        payload = message.payload
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                payload = None
        if isinstance(payload, dict) and payload.get("command") == "start":
            await message.answer(welcome_text(), keyboard=BASE_KEYBOARD)
            return

        dialog = dialogs.get(message.from_id)

        if dialog is None:
            await message.answer(
                "Не понял команду. Все мои команды — на кнопках внизу чата 👆"
            )
            return

        if dialog["flow"] == "wine":
            await handle_wine_step(message, dialog)
        elif dialog["flow"] == "quiz":
            await handle_quiz_step(message, dialog)
        elif dialog["flow"] == "weather_city":
            await handle_weather(message, dialog)
        elif dialog["flow"] == "weather_pick":
            await handle_weather_pick(message, dialog)

    # --- Пошаговые диалоги ------------------------------------------------------

    async def handle_wine_step(message: Message, dialog: dict) -> None:
        if dialog["step"] == 0:
            wine_name = find_wine_type(message.text)
            if wine_name is None:
                prompt = "\n".join(WINE_TYPE_PROMPT_PARTS)
                await message.answer(
                    f"Не узнал это вино. Выбери кнопку:\n{prompt}",
                    keyboard=wine_keyboard(),
                )
                return
            dialog["data"]["wine"] = wine_name
            dialog["step"] = 1
            await message.answer("А повод?", keyboard=occasion_keyboard())
            return

        occasion = message.text.strip().lower()
        wine_name = dialog["data"]["wine"]
        data = WINE_TYPES[wine_name]
        storage.add_pick(
            user_id=message.from_id,
            wine_type=wine_name,
            glass=data["glass"],
            occasion=occasion or "--",
        )
        dialogs.pop(message.from_id, None)
        await send(message, build_glass_text(wine_name, occasion))

    async def handle_quiz_step(message: Message, dialog: dict) -> None:
        answer = message.text.strip()
        if answer not in ("1", "2", "3"):
            await message.answer(quiz_hint(), keyboard=numbers_keyboard(3))
            return

        step = dialog["step"]
        correct = QUIZ_QUESTIONS[step][1]
        if int(answer) == correct:
            dialog["data"]["points"] += 1
            dialog["data"]["correct"].append(step + 1)

        if step + 1 < len(QUIZ_QUESTIONS):
            dialog["step"] = step + 1
            prompt = QUIZ_QUESTIONS[dialog["step"]][0]
            await message.answer(f"{dialog['step'] + 1}. {prompt}", keyboard=numbers_keyboard(3))
            return

        dialogs.pop(message.from_id, None)
        right = ", ".join(f"№{n}" for n in dialog["data"]["correct"]) or "—"
        verdict = build_quiz_verdict(dialog["data"]["points"], len(QUIZ_QUESTIONS))
        await send(message, f"Верно отвечены: {right}\n\n{verdict}")

    async def handle_weather(message: Message, dialog: dict) -> None:
        city = message.text.strip()
        await send(message, f"Минуточку, проверяю погоду для «{city}»...")
        snapshot = weather_api.weather_snapshot(city)

        if isinstance(snapshot, tuple) and snapshot[0] == "CHOOSE":
            candidates = snapshot[1]
            dialogs[message.from_id] = {
                "flow": "weather_pick",
                "step": 0,
                "data": {"options": candidates, "city": city},
            }
            variants = "\n".join(
                f"{index}. {display_place(candidate)}"
                for index, candidate in enumerate(candidates, start=1)
            )
            await message.answer(
                f"Я нашёл там и там — уточни, какой «{city}» нужен:\n{variants}",
                keyboard=numbers_keyboard(len(candidates)),
            )
            return

        if isinstance(snapshot, str):  # вежливый текст ошибки от модуля
            dialogs.pop(message.from_id, None)
            await message.answer(snapshot)
            return

        dialogs.pop(message.from_id, None)
        await message.answer(wine_for_weather(*snapshot))

    async def handle_weather_pick(message: Message, dialog: dict) -> None:
        choice = message.text.strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(dialog["data"]["options"]):
            await send(message, "Напиши цифру варианта (1, 2, 3...) или ❌ Отмена")
            return

        candidate = dialog["data"]["options"][int(choice) - 1]
        city = dialog["data"]["city"]
        dialogs.pop(message.from_id, None)
        await send(message, f"Минуточку, проверяю погоду для «{city}»...")
        weather = weather_api.get_weather_by_coordinates(candidate["lat"], candidate["lon"])
        if isinstance(weather, str):
            await message.answer(weather)
            return
        await message.answer(wine_for_weather(weather["main"]["temp"],
                                              weather["weather"][0]["description"],
                                              city))

    return bot
