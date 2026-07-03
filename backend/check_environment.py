"""
Скрипт проверки готовности окружения перед запуском backend.

Проверяет наличие всех необходимых библиотек, их версии на предмет
совместимости, а также доступность переменных окружения для работы
с Yandex AI Studio. Запускается перед первым стартом сервера, чтобы
не тратить время на диагностику ошибок импорта во время разработки.

Запуск: python3 check_environment.py
"""

import sys
import importlib
import os


# Список проверяемых пакетов: имя пакета для импорта и минимальная
# требуемая версия. Версии сверяются с requirements.txt проекта.
REQUIRED_PACKAGES = [
    ("fastapi", "0.115.0"),
    ("uvicorn", "0.32.0"),
    ("fitz", None),  # PyMuPDF импортируется под именем fitz, версия не проверяется строго
    ("pydantic", "2.9.2"),
    ("pydantic_settings", "2.6.0"),
    ("multipart", None),  # python-multipart импортируется под именем multipart
    ("openai", "1.55.0"),
    ("httpx", "0.27.2"),
    ("reportlab", "4.4.10"),
    ("openpyxl", "3.1.5"),
    ("bs4", None),  # beautifulsoup4 импортируется под именем bs4
    ("requests", None),
]

# Известная проблема совместимости: openai 1.55.0 несовместим с httpx 0.28+
# из-за удаленного в httpx параметра proxies. Проверяем явно, поскольку
# ошибка при несовпадении версий не указывает напрямую на причину.
HTTPX_INCOMPATIBLE_VERSIONS = ["0.28.0", "0.28.1"]


def check_package(import_name: str, min_version: str | None) -> tuple[bool, str]:
    """
    Проверяет доступность пакета и его версию.
    Возвращает флаг успеха и текстовое сообщение с результатом.
    """
    try:
        module = importlib.import_module(import_name)
    except ImportError:
        return False, f"не установлен (pip install {import_name})"

    version = getattr(module, "__version__", None)

    if version is None:
        return True, "установлен, версия не определена"

    if min_version is None:
        return True, f"установлен, версия {version}"

    # простое сравнение версий по кортежам чисел, достаточно для
    # используемых в проекте пакетов без нестандартной нумерации
    def version_tuple(v: str) -> tuple:
        return tuple(int(x) for x in v.split(".")[:3] if x.isdigit())

    if version_tuple(version) < version_tuple(min_version):
        return False, f"установлена версия {version}, требуется не ниже {min_version}"

    return True, f"установлен, версия {version}"


def check_httpx_compatibility() -> tuple[bool, str]:
    """
    Отдельная проверка на известный конфликт версий httpx и openai.
    Ошибка проявляется только во время реального запроса к API,
    поэтому важно поймать ее заранее, а не во время демонстрации.
    """
    try:
        import httpx
    except ImportError:
        return False, "httpx не установлен"

    version = getattr(httpx, "__version__", "")

    if version in HTTPX_INCOMPATIBLE_VERSIONS:
        return False, (
            f"версия httpx {version} несовместима с openai 1.55.0 "
            f"(удален параметр proxies). Установите httpx==0.27.2"
        )

    return True, f"версия {version} совместима с openai"


def check_environment_variables() -> list[tuple[str, bool, str]]:
    """
    Проверяет переменные окружения для подключения к Yandex AI Studio.
    Отсутствие переменных не является ошибкой, если используется
    провайдер mock, поэтому результат носит информационный характер.
    """
    provider = os.getenv("LLM_PROVIDER", "mock")
    api_key = os.getenv("LLM_API_KEY", "")
    folder_id = os.getenv("LLM_FOLDER_ID", "")

    results = []
    results.append(("LLM_PROVIDER", True, provider))

    if provider == "yandex":
        results.append(("LLM_API_KEY", bool(api_key), "задан" if api_key else "не задан, требуется для provider=yandex"))
        results.append(("LLM_FOLDER_ID", bool(folder_id), "задан" if folder_id else "не задан, требуется для provider=yandex"))
    else:
        results.append(("LLM_API_KEY", True, "не требуется при provider=mock"))
        results.append(("LLM_FOLDER_ID", True, "не требуется при provider=mock"))

    return results


def main():
    print("Проверка окружения для backend Фабрики гипотез")
    print("=" * 60)

    print("\nПроверка Python:")
    print(f"  версия {sys.version.split()[0]}")
    if sys.version_info < (3, 11):
        print("  предупреждение: рекомендуется Python 3.11 или новее")

    print("\nПроверка библиотек:")
    all_ok = True
    for import_name, min_version in REQUIRED_PACKAGES:
        ok, message = check_package(import_name, min_version)
        status = "OK" if ok else "ОШИБКА"
        print(f"  [{status}] {import_name}: {message}")
        if not ok:
            all_ok = False

    print("\nПроверка совместимости httpx и openai:")
    ok, message = check_httpx_compatibility()
    status = "OK" if ok else "ОШИБКА"
    print(f"  [{status}] {message}")
    if not ok:
        all_ok = False

    print("\nПроверка переменных окружения:")
    for var_name, ok, message in check_environment_variables():
        status = "OK" if ok else "ПРЕДУПРЕЖДЕНИЕ"
        print(f"  [{status}] {var_name}: {message}")

    print("\n" + "=" * 60)
    if all_ok:
        print("Окружение готово к запуску backend.")
        print("Команда запуска: uvicorn app.main:app --reload --port 8000")
    else:
        print("Обнаружены проблемы, требующие исправления перед запуском.")
        print("Команда установки зависимостей: pip install -r requirements.txt --break-system-packages")
        sys.exit(1)


if __name__ == "__main__":
    main()
