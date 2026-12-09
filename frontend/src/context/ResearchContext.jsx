import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  addHistoryRequest,
  checkBackendHealth,
  clearHistoryRequest,
  createCitationRequest,
  deleteCitationRequest,
  deletePaperRequest,
  fetchCitations,
  fetchCurrentUser,
  fetchDashboardStats,
  fetchHistory,
  fetchPapers,
  getDefaultApiBaseUrl,
  getStoredAuthToken,
  loginRequest,
  logoutRequest,
  registerRequest,
  registerUnauthorizedHandler,
  reindexPaperRequest,
  setStoredAuthToken,
  uploadPaperRequest,
} from '../services/apiClient';

const STORAGE_KEYS = {
  STARRED_IDS: 'rn_starred_ids_v2',
  ACCESSED_MAP: 'rn_accessed_map_v2',
  SETTINGS: 'rn_settings_v1',
  USER: 'rn_auth_user_v1',
};

const DEFAULT_SETTINGS = {
  researcherName: 'Researcher',
  institution: 'Department of Computer Science & Engineering',
  apiBaseUrl: getDefaultApiBaseUrl(),
  preferredModel: 'llama-3.3-70b-versatile',
  embeddingModel: 'sentence-transformers/all-MiniLM-L6-v2',
  defaultCitationStyle: 'APA',
};

function safeReadStorage(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) ?? fallback;
  } catch {
    return fallback;
  }
}

function safeWriteStorage(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota or private mode errors
  }
}

function normalizePaper(row, starredIds, accessedMap) {
  return {
    id: row.id,
    title: row.title,
    authors: row.authors || 'Unspecified Author',
    year: row.publication_year ? String(row.publication_year) : '',
    venue: row.journal || '',
    abstract: row.abstract || '',
    notes: row.abstract || '',
    doi: row.doi || '',
    fileName: row.file_path || 'No PDF attached',
    fileSize: row.file_size || 0,
    fileType: row.file_path ? 'PDF' : 'METADATA',
    tags: [],
    starred: starredIds.includes(row.id),
    uploadedAt: row.upload_date,
    lastAccessedAt: accessedMap[row.id] || row.upload_date,
    pageCount: row.page_count || 0,
    chunkCount: row.chunk_count || 0,
    processingStatus: row.processing_status || 'pending',
    processingMessage: row.processing_message || '',
    hasExtractedText: Boolean(row.has_extracted_text),
  };
}

function normalizeHistoryItem(row) {
  const routeByAction = {
    upload: '/library',
    paper_create: '/library',
    paper_delete: '/library',
    library: '/library',
    citation: '/citations',
    citation_delete: '/citations',
    search: '/discover',
    topic: '/topics',
    assistant: '/assistant',
    summary: '/summarizer',
  };

  const detailByAction = {
    upload: 'Paper uploaded to library',
    paper_create: 'Added to library',
    paper_delete: 'Removed from library',
    library: 'Library update',
    citation: 'Saved citation',
    citation_delete: 'Removed citation',
    search: 'Literature search',
    topic: 'Topic exploration',
    assistant: 'AI Research Assistant',
    summary: 'Paper summary',
  };

  const cleanTitle = (row.description || '')
    .replace(/\s*\([^)]*(?:gpt|llama|qwen|allam|model)[^)]*\)/gi, '')
    .trim();

  return {
    id: row.id,
    type: row.action,
    title: cleanTitle || row.description,
    detail: detailByAction[row.action] || 'Workspace activity',
    timestamp: row.created_at,
    route: routeByAction[row.action] || '/',
  };
}

const ResearchContext = createContext(null);

export function ResearchProvider({ children }) {
  const [rawPapers, setRawPapers] = useState([]);
  const [savedCitations, setSavedCitations] = useState([]);
  const [rawHistory, setRawHistory] = useState([]);
  const [dashboardData, setDashboardData] = useState({
    total_papers: 0,
    total_citations: 0,
    history_count: 0,
    activities_count: 0,
    total_storage_kb: 0,
  });

  const [starredIds, setStarredIds] = useState(() =>
    safeReadStorage(STORAGE_KEYS.STARRED_IDS, [])
  );
  const [accessedMap, setAccessedMap] = useState(() =>
    safeReadStorage(STORAGE_KEYS.ACCESSED_MAP, {})
  );
  const [settings, setSettings] = useState(() => {
    const saved = safeReadStorage(STORAGE_KEYS.SETTINGS, {});
    const envApiBase = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
    const merged = {
      ...DEFAULT_SETTINGS,
      ...saved,
    };
    if (envApiBase) {
      merged.apiBaseUrl = envApiBase;
    }
    return merged;
  });

  const [dataLoading, setDataLoading] = useState(true);
  const [apiError, setApiError] = useState('');
  const [authToken, setAuthToken] = useState(() => getStoredAuthToken());
  const [currentUser, setCurrentUser] = useState(() =>
    safeReadStorage(STORAGE_KEYS.USER, null)
  );
  const [authReady, setAuthReady] = useState(false);
  const [backendStatus, setBackendStatus] = useState({
    checked: false,
    connected: false,
    aiConfigured: false,
    defaultAiModel: 'llama-3.3-70b-versatile',
    allowedModels: [],
    checking: false,
    message: 'Connecting...',
    lastCheckedAt: null,
  });

  useEffect(() => {
    safeWriteStorage(STORAGE_KEYS.STARRED_IDS, starredIds);
  }, [starredIds]);

  useEffect(() => {
    safeWriteStorage(STORAGE_KEYS.ACCESSED_MAP, accessedMap);
  }, [accessedMap]);

  useEffect(() => {
    safeWriteStorage(STORAGE_KEYS.SETTINGS, settings);
  }, [settings]);

  const syncWorkspaceFromBackend = useCallback(async () => {
    if (!getStoredAuthToken()) {
      setRawPapers([]);
      setSavedCitations([]);
      setRawHistory([]);
      setDashboardData({
        total_papers: 0,
        total_citations: 0,
        history_count: 0,
        activities_count: 0,
        total_storage_kb: 0,
      });
      setDataLoading(false);
      return false;
    }

    setDataLoading(true);
    setApiError('');

    const [statsRes, papersRes, citationsRes, historyRes] = await Promise.all([
      fetchDashboardStats(settings.apiBaseUrl),
      fetchPapers(settings.apiBaseUrl),
      fetchCitations(settings.apiBaseUrl),
      fetchHistory(settings.apiBaseUrl),
    ]);

    if (!statsRes.ok || !papersRes.ok || !citationsRes.ok || !historyRes.ok) {
      const firstErr =
        statsRes.error || papersRes.error || citationsRes.error || historyRes.error;
      setApiError(firstErr || 'Unable to load workspace data. Please try again.');
      setDataLoading(false);
      return false;
    }

    setDashboardData(
      statsRes.data?.stats || {
        total_papers: 0,
        total_citations: 0,
        history_count: 0,
        activities_count: 0,
        total_storage_kb: 0,
      }
    );
    setRawPapers(Array.isArray(papersRes.data?.papers) ? papersRes.data.papers : []);
    setSavedCitations(
      Array.isArray(citationsRes.data?.citations) ? citationsRes.data.citations : []
    );
    setRawHistory(Array.isArray(historyRes.data?.history) ? historyRes.data.history : []);
    setBackendStatus((prev) => ({
      ...prev,
      checked: true,
      connected: true,
      checking: false,
      message: 'Workspace services active',
    }));
    setDataLoading(false);
    return true;
  }, [settings.apiBaseUrl]);

  const refreshBackendStatus = useCallback(async () => {
    setBackendStatus((prev) => ({ ...prev, checking: true }));
    const res = await checkBackendHealth(settings.apiBaseUrl);
    const connected = Boolean(res.ok);

    const allowedModels = Array.isArray(res.data?.ai?.allowed_models)
      ? res.data.ai.allowed_models
      : [];
    const defaultAiModel = res.data?.ai?.default_model || 'openai/gpt-oss-120b';

    setBackendStatus({
      checked: true,
      connected,
      aiConfigured: Boolean(res.data?.ai?.configured),
      defaultAiModel,
      allowedModels,
      checking: false,
      message: connected
        ? 'Workspace services active'
        : 'Service temporarily unavailable',
      lastCheckedAt: new Date().toISOString(),
    });

    if (connected && allowedModels.length > 0) {
      setSettings((prev) =>
        allowedModels.includes(prev.preferredModel)
          ? prev
          : { ...prev, preferredModel: defaultAiModel }
      );
    }

    if (connected) {
      if (getStoredAuthToken()) {
        const meRes = await fetchCurrentUser(settings.apiBaseUrl);
        if (meRes.ok && meRes.data?.user) {
          setCurrentUser(meRes.data.user);
          safeWriteStorage(STORAGE_KEYS.USER, meRes.data.user);
          setSettings((prev) => ({
            ...prev,
            researcherName: meRes.data.user.full_name,
            institution: meRes.data.user.institution || prev.institution,
          }));
          await syncWorkspaceFromBackend();
        } else {
          setStoredAuthToken('');
          setAuthToken('');
          setCurrentUser(null);
          safeWriteStorage(STORAGE_KEYS.USER, null);
          setDataLoading(false);
        }
      } else {
        setDataLoading(false);
      }
    } else {
      setDataLoading(false);
      setApiError('Some workspace services are temporarily unavailable. Please try again.');
    }
    setAuthReady(true);

    return res;
  }, [settings.apiBaseUrl, syncWorkspaceFromBackend]);

  const applyAuthenticatedSession = useCallback(
    async (authPayload) => {
      const token = authPayload?.access_token || '';
      const user = authPayload?.user || null;
      setStoredAuthToken(token);
      setAuthToken(token);
      setCurrentUser(user);
      safeWriteStorage(STORAGE_KEYS.USER, user);
      if (user) {
        setSettings((prev) => ({
          ...prev,
          researcherName: user.full_name,
          institution: user.institution || prev.institution,
        }));
      }
      setAuthReady(true);
      await syncWorkspaceFromBackend();
    },
    [syncWorkspaceFromBackend]
  );

  const clearLocalSession = useCallback(() => {
    setStoredAuthToken('');
    setAuthToken('');
    setCurrentUser(null);
    safeWriteStorage(STORAGE_KEYS.USER, null);
    setRawPapers([]);
    setSavedCitations([]);
    setRawHistory([]);
    setDashboardData({
      total_papers: 0,
      total_citations: 0,
      history_count: 0,
      activities_count: 0,
      total_storage_kb: 0,
    });
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      clearLocalSession();
    });
    return () => registerUnauthorizedHandler(null);
  }, [clearLocalSession]);

  const registerAccount = useCallback(
    async (payload) => {
      const res = await registerRequest(settings.apiBaseUrl, payload);
      if (res.ok && res.data?.access_token) {
        await applyAuthenticatedSession(res.data);
      }
      return res;
    },
    [settings.apiBaseUrl, applyAuthenticatedSession]
  );

  const loginAccount = useCallback(
    async (payload) => {
      const res = await loginRequest(settings.apiBaseUrl, payload);
      if (res.ok && res.data?.access_token) {
        await applyAuthenticatedSession(res.data);
      }
      return res;
    },
    [settings.apiBaseUrl, applyAuthenticatedSession]
  );

  const logoutAccount = useCallback(async () => {
    if (getStoredAuthToken()) {
      await logoutRequest(settings.apiBaseUrl);
    }
    clearLocalSession();
  }, [settings.apiBaseUrl, clearLocalSession]);

  useEffect(() => {
    refreshBackendStatus();
  }, [refreshBackendStatus]);

  const uploadPaper = useCallback(
    async (formData) => {
      const res = await uploadPaperRequest(settings.apiBaseUrl, formData);
      if (res.ok) {
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const reindexPaper = useCallback(
    async (paperId) => {
      const res = await reindexPaperRequest(settings.apiBaseUrl, paperId);
      if (res.ok) {
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const deletePaper = useCallback(
    async (paperId) => {
      const res = await deletePaperRequest(settings.apiBaseUrl, paperId);
      if (res.ok) {
        setStarredIds((prev) => prev.filter((id) => id !== paperId));
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const saveCitation = useCallback(
    async ({ paperId = null, citationStyle, citationText }) => {
      const res = await createCitationRequest(settings.apiBaseUrl, {
        paper_id: paperId || null,
        citation_style: citationStyle,
        citation_text: citationText,
      });
      if (res.ok) {
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const deleteCitation = useCallback(
    async (citationId) => {
      const res = await deleteCitationRequest(settings.apiBaseUrl, citationId);
      if (res.ok) {
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const logHistory = useCallback(
    async (entry) => {
      const res = await addHistoryRequest(settings.apiBaseUrl, {
        action: entry.type || 'activity',
        description: entry.title || entry.detail || 'Workspace activity',
      });
      if (res.ok) {
        await syncWorkspaceFromBackend();
      }
      return res;
    },
    [settings.apiBaseUrl, syncWorkspaceFromBackend]
  );

  const clearHistory = useCallback(async () => {
    const res = await clearHistoryRequest(settings.apiBaseUrl);
    if (res.ok) {
      await syncWorkspaceFromBackend();
    }
    return res;
  }, [settings.apiBaseUrl, syncWorkspaceFromBackend]);

  const touchPaperAccess = useCallback((paperId) => {
    const now = new Date().toISOString();
    setAccessedMap((prev) => ({ ...prev, [paperId]: now }));
  }, []);

  const toggleStarPaper = useCallback((paperId) => {
    setStarredIds((prev) =>
      prev.includes(paperId) ? prev.filter((id) => id !== paperId) : [...prev, paperId]
    );
  }, []);

  const updateSettings = useCallback((partial) => {
    setSettings((prev) => ({ ...prev, ...partial }));
  }, []);

  const resetWorkspaceData = useCallback(() => {
    setStarredIds([]);
    setAccessedMap({});
  }, []);

  const papers = useMemo(
    () => rawPapers.map((row) => normalizePaper(row, starredIds, accessedMap)),
    [rawPapers, starredIds, accessedMap]
  );

  const history = useMemo(() => rawHistory.map(normalizeHistoryItem), [rawHistory]);

  const recentPapers = useMemo(() => {
    return [...papers]
      .sort((a, b) => new Date(b.lastAccessedAt) - new Date(a.lastAccessedAt))
      .slice(0, 5);
  }, [papers]);

  const stats = useMemo(
    () => ({
      totalPapers: dashboardData.total_papers ?? papers.length,
      starredPapers: papers.filter((p) => p.starred).length,
      citationsGenerated: dashboardData.total_citations ?? savedCitations.length,
      historyEvents: dashboardData.history_count ?? history.length,
      activitiesCount: dashboardData.activities_count ?? history.length,
      totalStorageKb: dashboardData.total_storage_kb ?? 0,
    }),
    [dashboardData, papers, savedCitations.length, history.length]
  );

  const value = {
    papers,
    recentPapers,
    history,
    savedCitations,
    settings,
    stats,
    dataLoading,
    apiError,
    backendStatus,
    currentUser,
    isAuthenticated: Boolean(authToken && currentUser),
    authReady,
    registerAccount,
    loginAccount,
    logoutAccount,
    refreshBackendStatus,
    syncWorkspaceFromBackend,
    uploadPaper,
    reindexPaper,
    deletePaper,
    saveCitation,
    deleteCitation,
    logHistory,
    clearHistory,
    touchPaperAccess,
    toggleStarPaper,
    updateSettings,
    resetWorkspaceData,
  };

  return <ResearchContext.Provider value={value}>{children}</ResearchContext.Provider>;
}

export function useResearch() {
  const ctx = useContext(ResearchContext);
  if (!ctx) {
    throw new Error('useResearch must be used inside ResearchProvider');
  }
  return ctx;
}
