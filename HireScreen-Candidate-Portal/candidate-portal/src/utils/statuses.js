// Candidate-friendly statuses (the only ones a candidate ever sees).
// "Interview scheduled" is teal, not red; red is reserved for "Not selected".
export const STATUSES = [
  {
    label: 'Application received',
    description: 'Your submission is safely recorded in our system.',
    badge: 'bg-surface-container-high text-secondary',
    dot: 'bg-secondary',
    legendDot: 'bg-secondary',
  },
  {
    label: 'Under review',
    description: 'Talent acquisition is assessing your profile against role criteria.',
    badge: 'bg-secondary-container text-on-secondary-fixed-variant',
    dot: 'bg-primary-container',
    legendDot: 'bg-primary-container',
  },
  {
    label: 'Shortlisted',
    description: 'Your application has advanced to hiring manager review.',
    badge: 'bg-primary-fixed text-on-primary-fixed-variant',
    dot: 'bg-primary',
    legendDot: 'bg-primary',
  },
  {
    label: 'Interview scheduled',
    description: 'Interview rounds are being coordinated.',
    badge: 'bg-teal-100 text-teal-800',
    dot: 'bg-teal-600',
    legendDot: 'bg-teal-600',
  },
  {
    label: 'Selected',
    description: 'Offer process initiated.',
    badge: 'bg-primary-fixed-dim text-on-primary-fixed',
    dot: 'bg-primary',
    legendDot: 'bg-primary-fixed-dim',
  },
  {
    label: 'Not selected',
    description: 'We have decided to proceed with other candidates for this opening.',
    badge: 'bg-error-container text-on-error-container',
    dot: 'bg-error',
    legendDot: 'bg-error',
  },
];

export function getStatusStyle(label) {
  return STATUSES.find((s) => s.label.toLowerCase() === String(label).toLowerCase()) || STATUSES[0];
}
