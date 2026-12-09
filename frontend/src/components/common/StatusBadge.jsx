export default function StatusBadge({ tone = 'neutral', children }) {
  const styles = {
    neutral: 'border-slate-200 bg-slate-100 text-slate-700',
    violet: 'border-violet-200 bg-violet-50 text-violet-700',
    navy: 'border-slate-300 bg-[#0B1528] text-white',
    emerald: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    amber: 'border-amber-200 bg-amber-50 text-amber-800',
    rose: 'border-rose-200 bg-rose-50 text-rose-700',
  };

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        styles[tone] || styles.neutral
      }`}
    >
      {children}
    </span>
  );
}
