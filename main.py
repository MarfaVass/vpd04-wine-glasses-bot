# -*- coding: utf-8 -*-
"""Точка входа бота «Бокальчик»: python main.py.

Токен берётся из .env (VK_BOT_TOKEN); без токена запуск прекращается
с понятной подсказкой. После старта бот ждёт сообщения через LongPoll.
"""

import os
import sys

from dotenv import load_dotenv

load_dotenv()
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
