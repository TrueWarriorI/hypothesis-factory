"""
Эндпоинт построения графа связей между документами, фактами и гипотезами.

Граф строится на основе уже существующих связей в данных: каждый факт
хранит ссылку на исходный документ, каждая гипотеза хранит список
использованных фактов. Эндпоинт агрегирует эти связи в формат узлов
и ребер, готовый для отрисовки на frontend без дополнительной обработки.
"""

from fastapi import APIRouter

from app.services import storage


router = APIRouter(prefix="/api/graph", tags=["graph"])


@router.get("/")
async def get_graph():
    """
    Возвращает граф связей в виде списка узлов и списка ребер.

    Узлы трех типов: document, fact, hypothesis, различаются полем type.
    Ребра направлены от документа к факту и от факта к гипотезе,
    отражая реальный путь построения обоснования: источник дает факт,
    факт участвует в формировании гипотезы.
    """
    documents = storage.get_all_documents()
    facts = storage.get_facts_by_document_ids([])
    hypotheses = storage.get_all_hypotheses()

    nodes = []
    edges = []

    for doc in documents:
        nodes.append({
            "id": f"doc_{doc.id}",
            "type": "document",
            "label": doc.filename,
            "status": doc.status,
        })

    for fact in facts:
        nodes.append({
            "id": f"fact_{fact.id}",
            "type": "fact",
            "label": f"{fact.material}: {fact.result}",
        })
        edges.append({
            "source": f"doc_{fact.source_document_id}",
            "target": f"fact_{fact.id}",
        })

    for hyp in hypotheses:
        nodes.append({
            "id": f"hyp_{hyp.id}",
            "type": "hypothesis",
            "label": hyp.title,
            "status": hyp.status,
            "novelty_score": hyp.novelty_score,
            "risk_score": hyp.risk_score,
            "value_score": hyp.value_score,
        })
        for fact_id in hyp.source_fact_ids:
            edges.append({
                "source": f"fact_{fact_id}",
                "target": f"hyp_{hyp.id}",
            })

    return {"nodes": nodes, "edges": edges}
