"""
Скрипт для проверки работоспособности Yandex AI Studio API.

Отправляет минимальный тестовый запрос напрямую через YandexAIStudioClient,
не затрагивая остальной пайплайн приложения. Используется для быстрой
диагностики проблем подключения: неверный ключ, неверный folder_id,
недоступность модели, сетевые ограничения.

Запуск:
  python3 check_yandex_api.py --api-key <ключ> --folder-id <идентификатор>

Либо через переменные окружения:
  export LLM_API_KEY=<ключ>
  export LLM_FOLDER_ID=<идентификатор>
  python3 check_yandex_api.py
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.llm_client import YandexAIStudioClient
from app.services.vision_ocr_client import YandexVisionOcrClient, OcrError


def run_test_request(api_key: str, folder_id: str, model: str) -> bool:
    """
    Отправляет тестовый запрос на извлечение факта из короткого текста.
    Проверяет как само соединение, так и корректность работы
    структурированного вывода JSON Schema.
    """
    print(f"Модель: gpt://{folder_id}/{model}")
    print("Отправка тестового запроса...")

    try:
        client = YandexAIStudioClient(api_key=api_key, folder_id=folder_id, model=model)

        result = client.generate_json(
            system_prompt=(
                "Ты помощник для анализа технической литературы. "
                "Извлеки факт из текста в формате материал, условие, результат."
            ),
            user_prompt="Добавка ксантогената в процесс флотации повышает извлечение меди на 5 процентов.",
            schema_hint="JSON со списком фактов",
            task_type="fact_extraction",
        )

    except Exception as e:
        print(f"\nОшибка при выполнении запроса: {type(e).__name__}")
        print(f"Сообщение: {e}")
        print_diagnostics(e)
        return False

    print("\nЗапрос выполнен успешно.")
    print("Ответ модели:")
    print(result)

    if "facts" not in result:
        print("\nПредупреждение: в ответе отсутствует ожидаемое поле 'facts'.")
        print("Структурированный вывод может работать некорректно для данной модели.")
        return False

    if not result["facts"]:
        print("\nПредупреждение: список фактов пуст. Модель ответила валидным JSON,")
        print("но не извлекла факт из тестового текста. Требуется проверка промпта.")
        return True

    fact = result["facts"][0]
    required_fields = {"material", "condition", "result"}
    missing = required_fields - set(fact.keys())

    if missing:
        print(f"\nПредупреждение: в факте отсутствуют поля: {missing}")
        return False

    print("\nСтруктура ответа корректна, все обязательные поля присутствуют.")
    return True


def print_diagnostics(error: Exception) -> None:
    """Выводит подсказки по типичным ошибкам на основе текста исключения."""
    error_text = str(error).lower()

    print("\nВозможные причины и решения:")

    if "allowlist" in error_text or "network" in error_text:
        print("  - Сетевое ограничение окружения: домен ai.api.cloud.yandex.net заблокирован.")
        print("    Если это происходит не на вашем локальном ноутбуке, а в изолированной")
        print("    среде выполнения кода, запустите проверку на обычном ноутбуке с открытым")
        print("    доступом в интернет.")

    if "401" in error_text or "unauthorized" in error_text or "authentication" in error_text:
        print("  - Неверный API-ключ. Проверьте значение LLM_API_KEY.")
        print("    Ключ должен начинаться с AQV и не содержать лишних пробелов при копировании.")

    if "403" in error_text or "forbidden" in error_text or "permission" in error_text:
        print("  - Ключ не имеет доступа к указанному folder_id, либо AI Studio")
        print("    не активирован в данном каталоге Yandex Cloud.")

    if "404" in error_text or "not found" in error_text:
        print("  - Модель с указанным именем не найдена. Проверьте актуальный список")
        print("    моделей через GET https://ai.api.cloud.yandex.net/v1/models")

    if "proxies" in error_text:
        print("  - Конфликт версий библиотек httpx и openai.")
        print("    Установите: pip install httpx==0.27.2 --break-system-packages")

    if not any(x in error_text for x in ["allowlist", "network", "401", "403", "404", "proxies"]):
        print("  - Неизвестная ошибка, см. полный текст сообщения выше.")


def run_ocr_test(api_key: str, folder_id: str, image_path: str) -> bool:
    """
    Отправляет тестовое изображение на распознавание через Vision OCR.
    Проверяет отдельно от основного API, поскольку Vision OCR требует
    роль ai.vision.user, отличную от роли, используемой для генерации
    текста через AI Studio.
    """
    print(f"Изображение: {image_path}")
    print("Отправка запроса к Vision OCR...")

    try:
        with open(image_path, "rb") as f:
            image_bytes = f.read()
    except FileNotFoundError:
        print(f"\nОшибка: файл {image_path} не найден.")
        return False

    try:
        client = YandexVisionOcrClient(api_key=api_key, folder_id=folder_id)
        text = client.recognize_text(image_bytes, mime_type="PNG")
    except OcrError as e:
        print(f"\nОшибка при выполнении запроса: {e}")
        print_ocr_diagnostics(str(e))
        return False

    print("\nЗапрос выполнен успешно.")
    print("Распознанный текст (первые 300 символов):")
    print(text[:300])

    if not text.strip():
        print("\nПредупреждение: распознанный текст пуст. Проверьте, содержит ли")
        print("изображение читаемый текст, и подходит ли выбранная модель page.")
        return False

    return True


def print_ocr_diagnostics(error_text: str) -> None:
    """Диагностика типичных ошибок Vision OCR."""
    error_lower = error_text.lower()

    print("\nВозможные причины и решения:")

    if "allowlist" in error_lower:
        print("  - Сетевое ограничение окружения: домен ai.api.cloud.yandex.net заблокирован.")
        print("    Запустите проверку на обычном ноутбуке с открытым доступом в интернет.")

    if "403" in error_lower or "forbidden" in error_lower:
        print("  - Ключ не имеет роли ai.vision.user, необходимой для Vision OCR.")
        print("    Это отдельная роль от роли, используемой для AI Studio.")
        print("    Проверьте роли сервисного аккаунта в консоли Yandex Cloud.")

    if "401" in error_lower or "unauthorized" in error_lower:
        print("  - Неверный API-ключ.")

    if not any(x in error_lower for x in ["allowlist", "403", "forbidden", "401", "unauthorized"]):
        print("  - Неизвестная ошибка, см. полный текст сообщения выше.")


def main():
    parser = argparse.ArgumentParser(description="Проверка соединения с Yandex AI Studio API")
    parser.add_argument("--api-key", default=os.getenv("LLM_API_KEY", ""), help="API-ключ Yandex AI Studio")
    parser.add_argument("--folder-id", default=os.getenv("LLM_FOLDER_ID", ""), help="Идентификатор каталога")
    parser.add_argument("--model", default=os.getenv("LLM_MODEL", "yandexgpt/rc"), help="Идентификатор модели")
    parser.add_argument("--test-ocr", metavar="IMAGE_PATH", default=None,
                         help="Путь к изображению для проверки Vision OCR вместо основного теста генерации")
    args = parser.parse_args()

    if not args.api_key:
        print("Ошибка: не указан API-ключ. Передайте --api-key или задайте LLM_API_KEY.")
        sys.exit(1)

    if not args.folder_id:
        print("Ошибка: не указан folder_id. Передайте --folder-id или задайте LLM_FOLDER_ID.")
        sys.exit(1)

    if args.test_ocr:
        print("Проверка соединения с Yandex Vision OCR")
        print("=" * 60)
        success = run_ocr_test(args.api_key, args.folder_id, args.test_ocr)
        print("\n" + "=" * 60)
        if success:
            print("Проверка пройдена. Vision OCR готов к использованию.")
            sys.exit(0)
        else:
            print("Проверка не пройдена, см. диагностику выше.")
            sys.exit(1)

    print("Проверка соединения с Yandex AI Studio")
    print("=" * 60)

    success = run_test_request(args.api_key, args.folder_id, args.model)

    print("\n" + "=" * 60)
    if success:
        print("Проверка пройдена. API готов к использованию в приложении.")
        sys.exit(0)
    else:
        print("Проверка не пройдена, см. диагностику выше.")
        sys.exit(1)


if __name__ == "__main__":
    main()
