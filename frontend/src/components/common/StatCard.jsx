export default function StatCard({ label, value, helper, icon: Icon, accent = 'violet' }) {
  const accentClasses = {
    violet: 'bg-violet-50 text-violet-700 border-violet-100',
    navy: 'bg-slate-100 text-[#0B1528] border-slate-200',
    purple: 'bg-purple-50 text-purple-700 border-purple-100',
    emerald: 'bg-emerald-50 text-emerald-700 border-emerald-100',
  };

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs transition duration-200 hover:border-violet-200 hover:shadow-md">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold tracking-wider text-slate-500 uppercase">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-[#0B1528]">{value}</p>
        </div>
        {Icon ? (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
              accentClasses[accent] || accentClasses.violet
            }`}
          >
            <Icon className="h-5 w-5" />
          </div>
        ) : null}
      </div>
      {helper ? <p className="mt-2.5 text-xs text-slate-500">{helper}</p> : null}
    </div>
  );
}
