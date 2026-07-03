import { useState, useEffect, useCallback } from "react";
import Header from "./components/Header";
import Modal from "./components/Modal";
import AboutContent from "./components/AboutContent";
import DocsContent from "./components/DocsContent";
import DocumentUpload from "./components/DocumentUpload";
import KpiForm from "./components/KpiForm";
import HypothesisCard from "./components/HypothesisCard";
import ExportPanel from "./components/ExportPanel";
import GraphView from "./components/GraphView";
import { getDocuments, getHypotheses, generateHypotheses, updateHypothesisStatus } from "./api";

// Главный компонент приложения. Объединяет три зоны: загрузка базы
// знаний, форма KPI, список сгенерированных гипотез.

function App() {
  const [documents, setDocuments] = useState([]);
  const [hypotheses, setHypotheses] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState(null);
  const [lastGenerationInfo, setLastGenerationInfo] = useState(null);
  const [viewMode, setViewMode] = useState("cards");
  const [graphRefreshKey, setGraphRefreshKey] = useState(0);
  const [activeModal, setActiveModal] = useState(null); // null, "about" или "docs"

  const loadInitialState = useCallback(async () => {
    try {
      const [docs, hyps] = await Promise.all([getDocuments(), getHypotheses()]);
      setDocuments(docs);
      setHypotheses(hyps);
    } catch (err) {
      setError(`Не удалось загрузить состояние: ${err.message}`);
    }
  }, []);

  useEffect(() => {
    loadInitialState();
  }, [loadInitialState]);

  function handleDocumentUploaded(uploadResult) {
    setDocuments((prev) => [...prev, uploadResult.document]);
  }

  function handleDocumentDeleted(documentId) {
    setDocuments((prev) => prev.filter((d) => d.id !== documentId));
    setGraphRefreshKey((prev) => prev + 1);
  }

  async function handleGenerate(payload) {
    setGenerating(true);
    setError(null);

    try {
      const result = await generateHypotheses(payload);
      setHypotheses((prev) => [...result.hypotheses, ...prev]);
      setLastGenerationInfo({
        factsUsed: result.facts_used,
        documentsUsed: result.documents_used,
      });
      setGraphRefreshKey((prev) => prev + 1);
    } catch (err) {
      setError(`Ошибка генерации гипотез: ${err.message}`);
    } finally {
      setGenerating(false);
    }
  }

  async function handleStatusChange(hypothesisId, status) {
    try {
      const updated = await updateHypothesisStatus(hypothesisId, status);
      setHypotheses((prev) =>
        prev.map((h) => (h.id === updated.id ? updated : h))
      );
    } catch (err) {
      setError(`Не удалось обновить статус гипотезы: ${err.message}`);
    }
  }

  const documentsReady = documents.some((d) => d.status === "done");
  const sortedHypotheses = [...hypotheses].sort(
    (a, b) => (b.value_score - b.risk_score) - (a.value_score - a.risk_score)
  );

  return (
    <div className="min-h-screen relative">
      <Header onOpenAbout={() => setActiveModal("about")} onOpenDocs={() => setActiveModal("docs")} />

      {error && (
        <div className="relative z-10 max-w-6xl mx-auto mt-4 px-6">
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded-lg text-sm">
            {error}
          </div>
        </div>
      )}

      <main className="relative z-10 max-w-6xl mx-auto px-6 py-6 grid grid-cols-1 lg:grid-cols-[380px_1fr] gap-6">
        <div className="space-y-6">
          <section className="bg-white rounded-xl shadow-card p-5">
            <h2 className="text-sm font-medium text-slate-700 mb-3 flex items-center gap-2">
              <SectionNumber n={1} />
              База знаний
            </h2>
            <DocumentUpload
              documents={documents}
              onDocumentUploaded={handleDocumentUploaded}
              onDocumentDeleted={handleDocumentDeleted}
            />
          </section>

          <section className="bg-white rounded-xl shadow-card p-5">
            <h2 className="text-sm font-medium text-slate-700 mb-3 flex items-center gap-2">
              <SectionNumber n={2} />
              Целевой показатель (KPI)
            </h2>
            <KpiForm
              onGenerate={handleGenerate}
              disabled={!documentsReady}
              generating={generating}
            />
          </section>

          <ExportPanel hasHypotheses={hypotheses.length > 0} />
        </div>

        <section>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-3">
              <h2 className="text-sm font-medium text-slate-700 flex items-center gap-2">
                <SectionNumber n={3} />
                Гипотезы
              </h2>
              <div className="flex text-xs border border-slate-200 rounded-lg overflow-hidden bg-white">
                <button
                  onClick={() => setViewMode("cards")}
                  className={`px-3 py-1.5 transition-colors ${
                    viewMode === "cards" ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  Карточки
                </button>
                <button
                  onClick={() => setViewMode("graph")}
                  className={`px-3 py-1.5 transition-colors ${
                    viewMode === "graph" ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  Граф связей
                </button>
              </div>
            </div>
            {lastGenerationInfo && (
              <span className="text-xs text-slate-400">
                Использовано фактов: {lastGenerationInfo.factsUsed}, документов: {lastGenerationInfo.documentsUsed}
                {lastGenerationInfo.documentsUsed < documents.filter(d => d.status === "done").length && (
                  <span className="text-amber-600">
                    {" "}(база знаний больше лимита контекста модели, использована часть)
                  </span>
                )}
              </span>
            )}
          </div>

          {viewMode === "graph" ? (
            <GraphView refreshKey={graphRefreshKey} />
          ) : sortedHypotheses.length === 0 ? (
            <div className="bg-white rounded-xl shadow-card text-sm text-slate-400 border border-dashed border-slate-300 p-8 text-center">
              Гипотезы появятся здесь после генерации
            </div>
          ) : (
            <div className="space-y-3">
              {sortedHypotheses.map((h) => (
                <HypothesisCard
                  key={h.id}
                  hypothesis={h}
                  onStatusChange={handleStatusChange}
                />
              ))}
            </div>
          )}
        </section>
      </main>

      {activeModal === "about" && (
        <Modal title="О проекте" onClose={() => setActiveModal(null)}>
          <AboutContent />
        </Modal>
      )}

      {activeModal === "docs" && (
        <Modal title="Документация" onClose={() => setActiveModal(null)}>
          <DocsContent />
        </Modal>
      )}
    </div>
  );
}

function SectionNumber({ n }) {
  return (
    <span className="w-5 h-5 rounded-full bg-brand-50 text-brand-600 text-xs font-semibold flex items-center justify-center shrink-0">
      {n}
    </span>
  );
}

export default App;
