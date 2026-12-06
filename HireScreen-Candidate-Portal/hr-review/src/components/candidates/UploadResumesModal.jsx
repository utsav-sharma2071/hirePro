import { useEffect, useState } from 'react';
import Alert from '../ui/Alert.jsx';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';
import MatchScoreBadge from '../ui/MatchScoreBadge.jsx';

const MAX_FILES = 20;
const MAX_FILE_BYTES = 5 * 1024 * 1024;

function isValidExt(name = '') {
  const lower = name.toLowerCase();
  return lower.endsWith('.pdf') || lower.endsWith('.docx');
}

export default function UploadResumesModal({
  open,
  onClose,
  jobs = [],
  defaultJobId = '',
  onUpload,
  onSelectApplication,
}) {
  const [selectedJobId, setSelectedJobId] = useState(defaultJobId || '');
  const [files, setFiles] = useState([]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    if (open) {
      setSelectedJobId(defaultJobId || jobs[0]?.id || '');
      setFiles([]);
      setError('');
      setSummary(null);
    }
  }, [open, defaultJobId, jobs]);

  if (!open) return null;

  const addFiles = (incomingList) => {
    setError('');
    const incoming = Array.from(incomingList || []);
    if (!incoming.length) return;

    const valid = [];
    const rejected = [];
    for (const file of incoming) {
      if (!isValidExt(file.name)) {
        rejected.push(`${file.name}: only PDF/DOCX allowed`);
      } else if (file.size > MAX_FILE_BYTES) {
        rejected.push(`${file.name}: exceeds 5 MB limit`);
      } else {
        valid.push(file);
      }
    }

    setFiles((prev) => {
      const seen = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const merged = [...prev];
      for (const f of valid) {
        const key = `${f.name}:${f.size}`;
        if (!seen.has(key) && merged.length < MAX_FILES) {
          seen.add(key);
          merged.push(f);
        }
      }
      return merged;
    });

    if (rejected.length > 0) {
      setError(rejected.slice(0, 3).join(' • '));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedJobId) {
      setError('Please select a target job requisition.');
      return;
    }
    if (!files.length) {
      setError('Please add at least one PDF or DOCX resume.');
      return;
    }
    setUploading(true);
    setError('');
    try {
      const res = await onUpload(selectedJobId, files);
      setSummary(res);
      setFiles([]);
    } catch (err) {
      setError(err.message || 'Could not process uploaded resumes.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
      <div className="w-full max-w-2xl bg-surface-container-lowest rounded-2xl border border-[#E2E8F0] shadow-xl overflow-hidden flex flex-col max-h-[90vh]">
        <div className="px-6 py-4 border-b border-[#E2E8F0] flex items-center justify-between">
          <div>
            <h2 className="font-title-md text-title-md text-on-surface">Upload Candidate Resumes (AI Screening)</h2>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5">
              Upload up to 20 PDF or DOCX resumes. AI will extract candidate profiles, identify skills, and match against the JD.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
            aria-label="Close upload modal"
          >
            <Icon name="close" className="text-[20px]" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 overflow-y-auto space-y-4">
          {error && <Alert variant="error" message={error} onDismiss={() => setError('')} />}

          <div>
            <label className="block font-caption text-caption font-semibold text-on-surface mb-1.5">
              Target Job Requisition
            </label>
            <select
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              disabled={uploading}
              className="w-full h-10 px-3 rounded-xl bg-surface-container-low/60 border border-[#CBD5E1] font-body-default text-body-default text-on-surface focus:outline-none focus:border-primary"
            >
              <option value="">Select a job opening…</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.id} — {j.title} ({j.department})
                </option>
              ))}
            </select>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              addFiles(e.dataTransfer?.files);
            }}
            className={`border-2 border-dashed rounded-xl p-6 text-center transition-colors ${
              dragging ? 'border-primary bg-primary/5' : 'border-[#CBD5E1] bg-surface-container-low/40'
            }`}
          >
            <Icon name="upload_file" className="text-[32px] text-primary mx-auto mb-2" />
            <p className="font-body-medium text-body-medium text-on-surface font-medium">
              Drag & drop resumes here, or{' '}
              <label className="text-primary hover:underline cursor-pointer">
                browse files
                <input
                  type="file"
                  multiple
                  accept=".pdf,.docx"
                  className="hidden"
                  onChange={(e) => addFiles(e.target.files)}
                  disabled={uploading}
                />
              </label>
            </p>
            <p className="font-caption text-caption text-secondary mt-1">
              PDF or DOCX • Max 5 MB per file • Up to {MAX_FILES} files per batch
            </p>
          </div>

          {files.length > 0 && (
            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              <div className="flex items-center justify-between">
                <span className="font-caption text-caption font-semibold text-on-surface">
                  Queued Resumes ({files.length})
                </span>
                <button
                  type="button"
                  onClick={() => setFiles([])}
                  className="font-caption text-caption text-secondary hover:text-on-surface"
                  disabled={uploading}
                >
                  Clear all
                </button>
              </div>
              {files.map((f, idx) => (
                <div
                  key={`${f.name}-${idx}`}
                  className="flex items-center justify-between px-3 py-2 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Icon name="description" className="text-[18px] text-primary shrink-0" />
                    <span className="font-caption text-caption text-on-surface truncate">{f.name}</span>
                    <span className="font-mono text-[11px] text-secondary shrink-0">
                      {(f.size / 1024).toFixed(0)} KB
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                    disabled={uploading}
                    className="text-on-surface-variant hover:text-error p-1"
                    aria-label={`Remove ${f.name}`}
                  >
                    <Icon name="close" className="text-[16px]" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {summary && (
            <div className="border-t border-[#E2E8F0] pt-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="font-caption text-caption font-semibold text-on-surface uppercase tracking-wider">
                  AI Processing Results
                </span>
                <span className="font-caption text-caption text-emerald-700 font-semibold">
                  {summary.uploadedCount} processed{summary.failedCount ? ` • ${summary.failedCount} failed` : ''}
                </span>
              </div>
              <div className="space-y-2 max-h-56 overflow-y-auto">
                {(summary.results || []).map((item, idx) => (
                  <div
                    key={`${item.fileName}-${idx}`}
                    className={`p-3 rounded-xl border ${
                      item.ok ? 'bg-surface-container-low/50 border-[#E2E8F0]' : 'bg-red-50/70 border-red-200'
                    }`}
                  >
                    {item.ok ? (
                      <div className="space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <p className="font-body-medium text-body-medium text-on-surface font-semibold truncate">
                              {item.candidateName}
                            </p>
                            <p className="font-mono text-[11px] text-secondary truncate">
                              {item.applicationRef} • {item.fileName}
                            </p>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <MatchScoreBadge score={item.matchScore} />
                            {onSelectApplication && (
                              <Button
                                type="button"
                                variant="secondary"
                                size="sm"
                                radius="lg"
                                onClick={() => {
                                  onSelectApplication(item.applicationRef);
                                  onClose();
                                }}
                              >
                                View
                              </Button>
                            )}
                          </div>
                        </div>
                        {(item.extractedSkills || []).length > 0 && (
                          <div className="flex flex-wrap gap-1">
                            {item.extractedSkills.slice(0, 10).map((s) => (
                              <span
                                key={s}
                                className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-caption text-[11px]"
                              >
                                {s}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="flex items-center justify-between text-red-800 font-caption text-caption">
                        <span className="truncate font-medium">{item.fileName}</span>
                        <span>{item.error}</span>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[#E2E8F0]">
            <Button type="button" variant="secondary" size="sm" radius="lg" onClick={onClose} disabled={uploading}>
              {summary ? 'Done' : 'Cancel'}
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              radius="lg"
              elevated
              iconLeft="auto_awesome"
              loading={uploading}
              disabled={!files.length || !selectedJobId}
            >
              {uploading ? 'Processing with AI…' : `Process ${files.length || ''} Resume${files.length === 1 ? '' : 's'}`}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
