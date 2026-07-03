import { useState } from "react";
import { downloadReport } from "../api";

// Панель экспорта гипотез в отчет. Позволяет выбрать формат файла
// и опционально ограничить выгрузку только гипотезами определенного
// статуса, например только принятыми экспертом.

export default function ExportPanel({ hasHypotheses }) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");

  async function handleDownload(format) {
    setError(null);
    setDownloading(true);

    try {
      await downloadReport(format, statusFilter || null);
    } catch (err) {
      setError(`Ошибка формирования отчета: ${err.message}`);
    } finally {
      setDownloading(false);
    }
  }

  if (!hasHypotheses) {
    return null;
  }

  return (
    <div className="bg-white rounded-xl shadow-card p-5 space-y-3">
      <h3 className="text-sm font-medium text-slate-700">Экспорт отчета</h3>

      <select
        value={statusFilter}
        onChange={(e) => setStatusFilter(e.target.value)}
        className="w-full border border-slate-300 rounded px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
      >
        <option value="">Все гипотезы</option>
        <option value="accepted">Только принятые</option>
        <option value="rejected">Только отклоненные</option>
        <option value="pending">Только на рассмотрении</option>
      </select>

      <div className="flex gap-2">
        <button
          onClick={() => handleDownload("markdown")}
          disabled={downloading}
          className="flex-1 text-xs px-3 py-2 rounded bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-50"
        >
          Скачать Markdown
        </button>
        <button
          onClick={() => handleDownload("pdf")}
          disabled={downloading}
          className="flex-1 text-xs px-3 py-2 rounded bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-50"
        >
          Скачать PDF
        </button>
      </div>

      {error && (
        <div className="text-xs text-red-600">{error}</div>
      )}
    </div>
  );
}
