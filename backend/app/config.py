"""
Конфигурация приложения.

llm_provider переключает используемый источник LLM без изменения кода:
"mock" для разработки без API-ключа, "yandex" для рабочего режима
после получения доступа к Yandex AI Studio.

ocr_enabled включает распознавание страниц без текстового слоя через
Yandex Vision OCR. Использует те же llm_api_key и llm_folder_id,
поскольку Vision OCR работает в рамках того же аккаунта Yandex Cloud.
OCR отключен по умолчанию, поскольку добавляет сетевые вызовы и время
обработки, необходимые не для всех документов.

Значения читаются из файла .env в директории backend, либо из
системных переменных окружения, если .env отсутствует или переменная
задана явно перед запуском. Системная переменная имеет приоритет
над значением из .env.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_folder_id: str = ""
    llm_model: str = "yandexgpt/rc"
    ocr_enabled: bool = False


settings = Settings()
