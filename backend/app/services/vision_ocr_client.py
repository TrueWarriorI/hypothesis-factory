"""
Клиент Yandex Vision OCR.

Сервис распознавания текста на изображениях, отдельный от Yandex AI Studio,
но использующий тот же API-ключ и folder_id. Применяется как альтернатива
мультимодальному запросу к LLM для страниц документов без текстового слоя:
сканированные страницы учебников, схемы с подписями, таблицы в виде
изображений.

Выбор между Vision OCR и мультимодальным запросом к LLM (метод
generate_json_from_image в YandexAIStudioClient) зависит от типа
содержимого. Vision OCR быстрее и дешевле для чистого текста
на изображении. LLM с мультимодальным входом лучше подходит для схем,
где важна интерпретация связей между элементами, а не только
распознавание отдельных надписей.
"""

import base64
import json
import requests


REQUEST_TIMEOUT_SECONDS = 30


class OcrError(Exception):
    """Ошибка при выполнении запроса к Vision OCR."""
    pass


class YandexVisionOcrClient:
    """
    Клиент для синхронного распознавания текста через Yandex Vision OCR.

    Синхронный режим выбран вместо асинхронного, поскольку обрабатываются
    отдельные страницы документов, а не массивы файлов. Асинхронный режим
    целесообразен для пакетной обработки большого объема изображений,
    что выходит за рамки текущей задачи.
    """

    ENDPOINT = "https://ai.api.cloud.yandex.net/ocr/v1/recognizeText"

    def __init__(self, api_key: str, folder_id: str):
        self.api_key = api_key
        self.folder_id = folder_id

    def recognize_text(
        self,
        image_bytes: bytes,
        mime_type: str = "PNG",
        language_codes: list[str] | None = None,
        model: str = "page",
    ) -> str:
        """
        Распознает текст на изображении, возвращает полный текст
        в виде единой строки.

        model: page для произвольного печатного текста, table для таблиц,
        handwritten для рукописного текста. Модели table и handwritten
        поддерживают только русский и английский язык.
        """
        if language_codes is None:
            language_codes = ["ru", "en"]

        content_b64 = base64.b64encode(image_bytes).decode("utf-8")

        payload = {
            "mimeType": mime_type,
            "languageCodes": language_codes,
            "model": model,
            "content": content_b64,
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Api-Key {self.api_key}",
            "x-folder-id": self.folder_id,
        }

        try:
            response = requests.post(
                self.ENDPOINT,
                headers=headers,
                data=json.dumps(payload),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise OcrError(f"Ошибка запроса к Vision OCR: {e}")

        result = response.json()
        return self._extract_text(result)

    def _extract_text(self, result: dict) -> str:
        """
        Собирает полный текст из иерархической структуры ответа:
        блоки содержат строки, строки содержат слова. Извлекается
        текст на уровне строк, поскольку это дает связный текст
        с сохранением порядка чтения без избыточной детализации
        до отдельных слов.
        """
        try:
            annotation = result["result"]["textAnnotation"]
        except KeyError:
            raise OcrError(f"Неожиданная структура ответа Vision OCR: {result}")

        lines_text = []
        for block in annotation.get("blocks", []):
            for line in block.get("lines", []):
                text = line.get("text", "")
                if text:
                    lines_text.append(text)

        return "\n".join(lines_text)
