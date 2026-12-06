import Icon from '../ui/Icon.jsx';
import { STATUSES } from '../../utils/statuses.js';

export default function StatusLifecycleReference() {
  return (
    <div className="bg-surface-container-low rounded-lg p-5">
      <div className="flex items-center gap-2 mb-3">
        <Icon name="info" className="text-secondary text-[18px]" />
        <span className="font-label-default text-label-default text-on-surface font-semibold tracking-wide">
          Status Lifecycle Reference
        </span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-y-3.5 gap-x-6">
        {STATUSES.map((status) => (
          <div key={status.label} className="flex items-start gap-2.5">
            <span className={`w-2 h-2 rounded-full mt-1.5 shrink-0 ${status.legendDot}`} />
            <div className="flex flex-col">
              <span className="font-badge text-badge text-on-surface font-semibold">{status.label}</span>
              <span className="font-caption text-caption text-on-surface-variant">{status.description}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
