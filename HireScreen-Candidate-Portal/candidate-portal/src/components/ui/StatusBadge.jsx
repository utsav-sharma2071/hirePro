import { getStatusStyle } from '../../utils/statuses.js';

export default function StatusBadge({ status }) {
  const style = getStatusStyle(status);
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-badge font-badge whitespace-nowrap ${style.badge}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {status}
    </span>
  );
}
