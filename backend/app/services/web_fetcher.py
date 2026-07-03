"""
Извлечение текста с веб-страниц для пополнения базы знаний.

Реализован ручной сценарий: пользователь указывает конкретный URL,
система загружает страницу, извлекает основной текстовый контент,
отбрасывая навигацию, рекламу и служебную разметку, после чего текст
проходит через тот же пайплайн извлечения фактов, что и загруженные
документы. Автоматический поиск не реализован, поскольку требует
дополнительной интеграции с поисковым API и усложняет предсказуемость
результата демонстрации.
"""

import requests
from bs4 import BeautifulSoup


REQUEST_TIMEOUT_SECONDS = 15
MAX_CONTENT_LENGTH = 200_000

# заголовки запроса, имитирующие обычный браузер, поскольку часть
# сайтов блокирует запросы без User-Agent как автоматизированные
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


class WebFetchError(Exception):
    """Ошибка при получении или обработке содержимого веб-страницы."""
    pass


def fetch_page_text(url: str) -> tuple[str, str]:
    """
    Загружает страницу по URL и извлекает основной текстовый контент.

    Возвращает кортеж из заголовка страницы и извлеченного текста.
    Удаляет из разметки скрипты, стили, навигационные блоки и футер,
    поскольку эти элементы не несут технического содержания и только
    засоряют контекст, передаваемый в LLM для извлечения фактов.
    """
    try:
        response = requests.get(
            url,
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise WebFetchError(f"Не удалось загрузить страницу: {e}")

    soup = BeautifulSoup(response.content, "html.parser")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else url

    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)

    # схлопывание множественных пустых строк, остающихся после удаления
    # структурных элементов разметки
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    cleaned_text = "\n".join(lines)

    if len(cleaned_text) > MAX_CONTENT_LENGTH:
        cleaned_text = cleaned_text[:MAX_CONTENT_LENGTH]

    if len(cleaned_text) < 100:
        raise WebFetchError(
            "Извлеченный текст слишком короткий, возможно страница "
            "требует авторизации или защищена от автоматического доступа"
        )

    return title, cleaned_text
