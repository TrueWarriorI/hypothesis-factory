"""
Извлечение текста из документов базы знаний.

На практике встретились три формата файлов под расширением .pdf:

1. Обычный текстовый файл в кодировке UTF-8, ошибочно сохраненный
   с расширением .pdf (сигнатура файла не совпадает с %PDF-).
2. ZIP-архив с парами файлов N.jpeg и N.txt на каждую страницу и
   manifest.json с описанием структуры (результат предварительного OCR).
3. Настоящий PDF-файл, который может иметь текстовый слой на части
   страниц и не иметь его на других (сканированные страницы).

Модуль определяет формат по сигнатуре файла и обрабатывает каждый
случай отдельной веткой логики. Реальные файлы организаторов
ожидаются в третьем формате и могут быть большого размера, поэтому
обработка PDF идет постранично без загрузки всего документа в память.
"""

import io
import json
import zipfile
from pathlib import Path
from dataclasses import dataclass, field

import fitz  # PyMuPDF


# Порог длины текста на странице, ниже которого считаем, что текстового
# слоя нет и требуется OCR
MIN_TEXT_LENGTH_PER_PAGE = 50

# Порог размера файла для предупреждения о необходимости постраничной
# обработки с индикацией прогресса на фронтенде
LARGE_FILE_THRESHOLD_MB = 20


@dataclass
class PageContent:
    """Текст одной страницы документа с метаданными."""
    page_number: int
    text: str
    required_ocr: bool = False


@dataclass
class ParsedDocument:
    """Результат разбора документа целиком."""
    total_pages: int
    pages: list[PageContent] = field(default_factory=list)
    format_detected: str = "unknown"

    def full_text(self) -> str:
        """Собирает текст всех страниц в единую строку с разделителями."""
        return "\n\n".join(p.text for p in self.pages if p.text.strip())


def detect_format(file_path: Path) -> str:
    """
    Определяет реальный формат файла по сигнатуре первых байтов,
    а не по расширению, поскольку расширение может не соответствовать
    содержимому.

    Docx файлы имеют ту же сигнатуру ZIP-архива, что и внутренние
    контейнеры с готовым OCR, используемые в этом проекте, поэтому
    docx проверяется отдельно по наличию характерного внутреннего
    файла word/document.xml, до общей проверки на zip_container.
    """
    with open(file_path, "rb") as f:
        header = f.read(8)

    if header.startswith(b"%PDF-"):
        return "pdf"

    if header.startswith(b"PK\x03\x04"):
        if _is_docx(file_path):
            return "docx"
        return "zip_container"

    # проверка сигнатур распространенных форматов изображений
    if header.startswith(b"\xff\xd8\xff"):
        return "image_jpeg"
    if header.startswith(b"\x89PNG"):
        return "image_png"

    # если начинается с печатаемых символов UTF-8, считаем обычным текстом
    try:
        header.decode("utf-8")
        return "plain_text"
    except UnicodeDecodeError:
        return "unknown"


def _is_docx(file_path: Path) -> bool:
    """Проверяет, содержит ли ZIP-архив характерный для docx внутренний файл."""
    try:
        with zipfile.ZipFile(file_path, "r") as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def parse_plain_text(file_path: Path) -> ParsedDocument:
    """Разбор файла, который на самом деле является обычным текстом."""
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    # для текстового файла нет естественного деления на страницы,
    # весь текст помещается в одну условную страницу
    return ParsedDocument(
        total_pages=1,
        pages=[PageContent(page_number=1, text=text)],
        format_detected="plain_text",
    )


def parse_docx(file_path: Path) -> ParsedDocument:
    """
    Разбор документа Word. Извлекается текст из абзацев и таблиц.

    Docx не имеет фиксированного деления на страницы на уровне формата:
    разбивка на страницы зависит от шрифта, полей, размера окна
    просмотра и вычисляется приложением при отображении, а не хранится
    в файле. Поэтому весь документ представлен одной условной страницей,
    аналогично обработке plain_text.
    """
    import docx

    document = docx.Document(file_path)

    text_parts = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            text_parts.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            if row_text.strip(" |"):
                text_parts.append(row_text)

    full_text = "\n".join(text_parts)

    return ParsedDocument(
        total_pages=1,
        pages=[PageContent(page_number=1, text=full_text)],
        format_detected="docx",
    )


def parse_image(file_path: Path) -> ParsedDocument:
    """
    Подготавливает изображение к распознаванию через Vision OCR.
    Текст не извлекается на этом этапе, поскольку требует сетевого
    запроса к внешнему сервису. Страница помечается флагом required_ocr,
    фактическое распознавание выполняется вызывающим кодом через
    apply_ocr_to_pages, аналогично страницам PDF без текстового слоя.
    """
    return ParsedDocument(
        total_pages=1,
        pages=[PageContent(page_number=1, text="", required_ocr=True)],
        format_detected="image",
    )


def parse_zip_container(file_path: Path) -> ParsedDocument:
    """
    Разбор ZIP-контейнера с готовым распознанным текстом.
    Структура: manifest.json со списком страниц, для каждой страницы
    файл N.txt с текстом и N.jpeg с изображением.
    """
    pages = []

    with zipfile.ZipFile(file_path, "r") as archive:
        manifest_raw = archive.read("manifest.json")
        manifest = json.loads(manifest_raw)

        for page_info in manifest["pages"]:
            page_number = page_info["page_number"]
            text_path = page_info["text"]["path"]
            has_visual_content = page_info.get("has_visual_content", False)

            try:
                text_bytes = archive.read(text_path)
                text = text_bytes.decode("utf-8", errors="replace")
            except KeyError:
                text = ""

            # страницы, помеченные как визуальный контент, обычно
            # содержат схемы или таблицы почти без текста, это отмечается
            # флагом для последующей обработки через мультимодальный запрос
            pages.append(
                PageContent(
                    page_number=page_number,
                    text=text,
                    required_ocr=has_visual_content and len(text.strip()) < MIN_TEXT_LENGTH_PER_PAGE,
                )
            )

    return ParsedDocument(
        total_pages=len(pages),
        pages=pages,
        format_detected="zip_container",
    )


def parse_pdf_streaming(file_path: Path, batch_size: int = 10):
    """
    Постраничный разбор настоящего PDF без загрузки всего файла
    в память. Генератор возвращает батчи страниц по мере обработки,
    что позволяет отображать прогресс на фронтенде для больших файлов
    и не блокировать сервер на время полной обработки книги.

    Страницы без текстового слоя помечаются required_ocr=True,
    OCR-обработка выполняется отдельным вызовом на уровне сервиса,
    вызывающего эту функцию, чтобы не смешивать ответственность модулей.
    """
    doc = fitz.open(file_path)
    total_pages = len(doc)

    for batch_start in range(0, total_pages, batch_size):
        batch_end = min(batch_start + batch_size, total_pages)
        batch_pages = []

        for page_index in range(batch_start, batch_end):
            page = doc[page_index]
            text = page.get_text().strip()
            required_ocr = len(text) < MIN_TEXT_LENGTH_PER_PAGE

            batch_pages.append(
                PageContent(
                    page_number=page_index + 1,
                    text=text,
                    required_ocr=required_ocr,
                )
            )

        yield batch_start, batch_end, total_pages, batch_pages

    doc.close()


def extract_image_from_zip_container(file_path: Path, page_number: int) -> tuple[bytes, str]:
    """
    Извлекает изображение конкретной страницы из ZIP-контейнера
    для передачи в OCR. Используется для страниц, помеченных флагом
    required_ocr, поскольку готовый текстовый файл для них пуст,
    но исходное изображение страницы присутствует в архиве.

    Возвращает кортеж из байтов изображения и MIME-типа, указанного
    в manifest.json, поскольку формат может быть JPEG или PNG
    в зависимости от исходного источника документа.
    """
    with zipfile.ZipFile(file_path, "r") as archive:
        manifest_raw = archive.read("manifest.json")
        manifest = json.loads(manifest_raw)

        for page_info in manifest["pages"]:
            if page_info["page_number"] == page_number:
                image_path = page_info["image"]["path"]
                media_type = page_info["image"].get("media_type", "image/jpeg")
                return archive.read(image_path), media_type

    raise ValueError(f"Страница {page_number} не найдена в архиве {file_path}")


def render_pdf_page_as_image(file_path: Path, page_number: int, zoom: float = 2.0) -> bytes:
    """
    Рендерит страницу PDF в изображение PNG для последующей передачи
    в OCR-движок или в мультимодальный запрос к LLM.
    Параметр zoom увеличивает разрешение рендера, что повышает точность
    распознавания текста на сложной верстке учебников.
    """
    doc = fitz.open(file_path)
    page = doc[page_number - 1]

    matrix = fitz.Matrix(zoom, zoom)
    pixmap = page.get_pixmap(matrix=matrix)
    image_bytes = pixmap.tobytes("png")

    doc.close()
    return image_bytes


def apply_ocr_to_pages(
    file_path: Path,
    parsed_document: "ParsedDocument",
    ocr_client,
) -> "ParsedDocument":
    """
    Дозаполняет текст страниц, помеченных флагом required_ocr, через
    Vision OCR. Работает единообразно для ZIP-контейнеров и настоящих
    PDF, различие только в способе извлечения изображения страницы,
    определяемом по полю format_detected самого объекта.

    Функция изолирована от общей логики parse_document, поскольку OCR
    требует API-ключ и сетевой вызов, тогда как базовый парсинг работает
    полностью локально. Вызывающий код решает, применять ли OCR,
    в зависимости от наличия сконфигурированного клиента.
    """
    for page in parsed_document.pages:
        if not page.required_ocr:
            continue

        try:
            if parsed_document.format_detected == "zip_container":
                image_bytes, media_type = extract_image_from_zip_container(
                    file_path, page.page_number
                )
                mime_type = "JPEG" if "jpeg" in media_type.lower() else "PNG"
            elif parsed_document.format_detected == "image":
                with open(file_path, "rb") as f:
                    image_bytes = f.read()
                mime_type = "JPEG" if file_path.suffix.lower() in (".jpg", ".jpeg") else "PNG"
            else:
                image_bytes = render_pdf_page_as_image(file_path, page.page_number)
                mime_type = "PNG"

            recognized_text = ocr_client.recognize_text(image_bytes, mime_type=mime_type)
            page.text = recognized_text

        except Exception as e:
            # ошибка OCR на одной странице не должна прерывать обработку
            # всего документа, страница остается с пустым текстом
            page.text = f"[ошибка распознавания страницы {page.page_number}: {e}]"

    return parsed_document


def parse_document(file_path: Path) -> ParsedDocument:
    """
    Точка входа для разбора документа любого из поддерживаемых форматов:
    обычный текст, ZIP-контейнер с готовым OCR, настоящий PDF, документ
    Word, изображение. Для настоящих PDF использует нестриминговую
    обертку над parse_pdf_streaming, подходящую для файлов умеренного
    размера. Для файлов выше LARGE_FILE_THRESHOLD_MB вызывающий код
    должен использовать parse_pdf_streaming напрямую с отображением
    прогресса.
    """
    file_format = detect_format(file_path)

    if file_format == "plain_text":
        return parse_plain_text(file_path)

    if file_format == "zip_container":
        return parse_zip_container(file_path)

    if file_format == "docx":
        return parse_docx(file_path)

    if file_format in ("image_jpeg", "image_png"):
        return parse_image(file_path)

    if file_format == "pdf":
        all_pages = []
        total_pages = 0
        for _, _, total, batch_pages in parse_pdf_streaming(file_path):
            all_pages.extend(batch_pages)
            total_pages = total
        return ParsedDocument(
            total_pages=total_pages,
            pages=all_pages,
            format_detected="pdf",
        )

    raise ValueError(
        f"Не удалось определить формат файла: {file_path}. "
        f"Поддерживаются PDF, DOCX, XLSX, JPG, PNG."
    )


def is_large_file(file_path: Path) -> bool:
    """Проверка, нужно ли использовать потоковую обработку с прогрессом."""
    size_mb = file_path.stat().st_size / (1024 * 1024)
    return size_mb > LARGE_FILE_THRESHOLD_MB
