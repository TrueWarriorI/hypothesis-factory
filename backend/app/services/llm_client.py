"""
Абстракция над LLM-провайдером.

Задача модуля - изолировать остальной код от конкретного провайдера.
На момент написания API-ключ Yandex AI Studio еще не получен, поэтому
реализован интерфейс и заглушка. После получения ключа нужно реализовать
YandexAIStudioClient, ничего не меняя в вызывающем коде.

Все провайдеры, доступные через Yandex AI Studio, заявлены как
OpenAI-совместимые (Responses API или Completions API), поэтому
реализация клиента будет отличаться от OpenAI SDK только базовым URL
и названием модели.
"""

import json
from abc import ABC, abstractmethod
from typing import Optional


class LLMResponseError(Exception):
    """Ошибка при получении или разборе ответа модели.
    Отделена от общих исключений, чтобы вызывающий код мог
    обрабатывать проблемы с ответом модели отдельно от сетевых
    ошибок или ошибок авторизации."""
    pass


class LLMClient(ABC):
    """Общий интерфейс для любого провайдера LLM."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str, schema_hint: str, task_type: str = "generic") -> dict:
        """
        Отправляет запрос модели и возвращает распарсенный JSON-ответ.

        schema_hint - текстовое описание ожидаемой структуры ответа,
        включается в промпт явно, поскольку не все модели одинаково
        надежно работают с параметром response_format.

        task_type - явное указание типа задачи ("fact_extraction" или
        "hypothesis_generation"), используется заглушкой MockLLMClient
        для выбора подходящего синтетического ответа. Реальные клиенты
        параметр игнорируют, поскольку определяют поведение промптом.
        """
        raise NotImplementedError

    @abstractmethod
    def generate_json_from_image(self, system_prompt: str, image_bytes: bytes, schema_hint: str) -> dict:
        """
        Мультимодальный запрос для страниц без текстового слоя
        (схемы, сканы без OCR). Используется как fallback вместо
        отдельного OCR-движка, если качество распознавания LLM выше.
        """
        raise NotImplementedError


class YandexAIStudioClient(LLMClient):
    """
    Клиент для Yandex AI Studio через OpenAI-совместимый Chat Completions API.

    Базовый URL и формат идентификатора модели подтверждены официальной
    документацией Yandex Cloud (aistudio.yandex.ru/docs). Идентификатор
    модели строится в формате gpt://<folder_id>/<model_name>/<version>.

    Структурированный вывод обеспечивается параметром response_format
    типа json_schema, что гарантирует валидный JSON от модели без
    необходимости повторных запросов при ошибках парсинга.
    """

    BASE_URL = "https://ai.api.cloud.yandex.net/v1"

    def __init__(self, api_key: str, folder_id: str, model: str = "yandexgpt/rc"):
        import openai

        self.folder_id = folder_id
        self.model = model
        self.model_uri = f"gpt://{folder_id}/{model}"
        self.client = openai.OpenAI(
            api_key=api_key,
            base_url=self.BASE_URL,
            project=folder_id,
        )

    def _build_json_schema(self, task_type: str) -> dict:
        """
        Строит JSON Schema для структурированного вывода в зависимости
        от типа задачи. Схема соответствует полям, которые парсятся
        в hypothesis_engine.py при разборе ответа модели.
        """
        if task_type == "fact_extraction":
            return {
                "name": "extracted_facts",
                "schema": {
                    "type": "object",
                    "properties": {
                        "facts": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "material": {"type": "string"},
                                    "condition": {"type": "string"},
                                    "result": {"type": "string"},
                                    "raw_quote": {"type": "string"},
                                },
                                "required": ["material", "condition", "result", "raw_quote"],
                            },
                        }
                    },
                    "required": ["facts"],
                },
            }

        # схема для генерации гипотез, используется по умолчанию
        return {
            "name": "generated_hypotheses",
            "schema": {
                "type": "object",
                "properties": {
                    "hypotheses": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "reasoning": {"type": "string"},
                                "mechanism": {"type": "string"},
                                "novelty_score": {"type": "integer", "minimum": 1, "maximum": 10},
                                "risk_score": {"type": "integer", "minimum": 1, "maximum": 10},
                                "value_score": {"type": "integer", "minimum": 1, "maximum": 10},
                                "verification_roadmap": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "step_number": {"type": "integer"},
                                            "description": {"type": "string"},
                                            "required_resources": {"type": "string"},
                                            "success_criteria": {"type": "string"},
                                        },
                                        "required": ["step_number", "description", "required_resources", "success_criteria"],
                                    },
                                },
                            },
                            "required": ["title", "reasoning", "mechanism", "novelty_score", "risk_score", "value_score", "verification_roadmap"],
                        },
                    }
                },
                "required": ["hypotheses"],
            },
        }

    def generate_json(self, system_prompt: str, user_prompt: str, schema_hint: str, task_type: str = "generic") -> dict:
        json_schema = self._build_json_schema(task_type)

        # генерация гипотез требует существенно больше места в ответе,
        # чем извлечение фактов: каждая гипотеза содержит заголовок,
        # обоснование, механизм, источники, три оценки и дорожную карту
        # из нескольких шагов. При недостаточном лимите модель обрывает
        # ответ на середине JSON-строки, что приводит к ошибке парсинга
        max_tokens = 8000 if task_type == "hypothesis_generation" else 4000

        response = self.client.chat.completions.create(
            model=self.model_uri,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=max_tokens,
            response_format={
                "type": "json_schema",
                "json_schema": json_schema,
            },
        )

        content = response.choices[0].message.content

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise LLMResponseError(
                f"Модель вернула незавершенный JSON, вероятно ответ обрезан "
                f"по лимиту токенов. Уменьшите max_hypotheses в запросе "
                f"или увеличьте max_tokens в клиенте. Исходная ошибка: {e}"
            )

    def generate_json_from_image(self, system_prompt: str, image_bytes: bytes, schema_hint: str) -> dict:
        """
        Мультимодальный запрос для страниц без текстового слоя.
        Изображение передается как base64-encoded data URL согласно
        формату OpenAI Chat Completions API для изображений.
        """
        import base64

        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        response = self.client.chat.completions.create(
            model=self.model_uri,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Распознай текст на изображении страницы документа."},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                    ],
                },
            ],
            temperature=0.1,
            max_tokens=4000,
        )

        return {"text": response.choices[0].message.content}


class MockLLMClient(LLMClient):
    """
    Заглушка для разработки и тестирования остального пайплайна
    без доступа к реальной модели. Возвращает синтетические, но
    структурно корректные данные, чтобы backend и frontend можно
    было тестировать независимо от готовности AI-ядра.
    """

    def generate_json(self, system_prompt: str, user_prompt: str, schema_hint: str, task_type: str = "generic") -> dict:
        # тип ответа определяется явным параметром, а не эвристикой
        # по содержимому текста промпта, поскольку промпты могут
        # содержать пересекающиеся термины ("факт" встречается
        # в обоих системных промптах пайплайна)
        if task_type == "fact_extraction":
            return self._mock_facts()
        return self._mock_hypotheses()

    def generate_json_from_image(self, system_prompt: str, image_bytes: bytes, schema_hint: str) -> dict:
        return {"text": "[заглушка распознавания изображения, требуется реальный API-ключ]"}

    def _mock_facts(self) -> dict:
        return {
            "facts": [
                {
                    "material": "сульфидная руда цветных металлов",
                    "condition": "флотация с ксантогенатным собирателем",
                    "result": "повышение извлечения целевого минерала",
                    "raw_quote": "пример извлеченного факта из тестовых данных"
                }
            ]
        }

    def _mock_hypotheses(self) -> dict:
        return {
            "hypotheses": [
                {
                    "title": "Тестовая гипотеза для проверки пайплайна",
                    "reasoning": "Заглушка для проверки контракта данных без реального API",
                    "mechanism": "не определено",
                    "novelty_score": 5,
                    "risk_score": 5,
                    "value_score": 5,
                    "verification_roadmap": []
                }
            ]
        }


def get_llm_client(
    provider: str = "mock",
    api_key: Optional[str] = None,
    folder_id: Optional[str] = None,
    model: str = "yandexgpt/rc",
) -> LLMClient:
    """
    Фабрика клиентов. Единая точка переключения провайдера
    через конфигурацию, без изменения кода сервисов, использующих клиент.
    """
    if provider == "yandex":
        if not api_key or not folder_id:
            raise ValueError("Для провайдера yandex требуются api_key и folder_id")
        return YandexAIStudioClient(api_key=api_key, folder_id=folder_id, model=model)

    if provider == "mock":
        return MockLLMClient()

    raise ValueError(f"Неизвестный провайдер LLM: {provider}")
