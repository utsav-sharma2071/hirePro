// HR status styling + exact mapping to what candidates see in candidate-portal (mirrors candidate-backend/app/statuses.py).

export const HR_STATUSES = [
  {
    label: 'New',
    candidateLabel: 'Under review',
    description: 'New submission awaiting initial HR screening.',
    badge: 'bg-surface-container-high text-secondary',
    dot: 'bg-secondary',
  },
  {
    label: 'On Hold',
    candidateLabel: 'Under review',
    description: 'Kept in review pipeline pending team or budget confirmation.',
    badge: 'bg-secondary-container text-on-secondary-fixed-variant',
    dot: 'bg-primary-container',
  },
  {
    label: 'Shortlisted',
    candidateLabel: 'Shortlisted',
    description: 'Profile advanced to hiring manager or panel review.',
    badge: 'bg-primary-fixed text-on-primary-fixed-variant',
    dot: 'bg-primary',
  },
  {
    label: 'Interview Scheduled',
    candidateLabel: 'Interview scheduled',
    description: 'Interview rounds are actively coordinated.',
    badge: 'bg-teal-100 text-teal-800',
    dot: 'bg-teal-600',
  },
  {
    label: 'Selected',
    candidateLabel: 'Selected',
    description: 'Candidate selected; offer process initiated.',
    badge: 'bg-primary-fixed-dim text-on-primary-fixed',
    dot: 'bg-primary',
  },
  {
    label: 'Rejected',
    candidateLabel: 'Not selected',
    description: 'Declined by HR; candidate portal displays "Not selected".',
    badge: 'bg-error-container text-on-error-container',
    dot: 'bg-error',
  },
  {
    label: 'Not Selected',
    candidateLabel: 'Not selected',
    description: 'Proceeding with other candidates for this requisition.',
    badge: 'bg-error-container text-on-error-container',
    dot: 'bg-error',
  },
];

export const JOB_STATUSES = [
  { label: 'Open', badge: 'bg-emerald-50 text-emerald-700', dot: 'bg-emerald-600' },
  { label: 'On Hold', badge: 'bg-amber-50 text-amber-800', dot: 'bg-amber-600' },
  { label: 'Closed', badge: 'bg-error-container text-on-error-container', dot: 'bg-error' },
  { label: 'Draft', badge: 'bg-surface-container text-secondary', dot: 'bg-secondary' },
];

export function getHrStatusStyle(label) {
  return HR_STATUSES.find((s) => s.label.toLowerCase() === String(label || '').trim().toLowerCase()) || HR_STATUSES[0];
}

export function getJobStatusStyle(label) {
  return JOB_STATUSES.find((s) => s.label.toLowerCase() === String(label || '').trim().toLowerCase()) || JOB_STATUSES[3];
}

export function getCandidateFacingStatus(hrStatus) {
  return getHrStatusStyle(hrStatus).candidateLabel;
}
