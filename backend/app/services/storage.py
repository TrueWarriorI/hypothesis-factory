"""
Хранение данных проекта в JSON-файлах на диске.

Для срока разработки в 1-2 дня отдельная база данных избыточна.
JSON-хранилище проще в отладке на локальном ноутбуке и не требует
дополнительной инфраструктуры. Каждый тип сущности хранится
в отдельном файле для упрощения чтения при отладке.
"""

import json
from pathlib import Path
from threading import Lock

from app.models.schemas import Document, Fact, Hypothesis


DATA_DIR = Path(__file__).parent.parent.parent / "data" / "knowledge_base"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DOCUMENTS_FILE = DATA_DIR / "documents.json"
FACTS_FILE = DATA_DIR / "facts.json"
HYPOTHESES_FILE = DATA_DIR / "hypotheses.json"

# простая блокировка на процесс, достаточно для однопользовательского
# локального использования в рамках демонстрации, без нагрузки
# на конкурентную запись из нескольких процессов
_lock = Lock()


def _read_json_list(file_path: Path) -> list[dict]:
    if not file_path.exists():
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_json_list(file_path: Path, data: list[dict]) -> None:
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_document(document: Document) -> None:
    with _lock:
        documents = _read_json_list(DOCUMENTS_FILE)
        documents = [d for d in documents if d["id"] != document.id]
        documents.append(document.model_dump())
        _write_json_list(DOCUMENTS_FILE, documents)


def get_all_documents() -> list[Document]:
    with _lock:
        raw = _read_json_list(DOCUMENTS_FILE)
    return [Document(**d) for d in raw]


def get_document_by_id(document_id: str) -> Document | None:
    for doc in get_all_documents():
        if doc.id == document_id:
            return doc
    return None


def save_facts(facts: list[Fact]) -> None:
    with _lock:
        existing = _read_json_list(FACTS_FILE)
        existing.extend(f.model_dump() for f in facts)
        _write_json_list(FACTS_FILE, existing)


def get_facts_by_document_ids(document_ids: list[str]) -> list[Fact]:
    with _lock:
        raw = _read_json_list(FACTS_FILE)
    all_facts = [Fact(**f) for f in raw]
    if not document_ids:
        return all_facts
    return [f for f in all_facts if f.source_document_id in document_ids]


def save_hypotheses(hypotheses: list[Hypothesis]) -> None:
    with _lock:
        existing = _read_json_list(HYPOTHESES_FILE)
        existing_ids = {h["id"] for h in existing}
        for h in hypotheses:
            h_dict = h.model_dump()
            if h_dict["id"] not in existing_ids:
                existing.append(h_dict)
        _write_json_list(HYPOTHESES_FILE, existing)


def get_all_hypotheses() -> list[Hypothesis]:
    with _lock:
        raw = _read_json_list(HYPOTHESES_FILE)
    return [Hypothesis(**h) for h in raw]


def update_hypothesis_status(hypothesis_id: str, status: str, rejection_reason: str | None = None) -> Hypothesis | None:
    with _lock:
        raw = _read_json_list(HYPOTHESES_FILE)
        updated = None
        for h in raw:
            if h["id"] == hypothesis_id:
                h["status"] = status
                if rejection_reason:
                    h["rejection_reason"] = rejection_reason
                updated = h
        _write_json_list(HYPOTHESES_FILE, raw)
    return Hypothesis(**updated) if updated else None


def delete_document(document_id: str) -> bool:
    """
    Удаляет документ и все связанные с ним факты.

    Гипотезы не удаляются, поскольку уже сгенерированный результат
    представляет самостоятельную ценность независимо от исходного
    документа. Ссылки на удаленные факты в поле source_fact_ids
    существующих гипотез остаются как есть, это не нарушает
    целостность отображения гипотезы, поскольку текст обоснования
    уже сформирован и не зависит от последующего удаления источника.

    Возвращает True, если документ был найден и удален, False,
    если документ с указанным id отсутствовал в хранилище.
    """
    with _lock:
        documents = _read_json_list(DOCUMENTS_FILE)
        initial_count = len(documents)
        documents = [d for d in documents if d["id"] != document_id]
        document_removed = len(documents) < initial_count
        _write_json_list(DOCUMENTS_FILE, documents)

        facts = _read_json_list(FACTS_FILE)
        facts = [f for f in facts if f["source_document_id"] != document_id]
        _write_json_list(FACTS_FILE, facts)

    return document_removed


def clear_all() -> None:
    """Полная очистка базы знаний, используется для сброса демо-состояния."""
    with _lock:
        _write_json_list(DOCUMENTS_FILE, [])
        _write_json_list(FACTS_FILE, [])
        _write_json_list(HYPOTHESES_FILE, [])
