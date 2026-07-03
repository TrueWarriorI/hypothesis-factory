"""
Модели данных проекта Фабрика гипотез.

Структура определяет контракт между backend и frontend, а также
формат структурированного вывода, который запрашивается у LLM.
Все текстовые поля рассчитаны на русский язык, предметная область -
обогащение полезных ископаемых и металлургия благородных металлов.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class DocumentOrigin(str, Enum):
    """Источник документа, откуда получен текст. Нужно для прозрачности
    базы знаний: эксперт должен видеть, пришел факт из проверенного
    учебника организаторов или из веб-поиска."""
    UPLOADED = "uploaded_document"
    WEB_SEARCH = "web_search"


class Document(BaseModel):
    """Один загруженный или найденный документ после извлечения текста."""
    id: str
    filename: str
    origin: DocumentOrigin
    total_pages: int = 0
    processed_pages: int = 0
    status: str = "pending"  # pending, processing, done, error
    error_message: Optional[str] = None


class Fact(BaseModel):
    """Атомарный факт, извлеченный LLM из текста документа.
    Структура вида материал-условие-результат-источник."""
    id: str
    material: str = Field(description="Материал, руда, концентрат или процесс")
    condition: str = Field(description="Условие или параметр воздействия")
    result: str = Field(description="Наблюдаемый результат или эффект")
    source_document_id: str
    source_page: Optional[int] = None
    raw_quote: Optional[str] = Field(
        default=None,
        description="Краткая цитата из источника, подтверждающая факт"
    )


class Constraints(BaseModel):
    """Ограничения проекта, задаваемые пользователем вместе с KPI."""
    budget: Optional[str] = None
    available_equipment: Optional[str] = None
    raw_materials: Optional[str] = None
    regulatory_requirements: Optional[str] = None


class VerificationStep(BaseModel):
    """Один шаг дорожной карты проверки гипотезы."""
    step_number: int
    description: str
    required_resources: Optional[str] = None
    success_criteria: Optional[str] = None


class SourceReference(BaseModel):
    """Ссылка на источник с указанием конкретных страниц,
    где встречаются факты, использованные в обосновании гипотезы."""
    document_name: str
    pages: list[int] = Field(default_factory=list)


class Hypothesis(BaseModel):
    """Итоговая гипотеза, возвращаемая пользователю."""
    id: str
    title: str = Field(description="Краткая формулировка гипотезы")
    reasoning: str = Field(description="Логическая цепочка обоснования")
    mechanism: Optional[str] = Field(
        default=None,
        description="Ожидаемый физико-химический или технологический механизм"
    )
    source_fact_ids: list[str] = Field(default_factory=list)
    source_documents: list[str] = Field(
        default_factory=list,
        description="Названия источников, на которые опирается гипотеза"
    )
    source_references: list[SourceReference] = Field(
        default_factory=list,
        description="Источники с группировкой номеров страниц для детального отображения"
    )
    novelty_score: int = Field(ge=1, le=10, description="Оценка новизны от 1 до 10")
    risk_score: int = Field(ge=1, le=10, description="Оценка риска от 1 до 10")
    value_score: int = Field(ge=1, le=10, description="Оценка ценности для KPI от 1 до 10")
    verification_roadmap: list[VerificationStep] = Field(default_factory=list)
    status: str = "pending"  # pending, accepted, rejected
    rejection_reason: Optional[str] = None


class GenerateRequest(BaseModel):
    """Запрос на генерацию гипотез."""
    kpi: str = Field(description="Целевой показатель или технологическая проблема")
    constraints: Optional[Constraints] = None
    document_ids: list[str] = Field(
        default_factory=list,
        description="Идентификаторы документов из базы знаний, используемых как контекст"
    )
    max_hypotheses: int = Field(default=8, ge=1, le=20)


class GenerateResponse(BaseModel):
    """Ответ на запрос генерации гипотез."""
    hypotheses: list[Hypothesis]
    facts_used: int
    documents_used: int


class UploadResponse(BaseModel):
    """Ответ на загрузку документа."""
    document: Document
    facts_extracted: int
