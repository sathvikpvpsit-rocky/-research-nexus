import { useState } from 'react';
import {
  Settings,
  RefreshCw,
  Save,
  Trash2,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Wrench,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import { useResearch } from '../context/ResearchContext';

export default function SettingsPage() {
  const {
    settings,
    updateSettings,
    backendStatus,
    refreshBackendStatus,
    resetWorkspaceData,
  } = useResearch();

  const [form, setForm] = useState(settings);
  const [saved, setSaved] = useState(false);
  const [showDiagnostics, setShowDiagnostics] = useState(false);

  const handleSave = (e) => {
    e.preventDefault();
    updateSettings(form);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Customize your academic profile, default citation style, and workspace preferences."
        badge="Preferences"
      />

      <form onSubmit={handleSave} className="space-y-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Researcher Profile */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center gap-2">
              <Settings className="h-4 w-4 text-violet-600" />
              <h2 className="text-base font-bold text-[#0B1528]">Academic Profile</h2>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Researcher Display Name
              </label>
              <input
                type="text"
                value={form.researcherName}
                onChange={(e) => setForm((f) => ({ ...f, researcherName: e.target.value }))}
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Department / Institution
              </label>
              <input
                type="text"
                value={form.institution}
                onChange={(e) => setForm((f) => ({ ...f, institution: e.target.value }))}
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>
          </section>

          {/* Academic Workflow Preferences */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-bold text-[#0B1528]">Research Preferences</h2>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Default Citation Format
              </label>
              <select
                value={form.defaultCitationStyle}
                onChange={(e) => setForm((f) => ({ ...f, defaultCitationStyle: e.target.value }))}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              >
                <option value="APA">APA 7th Edition</option>
                <option value="IEEE">IEEE</option>
                <option value="MLA">MLA 9th Edition</option>
                <option value="BibTeX">BibTeX</option>
              </select>
            </div>

            <div className="rounded-xl border border-slate-100 bg-slate-50 p-4">
              <p className="text-xs font-semibold text-slate-700">Bookmarks & Display State</p>
              <p className="mt-1 text-xs text-slate-500">
                Reset starred paper bookmarks and recently viewed timestamps stored in this
                browser without deleting papers in your library.
              </p>
              <button
                type="button"
                onClick={resetWorkspaceData}
                className="mt-3 inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Reset Browser Preferences
              </button>
            </div>
          </section>
        </div>

        {/* Save Bar */}
        <div className="flex items-center justify-end rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <button
            type="submit"
            className="inline-flex items-center gap-2 rounded-xl bg-[#0B1528] px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-[#13213c]"
          >
            {saved ? (
              <>
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Preferences Saved
              </>
            ) : (
              <>
                <Save className="h-4 w-4 text-violet-300" />
                Save Preferences
              </>
            )}
          </button>
        </div>

        {/* Collapsible Administration & Developer Diagnostics */}
        <section className="rounded-2xl border border-slate-200 bg-white shadow-xs">
          <button
            type="button"
            onClick={() => setShowDiagnostics((prev) => !prev)}
            className="flex w-full items-center justify-between px-6 py-4 text-left"
          >
            <div className="flex items-center gap-2.5">
              <Wrench className="h-4 w-4 text-slate-500" />
              <div>
                <p className="text-sm font-semibold text-[#0B1528]">
                  Administration & Diagnostics
                </p>
                <p className="text-xs text-slate-500">
                  Technical service connectivity controls for administrators
                </p>
              </div>
            </div>
            {showDiagnostics ? (
              <ChevronUp className="h-4 w-4 text-slate-500" />
            ) : (
              <ChevronDown className="h-4 w-4 text-slate-500" />
            )}
          </button>

          {showDiagnostics ? (
            <div className="space-y-4 border-t border-slate-100 px-6 py-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-700">Service Health</span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    backendStatus.connected
                      ? 'bg-emerald-50 text-emerald-700'
                      : 'bg-amber-50 text-amber-800'
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      backendStatus.connected ? 'bg-emerald-500' : 'bg-amber-500'
                    }`}
                  />
                  {backendStatus.connected ? 'Connected' : 'Unavailable'}
                </span>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Service Endpoint URL
                </label>
                <div className="flex gap-2">
                  <input
                    type="url"
                    value={form.apiBaseUrl}
                    onChange={(e) => setForm((f) => ({ ...f, apiBaseUrl: e.target.value }))}
                    placeholder="http://localhost:5000"
                    className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2 font-mono text-xs focus:border-violet-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={refreshBackendStatus}
                    disabled={backendStatus.checking}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${backendStatus.checking ? 'animate-spin' : ''}`}
                    />
                    Test
                  </button>
                </div>
              </div>
            </div>
          ) : null}
        </section>
      </form>
    </div>
  );
}
