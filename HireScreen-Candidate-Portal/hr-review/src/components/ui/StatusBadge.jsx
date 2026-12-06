import { getHrStatusStyle, getJobStatusStyle } from '../../utils/statuses.js';

export default function StatusBadge({ status, kind = 'hr' }) {
  const style = kind === 'job' ? getJobStatusStyle(status) : getHrStatusStyle(status);
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-badge font-badge whitespace-nowrap ${style.badge}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {status}
    </span>
  );
}
