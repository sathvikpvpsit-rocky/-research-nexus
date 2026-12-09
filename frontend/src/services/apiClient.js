const DEFAULT_TIMEOUT_MS = 45000;
const AI_TIMEOUT_MS = 60000;
export const AUTH_TOKEN_STORAGE_KEY = 'rn_auth_token_v1';

let unauthorizedHandler = null;

export function registerUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export function getStoredAuthToken() {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function setStoredAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export function getDefaultApiBaseUrl() {
  return (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000').replace(/\/+$/, '');
}

async function requestApi(baseUrl, path, options = {}) {
  const cleanBase = (baseUrl || getDefaultApiBaseUrl()).replace(/\/+$/, '');
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), options.timeoutMs || DEFAULT_TIMEOUT_MS);

  const isFormData = options.body instanceof FormData;
  const token = getStoredAuthToken();
  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token && !options.skipAuth ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  try {
    const response = await fetch(`${cleanBase}${path}`, {
      ...options,
      signal: controller.signal,
      headers,
    });

    let payload = null;
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      payload = await response.json();
    }

    if (!response.ok) {
      if (
        response.status === 401 &&
        !options.skipAuth &&
        typeof unauthorizedHandler === 'function'
      ) {
        unauthorizedHandler();
      }
      return {
        ok: false,
        status: response.status,
        error: payload?.error || 'This feature is temporarily unavailable. Please try again.',
        data: payload,
      };
    }

    return {
      ok: true,
      status: response.status,
      data: payload,
    };
  } catch (err) {
    const isTimeout = err?.name === 'AbortError';
    return {
      ok: false,
      status: 0,
      offline: true,
      error: isTimeout
        ? 'The request took longer than expected. Please try again.'
        : 'This feature is temporarily unavailable. Please try again.',
    };
  } finally {
    clearTimeout(timeoutId);
  }
}

export function checkBackendHealth(baseUrl) {
  return requestApi(baseUrl, '/api/health', { method: 'GET', timeoutMs: 45000 });
}

export function fetchDashboardStats(baseUrl) {
  return requestApi(baseUrl, '/api/dashboard/stats', { method: 'GET' });
}

export function fetchPapers(baseUrl, { q = '', year = '' } = {}) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (year && year !== 'all') params.set('year', year);
  const qs = params.toString();
  return requestApi(baseUrl, `/api/papers${qs ? `?${qs}` : ''}`, { method: 'GET' });
}

export function fetchPaperById(baseUrl, paperId) {
  return requestApi(baseUrl, `/api/papers/${paperId}`, { method: 'GET' });
}

export function uploadPaperRequest(baseUrl, formData) {
  return requestApi(baseUrl, '/api/papers/upload', {
    method: 'POST',
    body: formData,
    timeoutMs: 90000,
  });
}

export function reindexPaperRequest(baseUrl, paperId) {
  return requestApi(baseUrl, `/api/papers/${paperId}/reindex`, {
    method: 'POST',
    timeoutMs: 90000,
  });
}

export function deletePaperRequest(baseUrl, paperId) {
  return requestApi(baseUrl, `/api/papers/${paperId}`, { method: 'DELETE' });
}

export function fetchCitations(baseUrl, paperId = null) {
  const qs = paperId ? `?paper_id=${encodeURIComponent(paperId)}` : '';
  return requestApi(baseUrl, `/api/citations${qs}`, { method: 'GET' });
}

export function createCitationRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/citations', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deleteCitationRequest(baseUrl, citationId) {
  return requestApi(baseUrl, `/api/citations/${citationId}`, { method: 'DELETE' });
}

export function fetchHistory(baseUrl, action = '') {
  const qs = action && action !== 'all' ? `?action=${encodeURIComponent(action)}` : '';
  return requestApi(baseUrl, `/api/history${qs}`, { method: 'GET' });
}

export function addHistoryRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/history', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function clearHistoryRequest(baseUrl) {
  return requestApi(baseUrl, '/api/history', { method: 'DELETE' });
}

// Generative AI endpoints
export function fetchPromptCatalog(baseUrl) {
  return requestApi(baseUrl, '/api/ai/prompts', { method: 'GET' });
}

export function fetchAiStatus(baseUrl, model = '') {
  const qs = model ? `?model=${encodeURIComponent(model)}` : '';
  return requestApi(baseUrl, `/api/ai/status${qs}`, { method: 'GET' });
}

export function queryResearchAssistant(baseUrl, payload) {
  return requestApi(baseUrl, '/api/ai/chat', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function summarizePaperRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/ai/summarize', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function exploreTopicRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/ai/explore-topic', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function generateQuestionsRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/ai/generate-questions', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function literatureAssistantRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/ai/literature-assistant', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

// Semantic search & literature discovery endpoints
export function discoverPapersRequest(baseUrl, query, filters = {}) {
  const params = new URLSearchParams({ q: query, ...filters });
  return requestApi(baseUrl, `/api/discover?${params.toString()}`, {
    method: 'GET',
    timeoutMs: 30000,
  });
}

export function recommendPapersRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/discover/recommend', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function extractResearchInsightsRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/discover/insights', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function comparePaperMethodologiesRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/discover/compare', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function fetchSavedComparisons(baseUrl, limit = 30) {
  return requestApi(baseUrl, `/api/discover/comparisons?limit=${limit}`, { method: 'GET' });
}

export function deleteSavedComparisonRequest(baseUrl, comparisonId) {
  return requestApi(baseUrl, `/api/discover/comparisons/${comparisonId}`, {
    method: 'DELETE',
  });
}

// AI Response & RAG Evaluation endpoints
export function fetchEvaluations(baseUrl, limit = 50) {
  return requestApi(baseUrl, `/api/evaluations?limit=${limit}`, { method: 'GET' });
}

export function createEvaluationRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/evaluations', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function runAndEvaluateRagRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/evaluations/run-rag', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: AI_TIMEOUT_MS,
  });
}

export function deleteEvaluationRequest(baseUrl, evalId) {
  return requestApi(baseUrl, `/api/evaluations/${evalId}`, { method: 'DELETE' });
}

// Authentication endpoints
export function registerRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
    skipAuth: true,
  });
}

export function loginRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
    skipAuth: true,
  });
}

export function logoutRequest(baseUrl) {
  return requestApi(baseUrl, '/api/auth/logout', { method: 'POST' });
}

export function fetchCurrentUser(baseUrl) {
  return requestApi(baseUrl, '/api/auth/me', { method: 'GET' });
}

// Personal Research Workspace endpoints
export function fetchWorkspaceOverview(baseUrl) {
  return requestApi(baseUrl, '/api/workspace/overview', { method: 'GET' });
}

export function fetchSavedSummaries(baseUrl, limit = 50) {
  return requestApi(baseUrl, `/api/workspace/summaries?limit=${limit}`, { method: 'GET' });
}

export function saveSummaryRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/workspace/summaries', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deleteSavedSummaryRequest(baseUrl, summaryId) {
  return requestApi(baseUrl, `/api/workspace/summaries/${summaryId}`, { method: 'DELETE' });
}

export function fetchResearchFindings(baseUrl, q = '') {
  const qs = q ? `?q=${encodeURIComponent(q)}` : '';
  return requestApi(baseUrl, `/api/workspace/findings${qs}`, { method: 'GET' });
}

export function createResearchFindingRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/workspace/findings', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deleteResearchFindingRequest(baseUrl, findingId) {
  return requestApi(baseUrl, `/api/workspace/findings/${findingId}`, { method: 'DELETE' });
}

// Research Notes endpoints
export function fetchNotes(baseUrl, { q = '', topic = '', paperId = '' } = {}) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (topic && topic !== 'all') params.set('topic', topic);
  if (paperId) params.set('paper_id', paperId);
  const qs = params.toString();
  return requestApi(baseUrl, `/api/notes${qs ? `?${qs}` : ''}`, { method: 'GET' });
}

export function createNoteRequest(baseUrl, payload) {
  return requestApi(baseUrl, '/api/notes', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateNoteRequest(baseUrl, noteId, payload) {
  return requestApi(baseUrl, `/api/notes/${noteId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export function deleteNoteRequest(baseUrl, noteId) {
  return requestApi(baseUrl, `/api/notes/${noteId}`, { method: 'DELETE' });
}

export async function downloadExportFile(baseUrl, payload) {
  const cleanBase = (baseUrl || getDefaultApiBaseUrl()).replace(/\/+$/, '');
  const token = getStoredAuthToken();
  try {
    const response = await fetch(`${cleanBase}/api/export`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const errData = await response.json().catch(() => null);
      return { ok: false, error: errData?.error || 'Unable to export document right now.' };
    }
    const blob = await response.blob();
    const disp = response.headers.get('content-disposition') || '';
    const match = disp.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `research_export.${payload.format || 'pdf'}`;
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
    return { ok: true, filename };
  } catch {
    return { ok: false, error: 'Unable to export document right now.' };
  }
}
