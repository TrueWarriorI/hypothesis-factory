// Модуль работы с backend API.
// Базовый URL зафиксирован на локальный сервер разработки,
// в продуктовой сборке значение должно браться из переменной окружения.

const API_BASE = "http://127.0.0.1:8000";

async function handleResponse(response) {
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    throw new Error(errorBody.detail || `Ошибка запроса: ${response.status}`);
  }
  return response.json();
}

export async function uploadDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE}/api/documents/upload`, {
    method: "POST",
    body: formData,
  });

  return handleResponse(response);
}

export async function getDocuments() {
  const response = await fetch(`${API_BASE}/api/documents/`);
  return handleResponse(response);
}

export async function deleteDocument(documentId) {
  const response = await fetch(`${API_BASE}/api/documents/${documentId}`, {
    method: "DELETE",
  });
  return handleResponse(response);
}

export async function generateHypotheses(payload) {
  const response = await fetch(`${API_BASE}/api/hypotheses/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  return handleResponse(response);
}

export async function getHypotheses() {
  const response = await fetch(`${API_BASE}/api/hypotheses/`);
  return handleResponse(response);
}

export async function updateHypothesisStatus(hypothesisId, status, rejectionReason) {
  const response = await fetch(`${API_BASE}/api/hypotheses/${hypothesisId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, rejection_reason: rejectionReason }),
  });

  return handleResponse(response);
}

// Скачивание отчета экспорта. В отличие от остальных функций API,
// эндпоинт возвращает файл напрямую, а не JSON, поэтому обработка
// идет через создание временной ссылки для скачивания в браузере.
export async function downloadReport(format, statusFilter) {
  const params = new URLSearchParams();
  if (statusFilter) {
    params.set("status_filter", statusFilter);
  }

  const url = `${API_BASE}/api/export/${format}${params.toString() ? "?" + params.toString() : ""}`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Не удалось сформировать отчет: ${response.status}`);
  }

  const blob = await response.blob();
  const downloadUrl = window.URL.createObjectURL(blob);
  const extension = format === "pdf" ? "pdf" : "md";

  const link = document.createElement("a");
  link.href = downloadUrl;
  link.download = `hypotheses_report.${extension}`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(downloadUrl);
}

export async function getGraph() {
  const response = await fetch(`${API_BASE}/api/graph/`);
  return handleResponse(response);
}

export async function addWebSource(url) {
  const response = await fetch(`${API_BASE}/api/documents/web-source`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });

  return handleResponse(response);
}
