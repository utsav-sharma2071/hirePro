import { useEffect, useState } from 'react';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';
import SelectField from '../ui/SelectField.jsx';

const RECOMMENDATIONS = ['Strong Hire', 'Hire', 'Hold', 'No Hire'];
const DECISION_OPTIONS = [
  { value: '', label: 'Keep current status (Interview Scheduled)' },
  { value: 'Selected', label: 'Advance to Selected (Offer initiated)' },
  { value: 'Shortlisted', label: 'Move to Shortlisted' },
  { value: 'On Hold', label: 'Put On Hold' },
  { value: 'Not Selected', label: 'Mark Not Selected' },
];

export default function ScorecardModal({ open, interview, saving, isHrRole = true, onClose, onSave }) {
  const [rating, setRating] = useState(4);
  const [recommendation, setRecommendation] = useState('Hire');
  const [feedback, setFeedback] = useState('');
  const [decisionStatus, setDecisionStatus] = useState('');

  useEffect(() => {
    if (!open || !interview) return;
    setRating(interview.scorecard?.rating || 4);
    setRecommendation(interview.scorecard?.recommendation || 'Hire');
    setFeedback(interview.scorecard?.feedback || '');
    setDecisionStatus('');
  }, [open, interview]);

  if (!open || !interview) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    await onSave(interview.id, {
      status: 'Completed',
      scorecard: { rating, recommendation, feedback },
      decisionStatus: isHrRole && decisionStatus ? decisionStatus : undefined,
    });
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-on-surface/50 backdrop-blur-[1px] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Submit interview evaluation scorecard"
    >
      <div className="bg-surface-container-lowest rounded-xl shadow-lg border border-[#E2E8F0] w-full max-w-lg overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between">
          <div>
            <h2 className="font-headline-md text-headline-md text-on-surface">Evaluation Scorecard</h2>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5">
              {interview.candidateName} • {interview.round} ({interview.jobId})
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close scorecard modal"
            className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
          >
            <Icon name="close" className="text-[20px]" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div>
            <span className="block font-label-default text-label-default text-on-surface mb-2">Overall Score (1–5)</span>
            <div className="flex items-center gap-2">
              {[1, 2, 3, 4, 5].map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => setRating(num)}
                  className={`w-10 h-10 rounded-lg border font-title-sm text-title-sm transition-all cursor-pointer ${
                    rating === num
                      ? 'bg-primary text-on-primary border-primary shadow-sm'
                      : 'bg-surface-container-lowest text-on-surface border-[#D1D5DB] hover:bg-surface-container-low'
                  }`}
                >
                  {num}
                </button>
              ))}
            </div>
          </div>

          <SelectField
            id="scorecard-recommendation"
            label="Panel Recommendation"
            options={RECOMMENDATIONS}
            value={recommendation}
            onChange={(e) => setRecommendation(e.target.value)}
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor="scorecard-feedback" className="font-label-default text-label-default text-on-surface">
              Assessment Feedback (HR Private)
            </label>
            <textarea
              id="scorecard-feedback"
              rows={4}
              placeholder="Summarize technical depth, problem solving, communication, and next-step notes..."
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              className="w-full p-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface focus:outline-none focus:border-primary-container"
            />
          </div>

          {isHrRole ? (
            <SelectField
              id="scorecard-decision"
              label="Update Candidate Pipeline Status"
              options={DECISION_OPTIONS}
              value={decisionStatus}
              onChange={(e) => setDecisionStatus(e.target.value)}
            />
          ) : (
            <div className="p-3 rounded-lg bg-surface-container-low/70 border border-[#E2E8F0] font-caption text-caption text-on-surface-variant">
              Interviewer role: your rating and recommendation are saved; HR will decide the final pipeline status.
            </div>
          )}

          <div className="pt-3 border-t border-[#E2E8F0] flex items-center justify-end gap-2.5">
            <Button variant="secondary" radius="lg" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" radius="lg" elevated loading={saving} loadingText="Submitting...">
              Save Scorecard
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
