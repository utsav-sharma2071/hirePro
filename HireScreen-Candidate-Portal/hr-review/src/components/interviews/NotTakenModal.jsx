import { useEffect, useState } from 'react';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';
import SelectField from '../ui/SelectField.jsx';

const REASONS = [
  'Candidate No-Show',
  'Interviewer Unavailable',
  'Technical Issue',
  'Candidate Requested Reschedule',
  'Role Put On Hold',
  'Other',
];

const DECISION_OPTIONS = [
  { value: '', label: 'Keep current application status' },
  { value: 'On Hold', label: 'Put application On Hold' },
  { value: 'Shortlisted', label: 'Return to Shortlisted (Reschedule later)' },
  { value: 'Not Selected', label: 'Mark Not Selected' },
];

export default function NotTakenModal({ open, interview, isHrRole, saving, onClose, onSave }) {
  const [reasonCategory, setReasonCategory] = useState('Candidate No-Show');
  const [details, setDetails] = useState('');
  const [decisionStatus, setDecisionStatus] = useState('');

  useEffect(() => {
    if (!open) return;
    setReasonCategory('Candidate No-Show');
    setDetails('');
    setDecisionStatus('');
  }, [open, interview]);

  if (!open || !interview) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    const combinedReason = details.trim() ? `${reasonCategory}: ${details.trim()}` : reasonCategory;
    await onSave(interview.id, {
      status: 'Not Taken',
      notTakenReason: combinedReason,
      decisionStatus: isHrRole && decisionStatus ? decisionStatus : undefined,
    });
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-on-surface/50 backdrop-blur-[1px] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Mark interview as not taken"
    >
      <div className="bg-surface-container-lowest rounded-xl shadow-lg border border-[#E2E8F0] w-full max-w-md overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between">
          <div>
            <h2 className="font-headline-md text-headline-md text-on-surface">Interview Not Taken</h2>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5">
              {interview.candidateName} • {interview.round}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
          >
            <Icon name="close" className="text-[20px]" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <SelectField
            id="not-taken-reason"
            label="Primary Reason"
            required
            options={REASONS}
            value={reasonCategory}
            onChange={(e) => setReasonCategory(e.target.value)}
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor="not-taken-details" className="font-label-default text-label-default text-on-surface">
              Additional Context / Notes
            </label>
            <textarea
              id="not-taken-details"
              rows={3}
              placeholder="Explain what happened or next reschedule step..."
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              className="w-full p-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface focus:outline-none focus:border-primary-container"
            />
          </div>

          {isHrRole && (
            <SelectField
              id="not-taken-decision"
              label="Candidate Pipeline Action"
              options={DECISION_OPTIONS}
              value={decisionStatus}
              onChange={(e) => setDecisionStatus(e.target.value)}
            />
          )}

          <div className="pt-3 border-t border-[#E2E8F0] flex items-center justify-end gap-2.5">
            <Button variant="secondary" radius="lg" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" radius="lg" elevated loading={saving} loadingText="Saving...">
              Save Reason
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
