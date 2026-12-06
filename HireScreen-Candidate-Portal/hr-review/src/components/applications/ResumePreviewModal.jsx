import { useEffect } from 'react';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';

export default function ResumePreviewModal({ url, fileName, onClose, onDownload }) {
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  if (!url) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-on-surface/50 backdrop-blur-[1px] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={`Preview ${fileName}`}
    >
      <div className="bg-surface-container-lowest rounded-lg shadow-lg border border-[#E2E8F0] w-full max-w-4xl h-[85vh] flex flex-col overflow-hidden">
        <div className="px-4 py-3 border-b border-[#E2E8F0] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <Icon name="description" className="text-[20px] text-primary-container shrink-0" />
            <span className="font-title-sm text-title-sm text-on-surface truncate">{fileName || 'Candidate Resume'}</span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Button variant="secondary" size="sm" radius="lg" iconLeft="download" onClick={onDownload}>
              Download
            </Button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close preview"
              className="w-9 h-9 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
            >
              <Icon name="close" className="text-[20px]" />
            </button>
          </div>
        </div>
        <iframe title={fileName || 'Resume PDF preview'} src={url} className="w-full flex-1 bg-[#F5F6F8]" />
      </div>
    </div>
  );
}
