import { useState } from "react";
import StarRating from "./StarRating";
import StatusBadge from "./StatusBadge";

// Карточка одной гипотезы. В свернутом виде показывает формулировку,
// статус и три оценки в виде звезд. При разворачивании отображается
// сетка два на два: описание и источники сверху, механизм и дорожная
// карта снизу, повторяя структуру референсного макета интерфейса.

export default function HypothesisCard({ hypothesis, onStatusChange }) {
  const [expanded, setExpanded] = useState(false);

  const containerStyles = {
    accepted: "border-green-200",
    rejected: "border-slate-200 opacity-60",
    pending: "border-slate-200",
  };

  return (
    <div
      className={`bg-white rounded-xl border shadow-card p-5 space-y-3 ${
        containerStyles[hypothesis.status] || containerStyles.pending
      }`}
    >
      <div className="flex items-start justify-between gap-4">
        <h3 className="font-medium text-slate-900 leading-snug">{hypothesis.title}</h3>
        <div className="shrink-0">
          <StatusBadge status={hypothesis.status} />
        </div>
      </div>

      <div className="flex gap-8">
        <StarRating label="Новизна" value={hypothesis.novelty_score} />
        <StarRating label="Риск" value={hypothesis.risk_score} />
        <StarRating label="Ценность" value={hypothesis.value_score} />
      </div>

      {!expanded && (
        <p className="text-sm text-slate-600 line-clamp-2">{hypothesis.reasoning}</p>
      )}

      <button
        onClick={() => setExpanded(!expanded)}
        className="text-xs text-brand-600 hover:underline flex items-center gap-1"
      >
        {expanded ? "Свернуть" : "Показать обоснование и дорожную карту"}
        <ChevronIcon expanded={expanded} />
      </button>

      {expanded && (
        <div className="grid grid-cols-2 gap-4 pt-3 border-t border-slate-100 text-sm">
          <DetailBlock title="Описание гипотезы">
            <p className="text-slate-600">{hypothesis.reasoning}</p>
          </DetailBlock>

          <DetailBlock title="Источники фактов">
            <SourceList references={hypothesis.source_references} fallback={hypothesis.source_documents} />
          </DetailBlock>

          <DetailBlock title="Механизм действия">
            <p className="text-slate-600">
              {hypothesis.mechanism || "не определено"}
            </p>
          </DetailBlock>

          <DetailBlock title="Дорожная карта проверки">
            <RoadmapList steps={hypothesis.verification_roadmap} />
          </DetailBlock>
        </div>
      )}

      <div className="flex gap-2 pt-2">
        <button
          onClick={() => onStatusChange(hypothesis.id, "accepted")}
          disabled={hypothesis.status === "accepted"}
          className="flex items-center gap-1 text-xs px-3 py-1.5 rounded-md bg-green-50 text-green-700 hover:bg-green-100 disabled:opacity-40 transition-colors"
        >
          Принять
        </button>
        <button
          onClick={() => onStatusChange(hypothesis.id, "rejected")}
          disabled={hypothesis.status === "rejected"}
          className="flex items-center gap-1 text-xs px-3 py-1.5 rounded-md bg-red-50 text-red-600 hover:bg-red-100 disabled:opacity-40 transition-colors"
        >
          Отклонить
        </button>
      </div>
    </div>
  );
}

function DetailBlock({ title, children }) {
  return (
    <div>
      <div className="text-xs font-medium text-slate-500 mb-1.5">{title}</div>
      {children}
    </div>
  );
}

function SourceList({ references, fallback }) {
  // если структурированные ссылки со страницами доступны, показываем их,
  // иначе используем старый плоский список названий документов для
  // обратной совместимости с гипотезами, сгенерированными до добавления
  // постраничного извлечения фактов
  if (references && references.length > 0) {
    return (
      <ul className="space-y-1.5 text-slate-600">
        {references.map((ref, index) => (
          <li key={index} className="flex items-start gap-1.5">
            <DocIcon />
            <span className="min-w-0">
              <span className="block truncate">{ref.document_name}</span>
              {ref.pages.length > 0 && (
                <span className="text-xs text-slate-400">
                  стр. {ref.pages.join(", ")}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
    );
  }

  if (fallback && fallback.length > 0) {
    return (
      <ul className="space-y-1.5 text-slate-600">
        {fallback.map((name, index) => (
          <li key={index} className="flex items-start gap-1.5 truncate">
            <DocIcon />
            {name}
          </li>
        ))}
      </ul>
    );
  }

  return <p className="text-slate-400">источники не указаны</p>;
}

function RoadmapList({ steps }) {
  if (!steps || steps.length === 0) {
    return <p className="text-slate-400">дорожная карта не сформирована</p>;
  }

  return (
    <ol className="space-y-1 text-slate-600">
      {steps.map((step) => (
        <li key={step.step_number}>
          {step.step_number}. {step.description}
          {step.success_criteria && (
            <span className="text-slate-400"> ({step.success_criteria})</span>
          )}
        </li>
      ))}
    </ol>
  );
}

function DocIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#94a3b8" strokeWidth="1.3" className="shrink-0 mt-0.5">
      <path d="M3 1.5h6l2 2v9h-8z" strokeLinejoin="round" />
      <path d="M8.5 1.5v2.5H11" strokeLinejoin="round" />
    </svg>
  );
}

function ChevronIcon({ expanded }) {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 12 12"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      style={{ transform: expanded ? "rotate(180deg)" : "none", transition: "transform 0.15s" }}
    >
      <path d="M3 4.5L6 7.5L9 4.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
