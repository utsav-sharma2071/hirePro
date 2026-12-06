import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';

export default function MergeQueueModal({ open, items, busyId, onClose, onResolve }) {
  if (!open) return null;
  const pending = items.filter((m) => m.status === 'pending');

  return (
    <div
      className="fixed inset-0 z-50 bg-on-surface/50 backdrop-blur-[1px] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Golden Record Merge Review Queue"
    >
      <div className="bg-surface-container-lowest rounded-xl shadow-lg border border-[#E2E8F0] w-full max-w-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between">
          <div>
            <h2 className="font-headline-md text-headline-md text-on-surface">Golden Record Merge Queue</h2>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5">
              Review potential duplicate candidate profiles before merging their application history and resumes.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close merge queue"
            className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
          >
            <Icon name="close" className="text-[20px]" />
          </button>
        </div>

        <div className="p-5 space-y-4 max-h-[70vh] overflow-y-auto">
          {pending.length === 0 ? (
            <div className="py-10 text-center text-on-surface-variant font-body-default text-body-default">
              No pending duplicate reviews. All candidate Golden Records are clean.
            </div>
          ) : (
            pending.map((m) => (
              <div key={m.id} className="p-4 rounded-xl border border-[#E2E8F0] bg-surface-container-low/40 space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 font-badge text-badge font-semibold">
                    {m.reason}
                  </span>
                  <span className="font-mono text-[11px] text-secondary">{m.id}</span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-[#E2E8F0]">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-primary-container">
                      Incoming ({m.incomingCandidateId})
                    </span>
                    <p className="font-body-medium text-body-medium text-on-surface font-semibold mt-0.5">
                      {m.incoming?.fullName || 'Unknown'}
                    </p>
                    <p className="font-caption text-caption text-secondary">{m.incoming?.email}</p>
                    <p className="font-caption text-caption text-secondary">{m.incoming?.mobile}</p>
                    <p className="font-caption text-caption text-on-surface-variant mt-1">
                      Resume: {m.incoming?.latestResumeName}
                    </p>
                  </div>

                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-[#E2E8F0]">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700">
                      Existing Golden Record ({m.existingCandidateId})
                    </span>
                    <p className="font-body-medium text-body-medium text-on-surface font-semibold mt-0.5">
                      {m.existing?.fullName || 'Unknown'}
                    </p>
                    <p className="font-caption text-caption text-secondary">{m.existing?.email}</p>
                    <p className="font-caption text-caption text-secondary">{m.existing?.mobile}</p>
                    <p className="font-caption text-caption text-on-surface-variant mt-1">
                      Latest Resume: {m.existing?.latestResumeName}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    radius="lg"
                    disabled={busyId === m.id}
                    onClick={() => onResolve(m.id, 'dismiss')}
                  >
                    Keep Separate
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    radius="lg"
                    loading={busyId === m.id}
                    onClick={() => onResolve(m.id, 'merge')}
                  >
                    Merge into Golden Record
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
