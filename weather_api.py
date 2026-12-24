# -*- coding: utf-8 -*-
"""Клиент OpenWeather (API-модуль вынесен отдельно от логики бота — требование урока).

Геокодинг город -> координаты + текущая погода. Функции возвращают тексты
или кортежи; все сетевые ошибки и таймауты превращаются в вежливые сообщения,
exception'ы наружу не вылетают.
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("OWM_API_KEY")

GEO_URL = "https://api.openweathermap.org/geo/1.0/direct"
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

TIMEOUT = 10  # секунд
NETWORK_FAIL = "⏳ Что-то пошло не так — сервер погоды не отвечает. Проверю ещё раз через минуту?"

# Простая транслитерация кириллицы: сопоставлять имена в одной азбуке
_CYR_TO_LAT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
})

def _latin(name: str) -> str:
    """Имя для сравнения: нижний регистр + транслит кириллицы."""
    return name.strip().lower().translate(_CYR_TO_LAT)

def _plausible(candidate_name: str, query: str) -> bool:
    """Кандидат правдоподобен, если его имя похоже на запрос по началу."""
    latin_query = _latin(query)
    latin_name = _latin(candidate_name)
    stem = latin_query[:4]
    return bool(stem) and (latin_name.startswith(stem) or stem in latin_name)


def get_coordinates_candidates(city: str):
    """Геокодинг: город -> список кандидат-словарей | текст ошибки | None (не найдено).

    Кандидаты дедуплицированы по (имя, регион, страна) — чтобы два одинаковых
    входа OSM не считались «двумя городами».
    """
    if not API_KEY:
        return "[!] Нет ключа OWM_API_KEY в файле .env"
    try:
        response = requests.get(
            GEO_URL,
            params={"q": city, "limit": 5, "lang": "ru", "appid": API_KEY},
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        return NETWORK_FAIL
    if response.status_code == 401:
        return "[!] OpenWeather: ключ невалиден или ещё не активирован"
    if response.status_code != 200:
        return f"[!] OpenWeather код {response.status_code}"
    data = response.json()
    unique = []
    seen_keys = set()
    for item in data:
        key = (item["name"].strip().lower(), item.get("state") or "", item.get("country") or "")
        if key in seen_keys:
            continue
        seen_keys.add(key)
        if _plausible(item["name"], city):  # отсекаем неродственные попадания OSM
            unique.append(item)
    return unique if unique else None  # None = город не найден


def _weather_by_q(city: str):
    """Фолбэк: старый endpoint по названию — OWM сам подбирает ближайший
    населённый пункт. Возвращает словарь ответа или None."""
    try:
        response = requests.get(
            WEATHER_URL,
            params={"q": city, "units": "metric", "lang": "ru", "appid": API_KEY},
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        return None
    if response.status_code == 200:
        return response.json()
    return None


def get_weather_by_coordinates(latitude: float, longitude: float):
    """Текущая погода: (lat, lon) -> словарь | текст ошибки."""
    try:
        response = requests.get(
            WEATHER_URL,
            params={
                "lat": latitude,
                "lon": longitude,
                "appid": API_KEY,
                "units": "metric",
                "lang": "ru",
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        return NETWORK_FAIL
    if response.status_code != 200:
        return f"[!] OpenWeather код {response.status_code}"
    return response.json()


def weather_snapshot(city: str):
    """Город -> (temp_c, description, place) | ('CHOOSE', кандидаты) | вежливый текст.

    - Один уникальный город -> погода (место = введённое пользователем имя,
      поле name у координат бывает странным: «Приднепровье» для Смоленска).
    - Несколько городов с одинаковым названием -> ('CHOOSE', список кандидатов),
      бот уточнит, какой нужен.
    - Ни одного -> старый endpoint q (подбор ближайшего) или сообщение об ошибке.
    """
    candidates = get_coordinates_candidates(city)
    if isinstance(candidates, str):  # строка = текст ошибки
        return candidates

    if not candidates:
        # Гео не нашёл - пробуем старый endpoint по названию
        fallback = _weather_by_q(city)
        if fallback is not None:
            return (
                fallback["main"]["temp"],
                fallback["weather"][0]["description"],
                fallback["name"],
            )
        return (
            "[!] Не нашёл такой город. Попробуй крупный соседний или напиши его латиницей."
        )

    if len(candidates) == 1:
        coordinates = candidates[0]["lat"], candidates[0]["lon"]
        weather = get_weather_by_coordinates(*coordinates)
        if isinstance(weather, str):
            return weather
        return (
            weather["main"]["temp"],
            weather["weather"][0]["description"],
            city,
        )

    return ("CHOOSE", candidates)


def weather_text(city: str) -> str:
    """Одна строка для бота: город -> «Погода в ..., ...°C, ...»."""
    snapshot = weather_snapshot(city)
    if isinstance(snapshot, str):
        return snapshot
    temp, description, name = snapshot
    return f"🌤 Погода в {name}: {temp}°C, {description}"
