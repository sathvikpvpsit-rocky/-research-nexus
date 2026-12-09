import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

const SAFE_PROTOCOL_RE = /^(https?:|mailto:|\/|#)/i;

function safeUrlTransform(url) {
  const trimmed = (url || '').trim();
  if (!trimmed) return '';
  if (SAFE_PROTOCOL_RE.test(trimmed)) {
    return trimmed;
  }
  return '';
}

export default function MarkdownRenderer({ content, compact = false, className = '' }) {
  if (!content || typeof content !== 'string') {
    return null;
  }

  return (
    <div
      className={`min-w-0 max-w-full break-words text-sm text-slate-700 ${
        compact ? 'space-y-1.5' : 'space-y-2.5'
      } ${className}`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        urlTransform={safeUrlTransform}
        skipHtml
        components={{
          h1: ({ children }) => (
            <h1 className="mt-4 mb-2 border-b border-slate-200 pb-1.5 font-display text-lg font-bold text-[#0B1528] first:mt-0">
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2 className="mt-4 mb-2 font-display text-base font-bold text-[#0B1528] first:mt-0">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="mt-3 mb-1.5 font-display text-sm font-bold text-[#0B1528] first:mt-0">
              {children}
            </h3>
          ),
          h4: ({ children }) => (
            <h4 className="mt-2.5 mb-1 text-xs font-bold tracking-wide text-slate-800 uppercase first:mt-0">
              {children}
            </h4>
          ),
          p: ({ children }) => (
            <p className="leading-relaxed text-slate-700 last:mb-0">{children}</p>
          ),
          strong: ({ children }) => (
            <strong className="font-semibold text-[#0B1528]">{children}</strong>
          ),
          em: ({ children }) => <em className="italic text-slate-800">{children}</em>,
          ul: ({ children }) => (
            <ul className="my-2 list-disc space-y-1.5 pl-5 text-slate-700 marker:text-violet-600">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="my-2 list-decimal space-y-1.5 pl-5 text-slate-700 marker:font-semibold marker:text-[#0B1528]">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-relaxed [&>p]:inline">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="my-3 rounded-r-xl border-l-4 border-violet-400 bg-violet-50/50 py-2 pr-3 pl-4 text-slate-700 italic">
              {children}
            </blockquote>
          ),
          hr: () => <hr className="my-4 border-slate-200" />,
          a: ({ href, children }) => {
            if (!href) return <span className="text-slate-700">{children}</span>;
            return (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-violet-700 underline decoration-violet-300 underline-offset-2 transition hover:text-violet-900"
              >
                {children}
              </a>
            );
          },
          table: ({ children }) => (
            <div className="my-3 w-full overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-2xs">
              <table className="min-w-full border-collapse text-left text-xs">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="border-b border-slate-200 bg-slate-100/90 text-[#0B1528]">
              {children}
            </thead>
          ),
          tbody: ({ children }) => <tbody className="divide-y divide-slate-200">{children}</tbody>,
          tr: ({ children }) => <tr className="even:bg-slate-50/60">{children}</tr>,
          th: ({ children }) => (
            <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap text-[#0B1528]">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="px-3.5 py-2.5 align-top leading-relaxed text-slate-700">
              {children}
            </td>
          ),
          pre: ({ children }) => (
            <pre className="my-3 overflow-x-auto rounded-xl bg-[#0B1528] p-4 font-mono text-xs leading-relaxed text-slate-100 [&_code]:border-0 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-xs [&_code]:text-inherit">
              {children}
            </pre>
          ),
          code: ({ children }) => (
            <code className="rounded-md border border-violet-100 bg-violet-50 px-1.5 py-0.5 font-mono text-[12px] text-violet-800">
              {children}
            </code>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
