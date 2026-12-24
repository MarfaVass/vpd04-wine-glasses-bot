# -*- coding: utf-8 -*-
"""Бот «Бокальчик» ВКонтакте на vkbottle (LongPoll).

Клавиатура-кнопки, хендлеры команд и собственная машина состояний:
подбор бокала, квиз, погодная рекомендация.
"""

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

START_TEXTS = ["старт", "начать", "помощь", "help", CMD_HELP]

BASE_KEYBOARD = (
    Keyboard(inline=False)
    .add(Text(CMD_PICK))
    .add(Text(CMD_QUIZ))
    .row()
    .add(Text(CMD_WEATHER))
    .add(Text(CMD_LIKEBEZ))
    .add(Text(CMD_SET))
    .row()
    .add(Text(CMD_CANCEL))
    .add(Text(CMD_HELP))
)

WINE_NAMES = list(WINE_TYPES)
WINE_TYPE_PROMPT_PARTS = [" · ".join(WINE_NAMES[i : i + 2]) for i in range(0, len(WINE_NAMES), 2)]


def help_text() -> str:
    return (
        "👋 Я «Бокальчик» — помогаю выбрать бокал под твоё любимое вино.\n\n"
        f"{CMD_PICK} — вино + повод → бокал, объём и температура\n"
        f"{CMD_QUIZ} — 5 вопросов: насколько ты знаток\n"
        f"{CMD_WEATHER} — какое вино налить по погоде\n"
        f"{CMD_LIKEBEZ} — анатомия бокала без снобизма\n"
        f"{CMD_SET} — 4 бокала на старт без переплат\n"
    )


def create_bot(token: str) -> Bot:
    """Собирает бота с хендлерами; отдельно — чтобы импорт не требовал токена."""
    bot = Bot(token)

    # Диалоги в памяти: {user_id: {"flow", "step", "data"}}
    dialogs: dict[int, dict] = {}

    async def send(message: Message, text: str, keyboard=None) -> None:
        await message.answer(text, keyboard=keyboard if keyboard is not None else BASE_KEYBOARD)

    # --- Команды --------------------------------------------------------------

    @bot.on.message(text=[CMD_PICK, "подбор"])
    async def start_pick(message: Message) -> None:
        prompt = "\n".join(WINE_TYPE_PROMPT_PARTS)
        dialogs[message.from_id] = {"flow": "wine", "step": 0, "data": {}}
        await send(
            message,
            f"Какое вино пьёшь чаще всего?\n{prompt}\n\n«{CMD_CANCEL}» — в любой момент",
        )

    @bot.on.message(text=[CMD_QUIZ, "квиз", "тест"])
    async def start_quiz(message: Message) -> None:
        dialogs[message.from_id] = {
            "flow": "quiz",
            "step": 0,
            "data": {"points": 0, "correct": []},
        }
        await send(message, f"{quiz_hint()}\n\n1. {QUIZ_QUESTIONS[0][0]}")

    @bot.on.message(text=[CMD_WEATHER, "погода"])
    async def start_weather(message: Message) -> None:
        dialogs[message.from_id] = {"flow": "weather_city", "step": 0, "data": {}}
        await send(message, "О каком городе узнать погоду? Скажи — подбору вино.")

    @bot.on.message(text=[CMD_LIKEBEZ, "ликбез", "анатомия"])
    async def send_anatomy(message: Message) -> None:
        await send(message, ANTATOMY_TEXT)

    @bot.on.message(text=[CMD_SET, "набор", "стартовый"])
    async def send_starter(message: Message) -> None:
        await send(message, STARTER_SET_TEXT)

    @bot.on.message(text=START_TEXTS)
    async def send_help(message: Message) -> None:
        await send(message, help_text())

    @bot.on.message(text=[CMD_CANCEL, "отмена", "стоп", "cancel"])
    async def cancel_dialog(message: Message) -> None:
        dialogs.pop(message.from_id, None)
        await send(message, "Ок, отменил. Что дальше?")

    # --- Любой другой текст = ответ на текущий шаг диалога --------------------

    @bot.on.message()
    async def dialog_step(message: Message) -> None:
        dialog = dialogs.get(message.from_id)

        if dialog is None:
            await send(message, f"Не понял команду. Вот, что я умею:\n\n{help_text()}")
            return

        if dialog["flow"] == "wine":
            await handle_wine_step(message, dialog)
        elif dialog["flow"] == "quiz":
            await handle_quiz_step(message, dialog)
        elif dialog["flow"] == "weather_city":
            await handle_weather(message, dialog)

    # --- Пошаговые диалоги ------------------------------------------------------

    async def handle_wine_step(message: Message, dialog: dict) -> None:
        if dialog["step"] == 0:
            wine_name = find_wine_type(message.text)
            if wine_name is None:
                prompt = "\n".join(WINE_TYPE_PROMPT_PARTS)
                await send(message, f"Не узнал это вино. Попробуй точнее:\n{prompt}")
                return
            dialog["data"]["wine"] = wine_name
            dialog["step"] = 1
            await send(message, "А повод? (дома / в подарок / пикник)")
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
            await send(message, quiz_hint())
            return

        step = dialog["step"]
        correct = QUIZ_QUESTIONS[step][1]
        if int(answer) == correct:
            dialog["data"]["points"] += 1
            dialog["data"]["correct"].append(step + 1)

        if step + 1 < len(QUIZ_QUESTIONS):
            dialog["step"] = step + 1
            prompt = QUIZ_QUESTIONS[dialog["step"]][0]
            await send(message, f"{dialog['step'] + 1}. {prompt}")
            return

        dialogs.pop(message.from_id, None)
        right = ", ".join(f"№{n}" for n in dialog["data"]["correct"]) or "—"
        verdict = build_quiz_verdict(dialog["data"]["points"], len(QUIZ_QUESTIONS))
        await send(message, f"Верно отвечены: {right}\n\n{verdict}")

    async def handle_weather(message: Message, dialog: dict) -> None:
        dialogs.pop(message.from_id, None)
        city = message.text.strip()
        await send(message, f"Смотрю погоду в {city}...")
        snapshot = weather_api.weather_snapshot(city)
        if isinstance(snapshot, str):  # текст ошибки
            await message.answer(snapshot)
            return
        await message.answer(wine_for_weather(*snapshot))

    return bot
