import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import ErrorBoundary from './components/common/ErrorBoundary';
import AppLayout from './components/layout/AppLayout';
import { ResearchProvider, useResearch } from './context/ResearchContext';
import DashboardPage from './pages/DashboardPage';
import DiscoverResearchPage from './pages/DiscoverResearchPage';
import UploadPapersPage from './pages/UploadPapersPage';
import AssistantPage from './pages/AssistantPage';
import SummarizerPage from './pages/SummarizerPage';
import CitationGeneratorPage from './pages/CitationGeneratorPage';
import TopicExplorerPage from './pages/TopicExplorerPage';
import LibraryPage from './pages/LibraryPage';
import HistoryPage from './pages/HistoryPage';
import SettingsPage from './pages/SettingsPage';
import PromptEngineeringPage from './pages/PromptEngineeringPage';
import EvaluationPage from './pages/EvaluationPage';
import PaperComparisonPage from './pages/PaperComparisonPage';
import WorkspacePage from './pages/WorkspacePage';
import ResearchNotesPage from './pages/ResearchNotesPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';

function ProtectedAppRoute({ children }) {
  const { isAuthenticated, authReady } = useResearch();
  if (!authReady) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-sm font-medium text-slate-600">
        Verifying researcher session...
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <ErrorBoundary>
      <ResearchProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              element={
                <ProtectedAppRoute>
                  <AppLayout />
                </ProtectedAppRoute>
              }
            >
              <Route path="/" element={<DashboardPage />} />
              <Route path="/discover" element={<DiscoverResearchPage />} />
              <Route path="/upload" element={<UploadPapersPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/summarizer" element={<SummarizerPage />} />
              <Route path="/citations" element={<CitationGeneratorPage />} />
              <Route path="/topics" element={<TopicExplorerPage />} />
              <Route path="/prompts" element={<PromptEngineeringPage />} />
              <Route path="/evaluation" element={<EvaluationPage />} />
              <Route path="/compare" element={<PaperComparisonPage />} />
              <Route path="/workspace" element={<WorkspacePage />} />
              <Route path="/notes" element={<ResearchNotesPage />} />
              <Route path="/library" element={<LibraryPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ResearchProvider>
    </ErrorBoundary>
  );
}
