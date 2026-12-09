import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Menu, Search, UploadCloud, Bot, LogOut } from 'lucide-react';
import { useResearch } from '../../context/ResearchContext';

export default function TopBar({ onOpenMobileMenu }) {
  const [query, setQuery] = useState('');
  const navigate = useNavigate();
  const { settings, logHistory, currentUser, logoutAccount } = useResearch();

  const handleLogout = async () => {
    await logoutAccount();
    navigate('/login');
  };

  const handleQuickSearch = (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    logHistory({
      type: 'search',
      title: `Quick search: "${trimmed}"`,
      detail: 'Dispatched from top navigation search bar',
      route: `/discover?q=${encodeURIComponent(trimmed)}`,
    });
    navigate(`/discover?q=${encodeURIComponent(trimmed)}`);
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/90 backdrop-blur-md">
      <div className="flex h-16 items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex flex-1 items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 hover:text-[#0B1528] lg:hidden"
            aria-label="Open navigation menu"
          >
            <Menu className="h-5 w-5" />
          </button>

          <form onSubmit={handleQuickSearch} className="relative w-full max-w-md">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search research topics, keywords, or papers..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2 pr-4 pl-10 text-sm text-slate-900 placeholder-slate-400 transition focus:border-violet-500 focus:bg-white focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
            />
          </form>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => navigate('/assistant')}
            className="hidden items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-3 py-2 text-xs font-semibold text-violet-700 transition hover:bg-violet-100 sm:inline-flex"
          >
            <Bot className="h-4 w-4" />
            Ask AI
          </button>

          <button
            type="button"
            onClick={() => navigate('/upload')}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#0B1528] px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-[#13213c]"
          >
            <UploadCloud className="h-4 w-4 text-violet-300" />
            <span>Upload Paper</span>
          </button>

          <div className="hidden items-center gap-2 border-l border-slate-200 pl-3 md:flex">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-violet-600 to-purple-700 text-xs font-bold text-white">
              {((currentUser?.full_name || settings.researcherName || 'R')[0]).toUpperCase()}
            </div>
            <div className="max-w-[130px] truncate text-xs font-medium text-slate-700">
              {currentUser?.full_name || settings.researcherName || 'Researcher'}
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-2.5 py-2 text-xs font-medium text-slate-600 transition hover:bg-slate-100 hover:text-[#0B1528]"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Sign Out</span>
          </button>
        </div>
      </div>
    </header>
  );
}
