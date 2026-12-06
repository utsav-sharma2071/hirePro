import { useRef, useState } from 'react';
import Icon from './Icon.jsx';
import { formatFileSize } from '../../utils/formatFileSize.js';

const ACCEPT = '.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document';

/** Resume drop box. Shows the chosen file name and size; validation is done by the parent. */
export default function FileUpload({ file, error = '', onSelect, onRemove }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const openPicker = () => inputRef.current?.click();

  function handleChange(e) {
    const chosen = e.target.files?.[0];
    if (chosen) onSelect(chosen);
    e.target.value = ''; // allows choosing the same file again
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) onSelect(dropped);
  }

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={[
          'border border-dashed rounded-lg p-5 text-center transition-colors',
          error ? 'border-error' : dragging ? 'border-primary-container' : 'border-[#CBD5E1]',
          dragging ? 'bg-[#F1F5F9]' : 'bg-[#F8FAFC] hover:bg-[#F1F5F9]',
        ].join(' ')}
      >
        <input ref={inputRef} type="file" accept={ACCEPT} onChange={handleChange} className="hidden" tabIndex={-1} />

        {file && (
          <div className="flex items-center justify-between bg-surface-container-lowest border border-[#E2E8F0] p-3 rounded max-w-xl mx-auto">
            <div className="flex items-center gap-3 text-left overflow-hidden">
              <div className="w-9 h-9 rounded bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0 border border-emerald-200">
                <Icon name="check_circle" className="text-[20px]" />
              </div>
              <div className="min-w-0">
                <p className="font-body-medium text-body-medium text-on-surface truncate">{file.name}</p>
                <p className="font-caption text-caption text-on-surface-variant">{formatFileSize(file.size)}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 shrink-0 ml-4 font-caption text-caption">
              <button type="button" onClick={openPicker} className="text-primary hover:underline font-medium">
                Replace
              </button>
              <span className="text-[#CBD5E1]">|</span>
              <button type="button" onClick={onRemove} className="text-error hover:underline font-medium">
                Remove
              </button>
            </div>
          </div>
        )}

        <p className={`font-caption text-caption text-on-surface-variant ${file ? 'mt-3' : 'py-2'}`}>
          {file ? 'Drag & drop a revised resume or ' : 'Drag & drop your resume here or '}
          <button id="resume-browse" type="button" onClick={openPicker} className="text-primary font-medium hover:underline">
            browse files
          </button>
        </p>
      </div>
      {error && (
        <p id="resume-error" className="font-caption text-caption text-error mt-1.5">
          {error}
        </p>
      )}
    </div>
  );
}
