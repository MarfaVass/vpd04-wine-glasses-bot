# -*- coding: utf-8 -*-
"""Точка входа бота «Бокальчик»: python main.py.

Токен из .env; служебные файлы vkbottle (.vkbottle) пишутся в локальную
папку вне OneDrive, иначе синхронизация блокирует запись состояния polling.
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUN_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Bokalchik"
)
os.makedirs(RUN_DIR, exist_ok=True)
os.chdir(RUN_DIR)  # сюда vkbottle сложит .vkbottle/state - без блокировок OneDrive

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(BASE_DIR, ".env"))
TOKEN = os.getenv("VK_BOT_TOKEN")

if not TOKEN:
    sys.exit(
        "\n[!] Нет токена бота.\n"
        "    Впиши VK_BOT_TOKEN в файл .env\n"
        "    (Управление -> Дополнительно -> Работа с API -> LongPoll API)\n"
        "    И включи Типы событий -> Сообщения, иначе бот молчит!"
    )

from bot import create_bot, help_text  # noqa: E402  (импорт после проверки токена)

bot = create_bot(TOKEN)

if __name__ == "__main__":
    print("=" * 50)
    print("Бокальчик запущен: LongPoll (нажми Ctrl+C, чтобы остановить)")
    print(help_text())
    print("=" * 50)
    bot.run_forever()
