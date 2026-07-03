"""
Эндпоинты для генерации гипотез и управления их статусом.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.schemas import GenerateRequest, GenerateResponse, Hypothesis
from app.services import storage
from app.services.hypothesis_engine import generate_hypotheses
from app.services.llm_client import get_llm_client, LLMResponseError
from app.config import settings


router = APIRouter(prefix="/api/hypotheses", tags=["hypotheses"])


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    """
    Генерирует гипотезы на основе KPI, ограничений и накопленных фактов.
    Если список document_ids пуст, используются факты из всей базы знаний.
    """
    facts = storage.get_facts_by_document_ids(request.document_ids)

    if not facts:
        raise HTTPException(
            status_code=400,
            detail="В базе знаний нет фактов для указанных документов. "
                   "Сначала загрузите документы через /api/documents/upload"
        )

    documents = storage.get_all_documents()
    document_names = {d.id: d.filename for d in documents}

    client = get_llm_client(
        provider=settings.llm_provider,
        api_key=settings.llm_api_key,
        folder_id=settings.llm_folder_id,
        model=settings.llm_model,
    )

    try:
        hypotheses, used_facts = generate_hypotheses(
            client=client,
            kpi=request.kpi,
            facts=facts,
            document_names=document_names,
            constraints=request.constraints,
            max_hypotheses=request.max_hypotheses,
        )
    except LLMResponseError as e:
        # код 502 указывает, что проблема на стороне внешнего сервиса
        # (модель вернула неполный или некорректный ответ), а не в самом
        # приложении, что помогает отличить эту ситуацию от внутренней
        # ошибки логики при диагностике на стороне frontend
        raise HTTPException(status_code=502, detail=str(e))

    storage.save_hypotheses(hypotheses)

    used_document_ids = {f.source_document_id for f in used_facts}

    return GenerateResponse(
        hypotheses=hypotheses,
        facts_used=len(used_facts),
        documents_used=len(used_document_ids),
    )


@router.get("/", response_model=list[Hypothesis])
async def list_hypotheses():
    """Возвращает все сгенерированные гипотезы."""
    return storage.get_all_hypotheses()


class StatusUpdateRequest(BaseModel):
    status: str
    rejection_reason: str | None = None


@router.patch("/{hypothesis_id}/status", response_model=Hypothesis)
async def update_status(hypothesis_id: str, request: StatusUpdateRequest):
    """Обновляет статус гипотезы: принята, отклонена, на рассмотрении."""
    if request.status not in ("pending", "accepted", "rejected"):
        raise HTTPException(status_code=400, detail="Недопустимый статус")

    updated = storage.update_hypothesis_status(
        hypothesis_id, request.status, request.rejection_reason
    )

    if updated is None:
        raise HTTPException(status_code=404, detail="Гипотеза не найдена")

    return updated
