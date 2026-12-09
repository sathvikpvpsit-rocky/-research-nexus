const TECHNIQUES = [
  { id: 'zero_shot', label: 'Zero-Shot Prompting' },
  { id: 'few_shot', label: 'Few-Shot Prompting' },
  { id: 'role_based', label: 'Role-Based Prompting' },
  { id: 'contextual', label: 'Contextual (RAG Grounded)' },
  { id: 'structured', label: 'Structured Output' },
];

const ROLES = [
  { id: 'research_assistant', label: 'Research Assistant' },
  { id: 'academic_researcher', label: 'Academic Researcher' },
  { id: 'scientific_reviewer', label: 'Scientific Paper Reviewer' },
  { id: 'methodology_expert', label: 'Research Methodology Expert' },
];

export default function PromptStrategySelector({
  technique,
  onTechniqueChange,
  role,
  onRoleChange,
  compact = false,
}) {
  return (
    <div
      className={`grid grid-cols-1 gap-2.5 ${
        technique === 'role_based' || !compact ? 'sm:grid-cols-2' : ''
      }`}
    >
      <div>
        <label className="mb-1 block text-xs font-semibold text-slate-700">
          Prompting Technique
        </label>
        <select
          value={technique}
          onChange={(e) => onTechniqueChange(e.target.value)}
          aria-label="Prompting technique"
          className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
        >
          {TECHNIQUES.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
      </div>

      {technique === 'role_based' || !compact ? (
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">
            Academic Role Persona
          </label>
          <select
            value={role}
            onChange={(e) => onRoleChange(e.target.value)}
            aria-label="Academic role persona"
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
          >
            {ROLES.map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))}
          </select>
        </div>
      ) : null}
    </div>
  );
}
