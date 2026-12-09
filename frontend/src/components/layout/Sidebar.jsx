import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Compass,
  UploadCloud,
  Bot,
  FileSpreadsheet,
  Quote,
  Network,
  Library,
  History,
  Settings,
  Sparkles,
  X,
  Wand2,
  BarChart3,
  GitCompare,
  Briefcase,
  NotebookPen,
} from 'lucide-react';
import { useResearch } from '../../context/ResearchContext';

const NAV_SECTIONS = [
  {
    label: 'Workspace',
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
      { to: '/discover', label: 'Discover Research', icon: Compass },
      { to: '/upload', label: 'Upload Research Papers', icon: UploadCloud },
    ],
  },
  {
    label: 'AI & Analysis',
    items: [
      { to: '/assistant', label: 'AI Research Assistant', icon: Bot },
      { to: '/summarizer', label: 'Paper Summarizer', icon: FileSpreadsheet },
      { to: '/citations', label: 'Citation Generator', icon: Quote },
      { to: '/topics', label: 'Topic Explorer', icon: Network },
      { to: '/prompts', label: 'Prompt Engineering', icon: Wand2 },
      { to: '/evaluation', label: 'AI Evaluation', icon: BarChart3 },
      { to: '/compare', label: 'Paper Comparison', icon: GitCompare },
    ],
  },
  {
    label: 'Knowledge Base',
    items: [
      { to: '/library', label: 'My Research Library', icon: Library },
      { to: '/workspace', label: 'Personal Workspace', icon: Briefcase },
      { to: '/notes', label: 'Research Notes', icon: NotebookPen },
      { to: '/history', label: 'Research History', icon: History },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export default function Sidebar({ mobileOpen, onClose }) {
  const { stats, settings } = useResearch();

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0B1528] text-slate-200">
      {/* Brand Header */}
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
        <NavLink to="/" onClick={onClose} className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-purple-700 text-white shadow-lg shadow-violet-900/40">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <p className="font-display text-sm font-bold tracking-tight text-white">
              Research Nexus
            </p>
            <p className="text-[11px] font-medium text-violet-300/90">
              Academic Research Assistant
            </p>
          </div>
        </NavLink>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation Sections */}
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5" aria-label="Primary Navigation">
        {NAV_SECTIONS.map((section) => (
          <div key={section.label}>
            <p className="mb-2 px-3 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
              {section.label}
            </p>
            <ul className="space-y-1">
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      onClick={onClose}
                      className={({ isActive }) =>
                        `group flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 ${
                          isActive
                            ? 'bg-gradient-to-r from-violet-600 to-purple-600 text-white shadow-md shadow-violet-950/50'
                            : 'text-slate-300 hover:bg-white/8 hover:text-white'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <span className="flex items-center gap-3 truncate">
                            <Icon
                              className={`h-4 w-4 shrink-0 transition ${
                                isActive
                                  ? 'text-white'
                                  : 'text-slate-400 group-hover:text-violet-300'
                              }`}
                            />
                            <span className="truncate">{item.label}</span>
                          </span>
                          {item.to === '/library' && stats.totalPapers > 0 ? (
                            <span
                              className={`ml-2 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                isActive
                                  ? 'bg-white/20 text-white'
                                  : 'bg-white/10 text-violet-200'
                              }`}
                            >
                              {stats.totalPapers}
                            </span>
                          ) : null}
                        </>
                      )}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Academic Workspace Summary Card */}
      <div className="border-t border-white/10 p-4">
        <div className="rounded-xl border border-white/10 bg-[#13213c] p-3">
          <p className="text-xs font-semibold text-white">Academic Workspace</p>
          <p className="mt-1 truncate text-[11px] text-violet-200/90">
            {settings.institution || 'Research & Literature Hub'}
          </p>
          <p className="mt-1.5 text-[11px] text-slate-400">
            {stats.totalPapers} {stats.totalPapers === 1 ? 'paper' : 'papers'} ·{' '}
            {stats.citationsGenerated}{' '}
            {stats.citationsGenerated === 1 ? 'citation' : 'citations'}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden w-68 shrink-0 border-r border-slate-200 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw] shadow-2xl">{sidebarContent}</aside>
        </div>
      ) : null}
    </>
  );
}
