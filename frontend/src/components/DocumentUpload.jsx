import { useState, useRef } from "react";
import { uploadDocument, addWebSource, deleteDocument } from "../api";

// Компонент загрузки документов базы знаний.
// Поддерживает выбор файла, drag-and-drop и добавление источника
// по веб-ссылке. Список документов ограничен тремя записями с
// возможностью развернуть полный список, повторяя структуру
// референсного макета интерфейса.

const VISIBLE_DOCUMENTS_LIMIT = 3;

export default function DocumentUpload({ documents, onDocumentUploaded, onDocumentDeleted }) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [showUrlInput, setShowUrlInput] = useState(false);
  const [urlValue, setUrlValue] = useState("");
  const [deletingId, setDeletingId] = useState(null);
  const [showAllDocuments, setShowAllDocuments] = useState(false);
  const fileInputRef = useRef(null);

  async function handleFiles(fileList) {
    setError(null);
    setUploading(true);

    for (const file of fileList) {
      try {
        const result = await uploadDocument(file);
        onDocumentUploaded(result);
      } catch (err) {
        setError(`Ошибка загрузки файла ${file.name}: ${err.message}`);
      }
    }

    setUploading(false);
  }

  async function handleAddWebSource(event) {
    event.preventDefault();
    if (!urlValue.trim()) return;

    setError(null);
    setUploading(true);

    try {
      const result = await addWebSource(urlValue.trim());
      onDocumentUploaded(result);
      setUrlValue("");
      setShowUrlInput(false);
    } catch (err) {
      setError(`Ошибка добавления источника: ${err.message}`);
    } finally {
      setUploading(false);
    }
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    handleFiles(Array.from(event.dataTransfer.files));
  }

  function handleFileInputChange(event) {
    handleFiles(Array.from(event.target.files));
    event.target.value = "";
  }

  async function handleDelete(documentId) {
    setError(null);
    setDeletingId(documentId);

    try {
      await deleteDocument(documentId);
      onDocumentDeleted(documentId);
    } catch (err) {
      setError(`Ошибка удаления документа: ${err.message}`);
    } finally {
      setDeletingId(null);
    }
  }

  const visibleDocuments = showAllDocuments
    ? documents
    : documents.slice(0, VISIBLE_DOCUMENTS_LIMIT);
  const hiddenCount = documents.length - VISIBLE_DOCUMENTS_LIMIT;

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
          isDragging ? "border-brand-500 bg-brand-50" : "border-slate-300 hover:border-slate-400"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.xlsx,.xls,.docx,.jpg,.jpeg,.png"
          className="hidden"
          onChange={handleFileInputChange}
        />
        <UploadIcon />
        <p className="text-slate-600 mt-2 text-sm">
          {uploading
            ? "Обработка источника, идет извлечение фактов..."
            : "Перетащите PDF, DOCX, XLSX или изображение сюда, либо нажмите для выбора"}
        </p>
      </div>

      <button
        type="button"
        onClick={() => setShowUrlInput(!showUrlInput)}
        className="text-sm text-brand-600 hover:underline"
      >
        {showUrlInput ? "Скрыть добавление по ссылке" : "Добавить источник по ссылке"}
      </button>

      {showUrlInput && (
        <form onSubmit={handleAddWebSource} className="flex gap-2">
          <input
            type="url"
            value={urlValue}
            onChange={(e) => setUrlValue(e.target.value)}
            placeholder="https://example.com/article"
            className="flex-1 border border-slate-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          <button
            type="submit"
            disabled={uploading || !urlValue.trim()}
            className="px-4 py-2 bg-brand-600 hover:bg-brand-700 disabled:bg-slate-300 text-white text-sm rounded"
          >
            Добавить
          </button>
        </form>
      )}

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
          {error}
        </div>
      )}

      {documents.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-slate-500">
            Документы в базе знаний
          </h3>
          {visibleDocuments.map((doc) => (
            <DocumentRow
              key={doc.id}
              doc={doc}
              deleting={deletingId === doc.id}
              onDelete={() => handleDelete(doc.id)}
            />
          ))}

          {!showAllDocuments && hiddenCount > 0 && (
            <button
              onClick={() => setShowAllDocuments(true)}
              className="text-sm text-brand-600 hover:underline flex items-center gap-1"
            >
              Смотреть все документы ({documents.length})
              <ArrowIcon />
            </button>
          )}
          {showAllDocuments && hiddenCount > 0 && (
            <button
              onClick={() => setShowAllDocuments(false)}
              className="text-sm text-slate-500 hover:underline"
            >
              Свернуть список
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function DocumentRow({ doc, deleting, onDelete }) {
  return (
    <div className="flex items-center justify-between bg-white border border-slate-200 rounded-lg px-3 py-2.5">
      <div className="flex items-center gap-2.5 min-w-0">
        <FileTypeIcon origin={doc.origin} />
        <div className="min-w-0">
          <div className="text-sm text-slate-800 truncate">{doc.filename}</div>
          <div className="text-xs text-slate-400">
            {doc.origin === "web_search" ? "веб-источник" : "загруженный файл"}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <ProcessingStatusBadge status={doc.status} pages={doc.total_pages} />
        <button
          onClick={onDelete}
          disabled={deleting}
          title="Удалить документ"
          className="text-slate-400 hover:text-red-600 disabled:opacity-50 text-sm px-1"
        >
          {deleting ? "..." : "✕"}
        </button>
      </div>
    </div>
  );
}

function ProcessingStatusBadge({ status, pages }) {
  const styles = {
    done: "bg-green-100 text-green-700",
    processing: "bg-amber-100 text-amber-700",
    error: "bg-red-100 text-red-700",
    pending: "bg-slate-100 text-slate-600",
  };

  const labels = {
    done: `Обработан${pages ? ", " + pages + " стр." : ""}`,
    processing: "Обработка",
    error: "Ошибка",
    pending: "Ожидание",
  };

  return (
    <span className={`text-xs font-medium px-2 py-1 rounded-md shrink-0 ${styles[status] || styles.pending}`}>
      {labels[status] || status}
    </span>
  );
}

function FileTypeIcon({ origin }) {
  const isWeb = origin === "web_search";
  return (
    <div
      className={`w-8 h-8 rounded-md flex items-center justify-center shrink-0 ${
        isWeb ? "bg-purple-100 text-purple-600" : "bg-red-50 text-red-500"
      }`}
    >
      {isWeb ? <LinkIcon /> : <PdfIcon />}
    </div>
  );
}

function PdfIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4">
      <path d="M3 1.5h7l3 3v10h-10z" strokeLinejoin="round" />
      <path d="M10 1.5v3h3" strokeLinejoin="round" />
    </svg>
  );
}

function LinkIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4">
      <path d="M6.5 9.5l3-3M6 5.5L4.5 4a2 2 0 00-2.8 2.8L3 8M10 10.5l1.5 1.5a2 2 0 002.8-2.8L12.7 8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function UploadIcon() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" fill="none" stroke="#94a3b8" strokeWidth="1.5" className="mx-auto">
      <rect x="4" y="4" width="20" height="20" rx="4" />
      <path d="M14 9v10M9.5 13.5L14 9l4.5 4.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function ArrowIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M4.5 3l3 3-3 3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
