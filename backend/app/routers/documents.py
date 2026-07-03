"""
Эндпоинты для загрузки документов и просмотра базы знаний.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from pydantic import BaseModel

from app.models.schemas import Document, DocumentOrigin, UploadResponse
from app.services import storage
from app.services.document_parser import parse_document, is_large_file, apply_ocr_to_pages
from app.services.excel_parser import parse_tailings_excel
from app.services.hypothesis_engine import extract_facts_from_text
from app.services.llm_client import get_llm_client
from app.services.vision_ocr_client import YandexVisionOcrClient, OcrError
from app.services.web_fetcher import fetch_page_text, WebFetchError
from app.config import settings


router = APIRouter(prefix="/api/documents", tags=["documents"])

UPLOAD_DIR = Path(__file__).parent.parent.parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# фрагмент текста, передаваемый в LLM за один запрос извлечения фактов,
# ограничение подобрано с запасом относительно типичного контекстного окна
FACT_EXTRACTION_CHUNK_SIZE = 4000


async def _process_text_into_facts(document_id: str, full_text: str) -> list:
    """
    Общая логика извлечения фактов из текста через LLM порциями
    фиксированного размера. Используется для веб-страниц и Excel-файлов,
    где нет естественного постраничного деления, поэтому номер страницы
    у извлеченных фактов остается не заполненным.
    """
    client = get_llm_client(
        provider=settings.llm_provider,
        api_key=settings.llm_api_key,
        folder_id=settings.llm_folder_id,
        model=settings.llm_model,
    )

    all_facts = []
    for i in range(0, len(full_text), FACT_EXTRACTION_CHUNK_SIZE):
        chunk = full_text[i:i + FACT_EXTRACTION_CHUNK_SIZE]
        if not chunk.strip():
            continue
        facts = extract_facts_from_text(client, chunk, document_id)
        all_facts.extend(facts)

    return all_facts


async def _process_pages_into_facts(document_id: str, pages: list) -> list:
    """
    Извлекает факты из документа постранично, сохраняя номер страницы
    у каждого факта для последующего отображения точного источника
    в интерфейсе пользователя.

    Короткие страницы группируются в пакеты до достижения лимита
    размера чанка, чтобы не отправлять избыточное количество мелких
    запросов к API. Страницы, превышающие лимит чанка сами по себе
    (например, документ распознан как единая условная страница
    с полным текстом книги), разбиваются на подчанки фиксированного
    размера. Каждому факту присваивается номер страницы, из подчанка
    которой он извлечен.
    """
    client = get_llm_client(
        provider=settings.llm_provider,
        api_key=settings.llm_api_key,
        folder_id=settings.llm_folder_id,
        model=settings.llm_model,
    )

    all_facts = []
    current_batch_text = []
    current_batch_length = 0
    current_batch_start_page = None

    def flush_batch():
        nonlocal current_batch_text, current_batch_length, current_batch_start_page
        if not current_batch_text:
            return
        combined_text = "\n".join(current_batch_text)
        if combined_text.strip():
            facts = extract_facts_from_text(
                client, combined_text, document_id, page_number=current_batch_start_page
            )
            all_facts.extend(facts)
        current_batch_text = []
        current_batch_length = 0
        current_batch_start_page = None

    for page in pages:
        if not page.text.strip():
            continue

        # если сама страница длиннее лимита чанка, обрабатываем ее
        # отдельно, разбивая на подчанки без объединения с соседними
        # страницами, чтобы не потерять содержание при единственной
        # длинной странице (например, документ распознан как одна
        # условная страница с текстом всей книги)
        if len(page.text) > FACT_EXTRACTION_CHUNK_SIZE:
            flush_batch()
            for i in range(0, len(page.text), FACT_EXTRACTION_CHUNK_SIZE):
                sub_chunk = page.text[i:i + FACT_EXTRACTION_CHUNK_SIZE]
                if not sub_chunk.strip():
                    continue
                facts = extract_facts_from_text(
                    client, sub_chunk, document_id, page_number=page.page_number
                )
                all_facts.extend(facts)
            continue

        if current_batch_start_page is None:
            current_batch_start_page = page.page_number

        if current_batch_length + len(page.text) > FACT_EXTRACTION_CHUNK_SIZE and current_batch_text:
            flush_batch()
            current_batch_start_page = page.page_number

        current_batch_text.append(page.text)
        current_batch_length += len(page.text)

    flush_batch()

    return all_facts


@router.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    Загружает документ, извлекает текст и сразу формирует факты
    через LLM. Для больших файлов извлечение текста идет постранично,
    но для простоты MVP факты извлекаются из объединенного текста
    порциями фиксированного размера. Поддерживает PDF-подобные форматы
    и Excel-файлы с данными по хвостам обогащения.
    """
    document_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{document_id}_{file.filename}"

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    document = Document(
        id=document_id,
        filename=file.filename,
        origin=DocumentOrigin.UPLOADED,
        status="processing",
    )
    storage.save_document(document)

    try:
        file_extension = Path(file.filename).suffix.lower()

        if file_extension in (".xlsx", ".xls"):
            full_text = parse_tailings_excel(file_path)
            document.total_pages = 1
            document.processed_pages = 1
            document.status = "done"

            all_facts = await _process_text_into_facts(document_id, full_text)
        else:
            parsed = parse_document(file_path)

            ocr_pages_count = sum(1 for p in parsed.pages if p.required_ocr)

            # для изображений OCR обязателен, поскольку без него текста
            # в документе нет вообще: изображение полностью состоит
            # из страницы, требующей распознавания
            if parsed.format_detected == "image" and not settings.ocr_enabled:
                raise ValueError(
                    "Загрузка изображений требует включенного распознавания "
                    "текста (OCR_ENABLED=true в файле backend/.env). "
                    "Без OCR извлечь текст из изображения невозможно."
                )

            if ocr_pages_count > 0 and settings.ocr_enabled:
                ocr_client = YandexVisionOcrClient(
                    api_key=settings.llm_api_key,
                    folder_id=settings.llm_folder_id,
                )
                parsed = apply_ocr_to_pages(file_path, parsed, ocr_client)

            document.total_pages = parsed.total_pages
            document.processed_pages = parsed.total_pages
            document.status = "done"

            all_facts = await _process_pages_into_facts(document_id, parsed.pages)

        storage.save_facts(all_facts)
        storage.save_document(document)

        return UploadResponse(document=document, facts_extracted=len(all_facts))

    except Exception as e:
        document.status = "error"
        document.error_message = str(e)
        storage.save_document(document)
        raise HTTPException(status_code=500, detail=f"Ошибка обработки документа: {e}")


class WebSourceRequest(BaseModel):
    url: str


@router.post("/web-source", response_model=UploadResponse)
async def add_web_source(request: WebSourceRequest):
    """
    Добавляет веб-страницу как источник в базу знаний. Загружает
    страницу по указанному URL, извлекает основной текстовый контент,
    формирует факты через тот же пайплайн, что используется для файлов.
    Источник помечается происхождением web_search для прозрачности
    базы знаний, поскольку веб-источники требуют большей осторожности
    при доверии, чем проверенные организаторами учебники.
    """
    document_id = str(uuid.uuid4())

    try:
        title, page_text = fetch_page_text(request.url)
    except WebFetchError as e:
        raise HTTPException(status_code=400, detail=str(e))

    document = Document(
        id=document_id,
        filename=f"{title} ({request.url})",
        origin=DocumentOrigin.WEB_SEARCH,
        status="processing",
    )
    storage.save_document(document)

    try:
        document.total_pages = 1
        document.processed_pages = 1
        document.status = "done"

        all_facts = await _process_text_into_facts(document_id, page_text)

        storage.save_facts(all_facts)
        storage.save_document(document)

        return UploadResponse(document=document, facts_extracted=len(all_facts))

    except Exception as e:
        document.status = "error"
        document.error_message = str(e)
        storage.save_document(document)
        raise HTTPException(status_code=500, detail=f"Ошибка обработки веб-страницы: {e}")


@router.get("/", response_model=list[Document])
async def list_documents():
    """Возвращает список всех документов в базе знаний."""
    return storage.get_all_documents()


@router.delete("/{document_id}")
async def delete_document(document_id: str):
    """
    Удаляет один документ и связанные с ним факты из базы знаний.
    Полезно для удаления документов, обработка которых завершилась
    ошибкой, либо для очистки базы от лишних источников без полного
    сброса всей накопленной базы знаний.
    """
    removed = storage.delete_document(document_id)

    if not removed:
        raise HTTPException(status_code=404, detail="Документ не найден")

    # удаление физического файла с диска, поиск по префиксу
    # идентификатора документа в имени файла
    for file_path in UPLOAD_DIR.glob(f"{document_id}_*"):
        file_path.unlink(missing_ok=True)

    return {"status": "deleted", "document_id": document_id}


@router.delete("/")
async def clear_documents():
    """Полная очистка базы знаний, используется для сброса демо-состояния."""
    storage.clear_all()
    return {"status": "cleared"}
