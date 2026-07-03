"""
Эндпоинты экспорта гипотез в форматах Markdown и PDF.

Оба эндпоинта принимают опциональный параметр status_filter для выгрузки
только гипотез с определенным статусом, например только принятых
экспертом. Без фильтра выгружаются все гипотезы из хранилища.
"""

from fastapi import APIRouter, Query
from fastapi.responses import Response, PlainTextResponse

from app.services import storage
from app.services.report_generator import generate_markdown_report, generate_pdf_report


router = APIRouter(prefix="/api/export", tags=["export"])


def _get_filtered_hypotheses(status_filter: str | None):
    """Возвращает гипотезы, отфильтрованные по статусу, если фильтр задан."""
    hypotheses = storage.get_all_hypotheses()
    if status_filter:
        hypotheses = [h for h in hypotheses if h.status == status_filter]
    return hypotheses


@router.get("/markdown")
async def export_markdown(
    status_filter: str | None = Query(default=None, description="Фильтр по статусу: accepted, rejected, pending"),
):
    """Возвращает отчет по гипотезам в формате Markdown как текстовый файл."""
    hypotheses = _get_filtered_hypotheses(status_filter)
    content = generate_markdown_report(hypotheses)

    return PlainTextResponse(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": "attachment; filename=hypotheses_report.md"},
    )


@router.get("/pdf")
async def export_pdf(
    status_filter: str | None = Query(default=None, description="Фильтр по статусу: accepted, rejected, pending"),
):
    """Возвращает отчет по гипотезам в формате PDF."""
    hypotheses = _get_filtered_hypotheses(status_filter)
    pdf_bytes = generate_pdf_report(hypotheses)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=hypotheses_report.pdf"},
    )
