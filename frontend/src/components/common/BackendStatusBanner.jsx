import { AlertCircle, RefreshCw } from 'lucide-react';
import { useResearch } from '../../context/ResearchContext';

export default function BackendStatusBanner({ requireAi = false }) {
  const { backendStatus, refreshBackendStatus } = useResearch();

  const serviceReady =
    backendStatus.connected && (!requireAi || backendStatus.aiConfigured);

  if (!backendStatus.checked || serviceReady) {
    return null;
  }

  return (
    <div className="mb-5 flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3.5 text-sm text-amber-950 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div>
          <p className="font-semibold">Service Temporarily Unavailable</p>
          <p className="mt-0.5 text-xs text-amber-900/90">
            This feature is temporarily unavailable. Please try again in a moment.
          </p>
        </div>
      </div>
      <button
        type="button"
        onClick={refreshBackendStatus}
        disabled={backendStatus.checking}
        className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-900 transition hover:bg-amber-100/60 disabled:opacity-50 sm:self-auto"
      >
        <RefreshCw className={`h-3.5 w-3.5 ${backendStatus.checking ? 'animate-spin' : ''}`} />
        {backendStatus.checking ? 'Retrying...' : 'Try Again'}
      </button>
    </div>
  );
}
