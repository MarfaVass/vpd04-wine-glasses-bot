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


def get_coordinates(city: str):
    """Геокодинг: город -> (lat, lon) | текст ошибки."""
    if not API_KEY:
        return "[!] Нет ключа OWM_API_KEY в файле .env"
    try:
        response = requests.get(
            GEO_URL,
            params={"q": city, "limit": 1, "lang": "ru", "appid": API_KEY},
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        return NETWORK_FAIL
    if response.status_code == 401:
        return "[!] OpenWeather: ключ невалиден или ещё не активирован"
    if response.status_code != 200:
        return f"[!] OpenWeather код {response.status_code}"
    data = response.json()
    if not data:
        return None  # город не найден
    return data[0]["lat"], data[0]["lon"]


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
    """Город -> (temp_c, description, place) | вежливый текст ошибки.

    Порядок: геокодинг -> погода по координатам; если город не найден
    гео-поиском — пробуем старый endpoint по названию (он подбирает
    ближайший подходящий населённый пункт).

    В гео-ветке отображаем ИМЯ КОТОРОЕ ВВЁЛ ПОЛЬЗОВАТЕЛЬ: поле name
    от OpenWeather у координат бывает странным (ближайшая погодная зона
    вроде «Приднепровье» для Смоленска).
    """
    coordinates = get_coordinates(city)
    if coordinates is None:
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
    if isinstance(coordinates, str):  # строка = текст ошибки
        return coordinates
    weather = get_weather_by_coordinates(*coordinates)
    if isinstance(weather, str):
        return weather
    return (
        weather["main"]["temp"],
        weather["weather"][0]["description"],
        city,
    )


def weather_text(city: str) -> str:
    """Одна строка для бота: город -> «Погода в ..., ...°C, ...»."""
    snapshot = weather_snapshot(city)
    if isinstance(snapshot, str):
        return snapshot
    temp, description, name = snapshot
    return f"🌤 Погода в {name}: {temp}°C, {description}"
