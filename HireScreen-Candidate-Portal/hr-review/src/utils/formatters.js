export const ANSWER_LABELS = {
  totalExperience: 'Total Experience',
  noticePeriod: 'Notice Period',
  currentCtc: 'Current CTC',
  expectedCtc: 'Expected CTC',
  reasonForChange: 'Reason for Change',
  competingOffers: 'Other Offers in Hand',
  currentLocation: 'Current Location',
};

export function initials(name = '') {
  return (
    String(name)
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0] || '')
      .join('')
      .toUpperCase() || 'HS'
  );
}

export function formatDate(value) {
  if (!value) return 'Not available';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

export function formatDateTime(value) {
  if (!value) return 'Not available';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
}
