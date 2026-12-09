import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  X,
  Loader2,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import BackendStatusBanner from '../components/common/BackendStatusBanner';
import { useResearch } from '../context/ResearchContext';

const MAX_FILE_BYTES = 16 * 1024 * 1024; // 16 MB

export default function UploadPapersPage() {
  const navigate = useNavigate();
  const { uploadPaper } = useResearch();

  const [selectedFile, setSelectedFile] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [title, setTitle] = useState('');
  const [authors, setAuthors] = useState('');
  const [year, setYear] = useState(new Date().getFullYear().toString());
  const [journal, setJournal] = useState('');
  const [doi, setDoi] = useState('');
  const [abstractText, setAbstractText] = useState('');
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [uploadedPaper, setUploadedPaper] = useState(null);

  const validateAndLoadFile = (file) => {
    setError('');
    setUploadedPaper(null);
    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Invalid file type. Only PDF (.pdf) research papers are accepted.');
      return;
    }

    if (file.size === 0) {
      setError('The selected PDF file is empty.');
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setError('File exceeds the 16 MB upload limit.');
      return;
    }

    setSelectedFile(file);
    const derivedTitle = file.name.replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ');
    if (!title.trim()) {
      setTitle(derivedTitle);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) validateAndLoadFile(file);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setUploadedPaper(null);

    if (!selectedFile) {
      setError('Please select a PDF research paper to upload.');
      return;
    }
    if (!title.trim()) {
      setError('Please provide a paper title.');
      return;
    }
    if (year.trim() && !/^\d{4}$/.test(year.trim())) {
      setError('Publication year must be a 4-digit year (e.g., 2025).');
      return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('title', title.trim());
    formData.append('authors', authors.trim());
    formData.append('publication_year', year.trim());
    formData.append('journal', journal.trim());
    formData.append('doi', doi.trim());
    formData.append('abstract', abstractText.trim());

    setUploading(true);
    const res = await uploadPaper(formData);
    setUploading(false);

    if (!res.ok) {
      setError(res.error || 'This feature is temporarily unavailable. Please try again.');
      return;
    }

    const created = res.data?.paper;
    setUploadedPaper(created);
    setSelectedFile(null);
    setTitle('');
    setAuthors('');
    setJournal('');
    setDoi('');
    setAbstractText('');
  };

  const isWarningStatus =
    uploadedPaper &&
    (uploadedPaper.processing_status === 'scanned_no_text' ||
      uploadedPaper.processing_status === 'failed');

  return (
    <div>
      <PageHeader
        title="Upload Research Papers"
        description="Upload PDF research papers to extract text, index passages for search, and organize your library."
        badge="PDF Library"
      />

      <BackendStatusBanner />

      {uploadedPaper ? (
        <div
          className={`mb-6 flex flex-col justify-between gap-4 rounded-2xl border p-5 sm:flex-row sm:items-center ${
            isWarningStatus
              ? 'border-amber-200 bg-amber-50/80'
              : 'border-emerald-200 bg-emerald-50/80'
          }`}
        >
          <div className="flex items-start gap-3">
            {isWarningStatus ? (
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
            )}
            <div>
              <p
                className={`text-sm font-bold ${
                  isWarningStatus ? 'text-amber-950' : 'text-emerald-950'
                }`}
              >
                {uploadedPaper.processing_status === 'indexed'
                  ? 'Paper uploaded and ready for search & AI assistance'
                  : uploadedPaper.processing_status === 'scanned_no_text'
                    ? 'Paper saved (no selectable text found)'
                    : 'Paper saved with limited search indexing'}
              </p>
              <p
                className={`mt-0.5 text-xs ${
                  isWarningStatus ? 'text-amber-900' : 'text-emerald-800'
                }`}
              >
                “{uploadedPaper.title}”
                {uploadedPaper.processing_message
                  ? ` — ${uploadedPaper.processing_message}`
                  : ' has been added to your research library.'}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => navigate('/library')}
              className={`rounded-xl px-3.5 py-2 text-xs font-semibold text-white transition ${
                isWarningStatus
                  ? 'bg-amber-700 hover:bg-amber-800'
                  : 'bg-emerald-700 hover:bg-emerald-800'
              }`}
            >
              Open Library
            </button>
            {uploadedPaper.processing_status === 'indexed' ? (
              <button
                type="button"
                onClick={() => navigate(`/assistant`)}
                className="rounded-xl border border-emerald-300 bg-white px-3.5 py-2 text-xs font-semibold text-emerald-900 transition hover:bg-emerald-100"
              >
                Ask AI About Library
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => navigate(`/citations?paperId=${uploadedPaper.id}`)}
              className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 transition hover:bg-slate-50"
            >
              Cite Paper
            </button>
          </div>
        </div>
      ) : null}

      {error ? (
        <div className="mb-6 flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* PDF Dropzone */}
        <div className="lg:col-span-2">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={`flex h-full min-h-[280px] flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition ${
              dragActive
                ? 'border-violet-500 bg-violet-50/70'
                : 'border-slate-300 bg-white hover:border-violet-400'
            }`}
          >
            {selectedFile ? (
              <div className="w-full space-y-3">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#0B1528] text-violet-300">
                  <FileText className="h-6 w-6" />
                </div>
                <div>
                  <p className="truncate text-sm font-semibold text-[#0B1528]">
                    {selectedFile.name}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {Math.max(1, Math.round(selectedFile.size / 1024))} KB · PDF Document
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedFile(null)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
                >
                  <X className="h-3.5 w-3.5" />
                  Clear file
                </button>
              </div>
            ) : (
              <>
                <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-50 text-violet-700">
                  <UploadCloud className="h-6 w-6" />
                </div>
                <p className="text-sm font-semibold text-[#0B1528]">
                  Drag & drop your PDF paper
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Accepts PDF (.pdf) files up to 16 MB
                </p>
                <label className="mt-4 cursor-pointer rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-violet-700">
                  Browse PDF
                  <input
                    type="file"
                    accept=".pdf,application/pdf"
                    className="hidden"
                    onChange={(e) => validateAndLoadFile(e.target.files?.[0])}
                  />
                </label>
              </>
            )}
          </div>
        </div>

        {/* Metadata Form */}
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-3">
          <h2 className="text-base font-bold text-[#0B1528]">Paper Metadata</h2>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Paper Title *
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Attention Is All You Need"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Authors</label>
              <input
                type="text"
                value={authors}
                onChange={(e) => setAuthors(e.target.value)}
                placeholder="e.g., Ashish Vaswani, Noam Shazeer"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Publication Year
              </label>
              <input
                type="text"
                value={year}
                onChange={(e) => setYear(e.target.value)}
                placeholder="2025"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Journal / Conference
              </label>
              <input
                type="text"
                value={journal}
                onChange={(e) => setJournal(e.target.value)}
                placeholder="e.g., NeurIPS, IEEE Access"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">DOI</label>
              <input
                type="text"
                value={doi}
                onChange={(e) => setDoi(e.target.value)}
                placeholder="e.g., 10.48550/arXiv.1706.03762"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Abstract / Summary Notes
              </label>
              <textarea
                rows={4}
                value={abstractText}
                onChange={(e) => setAbstractText(e.target.value)}
                placeholder="Paste or enter the paper abstract or key research notes..."
                className="w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={uploading}
              className="inline-flex items-center gap-2 rounded-xl bg-[#0B1528] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#13213c] disabled:opacity-60"
            >
              {uploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin text-violet-300" />
                  Uploading & Processing Paper...
                </>
              ) : (
                <>
                  <UploadCloud className="h-4 w-4 text-violet-300" />
                  Upload & Save Paper
                </>
              )}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
