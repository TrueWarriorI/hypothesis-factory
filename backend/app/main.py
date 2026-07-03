"""
Точка входа FastAPI приложения Фабрика гипотез.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import documents, hypotheses, export, graph


app = FastAPI(
    title="Фабрика гипотез",
    description="Генерация и ранжирование исследовательских гипотез "
                 "для обогащения полезных ископаемых и металлургии благородных металлов",
    version="0.1.0",
)

# CORS открыт для локальной разработки, frontend работает на отдельном порту
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(hypotheses.router)
app.include_router(export.router)
app.include_router(graph.router)


@app.get("/")
async def root():
    return {"status": "ok", "service": "hypothesis-factory-backend"}
