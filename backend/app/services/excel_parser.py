"""
Парсинг Excel-файлов с данными по хвостам обогащения.

Файлы организаторов содержат три типа данных на одном листе:
материальный баланс поступившего сырья и отвальных хвостов,
гранулометрический состав хвостов по классам крупности,
минералогическую форму потерь металла внутри каждого класса крупности.

Прямое построчное преобразование строк таблицы в факты дает
бессмысленные записи, поскольку структура таблицы неоднородна и содержит
служебные строки, разделители секций и проверочные суммы. Вместо этого
модуль собирает данные в связный текст на естественном языке, который
затем передается в тот же LLM-пайплайн извлечения фактов, что используется
для PDF документов. Это позволяет переиспользовать существующую логику
и промпты без создания отдельного специализированного парсера.
"""

import openpyxl
from pathlib import Path


def _clean_value(value, decimals: int = 2):
    """Приводит числовое значение к читаемому виду, отбрасывая
    избыточную точность и служебные значения ошибок формул."""
    if value is None:
        return None
    if isinstance(value, str):
        if value.startswith("#"):
            return None
        return value
    if isinstance(value, (int, float)):
        return round(value, decimals)
    return value


def parse_tailings_excel(file_path: Path) -> str:
    """
    Преобразует Excel-файл с данными по хвостам в текстовое описание.

    Ищет три характерных раздела по ключевым словам в первом столбце
    с данными: материальный баланс (строки "Поступило", "Отвальные хвосты"),
    гранулометрический состав (строка "Класс крупности"), минералогическая
    форма потерь (строки с классами крупности вида "+71", "-71 + 45").

    Возвращает связный текст, готовый для передачи в промпт извлечения
    фактов, а не структурированные данные напрямую, поскольку качество
    итоговых фактов выше при интерпретации таблицы языковой моделью,
    учитывающей контекст, чем при жестком построчном маппинге.
    """
    workbook = openpyxl.load_workbook(file_path, data_only=True)
    sheet = workbook.active

    rows = list(sheet.iter_rows(values_only=True))

    lines = []
    lines.append(f"Данные материального баланса и состава хвостов обогащения, файл {file_path.name}.")
    lines.append("")

    lines.extend(_extract_material_balance(rows))
    lines.append("")
    lines.extend(_extract_granulometry(rows))
    lines.append("")
    lines.extend(_extract_mineralogy(rows))

    return "\n".join(lines)


def _extract_material_balance(rows: list) -> list[str]:
    """Извлекает раздел материального баланса: поступившее сырье
    и отвальные хвосты с содержанием целевых элементов."""
    lines = ["Материальный баланс переработки:"]

    for row in rows:
        cells = [c for c in row if c is not None]
        if not cells:
            continue

        label = str(cells[0]) if cells else ""

        if any(keyword in label for keyword in ["Шихта руд", "Отвальные хвосты", "Хвосты породные", "Материал пруда"]):
            numeric_cells = [_clean_value(c) for c in cells[1:] if isinstance(c, (int, float))]
            if len(numeric_cells) >= 4:
                mass, elem28_pct, elem28_t, elem29_pct = numeric_cells[0], numeric_cells[1], numeric_cells[2], numeric_cells[3]
                lines.append(
                    f"- {label}: масса {mass} тонн, содержание элемента 28 составляет "
                    f"{elem28_pct} процента ({elem28_t} тонн), содержание элемента 29 "
                    f"составляет {elem29_pct} процента."
                )

    return lines


def _extract_granulometry(rows: list) -> list[str]:
    """Извлекает раздел гранулометрического состава хвостов
    по классам крупности с долей каждого класса и содержанием элементов."""
    lines = ["Гранулометрический состав отвальных хвостов по классам крупности:"]

    size_classes = {"+125", "+71", "-71 + 45", "-45 + 20", "-20 + 10", "-10"}
    in_granulometry_section = False

    for row in rows:
        cells = [c for c in row if c is not None]
        if not cells:
            continue

        label = str(cells[0]).strip() if cells else ""

        if "Класс крупности" in label:
            in_granulometry_section = True
            continue

        if in_granulometry_section and label in size_classes:
            numeric_cells = [_clean_value(c) for c in cells[1:] if isinstance(c, (int, float))]
            if len(numeric_cells) >= 4:
                class_share, elem28_share, elem28_t, elem29_share = numeric_cells[0], numeric_cells[1], numeric_cells[2], numeric_cells[3]
                lines.append(
                    f"- класс крупности {label} мкм: доля класса в общей массе "
                    f"{class_share} процента, доля элемента 28 в потерях "
                    f"{elem28_share} процента ({elem28_t} тонн), доля элемента 29 "
                    f"в потерях {elem29_share} процента."
                )

        if "Итого" in label and in_granulometry_section:
            in_granulometry_section = False

    return lines


def _extract_mineralogy(rows: list) -> list[str]:
    """Извлекает раздел минералогической формы потерь металла:
    в каком минерале или форме теряется элемент внутри каждого
    класса крупности. Эти данные наиболее важны для генерации гипотез,
    поскольку указывают на конкретный механизм потерь."""
    lines = ["Минералогическая форма потерь металла по классам крупности:"]

    mineral_forms = {
        "Раскрытый Pnt/Cp", "Закрытый Pnt/Cp", "Примесь в пирротине",
        "Силикатная форма/Валлериит", "Пирит/Другие Элемент 29 сульфиды", "Миллерит",
    }

    current_size_class = None

    for row in rows:
        cells = [c for c in row if c is not None]
        if not cells:
            continue

        label = str(cells[0]).strip() if cells else ""

        if "мкм" in label and "Доля потерь" not in label:
            current_size_class = label
            continue

        label_clean = label.strip()
        if any(form in label_clean for form in mineral_forms) and current_size_class:
            numeric_cells = [_clean_value(c) for c in cells[1:] if isinstance(c, (int, float))]
            if len(numeric_cells) >= 2:
                elem28_share = numeric_cells[0]
                if elem28_share and elem28_share > 0.5:
                    lines.append(
                        f"- в классе крупности {current_size_class} форма потерь "
                        f"'{label_clean}' составляет {elem28_share} процента потерь элемента 28."
                    )

    return lines
