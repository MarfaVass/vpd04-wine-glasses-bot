# -*- coding: utf-8 -*-
"""SQLite-журнал подборов «Бокальчика»: что пользователи выбирали.

Простая надстройка: таблица picks, добавление, чтение последних.
"""

import os
import sqlite3

# Абсолютный путь: база живёт в папке проекта, независимо от текущего каталога
DB_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "wine_picks.db"
)


def _create_table(connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS picks (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            user_id    INTEGER NOT NULL,
            wine_type  TEXT NOT NULL,          -- как записал пользователь
            glass      TEXT NOT NULL,          -- рекомендованный бокал
            occasion   TEXT NOT NULL DEFAULT '--'
        )
        """
    )


def add_pick(user_id: int, wine_type: str, glass: str, occasion: str) -> int:
    """Сохраняет подбор и возвращает его номер."""
    connection = sqlite3.connect(DB_FILE, check_same_thread=False)
    try:
        _create_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO picks (user_id, wine_type, glass, occasion)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, wine_type, glass, occasion),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def latest_picks(limit: int = 5):
    """Возвращает последние подборы (свежие сверху) как кортежи."""
    connection = sqlite3.connect(DB_FILE, check_same_thread=False)
    try:
        _create_table(connection)
        cursor = connection.execute(
            """
            SELECT id, created_at, wine_type, glass, occasion
            FROM picks
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return cursor.fetchall()
    finally:
        connection.close()
