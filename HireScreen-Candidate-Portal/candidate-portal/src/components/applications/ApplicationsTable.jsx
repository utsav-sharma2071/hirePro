import Icon from '../ui/Icon.jsx';
import StatusBadge from '../ui/StatusBadge.jsx';
import { formatDate } from '../../utils/formatDate.js';

const HEADERS = [
  { label: 'Job Title & Req ID', className: '' },
  { label: 'Location', className: '' },
  { label: 'Applied On', className: '' },
  { label: 'Status', className: '' },
  { label: 'Last Updated', className: 'text-right' },
];

function Location({ value }) {
  return (
    <div className="flex items-center gap-1.5 text-on-surface-variant">
      <Icon name="location_on" className="text-[16px] text-secondary" />
      <span className="font-body-default text-body-default text-on-surface">{value}</span>
    </div>
  );
}

export default function ApplicationsTable({ applications }) {
  const total = applications.length;
  return (
    <div className="bg-surface-container-lowest rounded-lg shadow-sm overflow-hidden mb-8">
      {/* Desktop / tablet: table */}
      <div className="overflow-x-auto hidden md:block">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-surface-container-low text-on-surface-variant">
              {HEADERS.map((h) => (
                <th
                  key={h.label}
                  scope="col"
                  className={`py-3 px-5 font-label-default text-label-default uppercase tracking-wider ${h.className}`}
                >
                  {h.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-surface-container-high">
            {applications.map((app) => (
              <tr key={app.id} className="hover:bg-surface-bright transition-colors">
                <td className="py-4 px-5">
                  <div className="flex flex-col">
                    <span className="font-title-sm text-title-sm text-on-surface font-semibold">{app.jobTitle}</span>
                    <span className="font-caption text-caption text-secondary mt-0.5 font-mono">{app.reqId}</span>
                  </div>
                </td>
                <td className="py-4 px-5">
                  <Location value={app.location} />
                </td>
                <td className="py-4 px-5">
                  <span className="font-body-default text-body-default text-on-surface-variant">{formatDate(app.appliedOn)}</span>
                </td>
                <td className="py-4 px-5">
                  <StatusBadge status={app.status} />
                </td>
                <td className="py-4 px-5 text-right">
                  <span className="font-caption text-caption text-on-surface-variant">{formatDate(app.lastUpdated)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile: one card per application */}
      <ul className="md:hidden divide-y divide-surface-container-high">
        {applications.map((app) => (
          <li key={app.id} className="p-4 flex flex-col gap-2">
            <div className="flex items-start justify-between gap-3">
              <div className="flex flex-col min-w-0">
                <span className="font-title-sm text-title-sm text-on-surface font-semibold">{app.jobTitle}</span>
                <span className="font-caption text-caption text-secondary mt-0.5 font-mono">{app.reqId}</span>
              </div>
              <StatusBadge status={app.status} />
            </div>
            <Location value={app.location} />
            <div className="flex items-center justify-between font-caption text-caption text-on-surface-variant">
              <span>Applied {formatDate(app.appliedOn)}</span>
              <span>Updated {formatDate(app.lastUpdated)}</span>
            </div>
          </li>
        ))}
      </ul>

      <div className="py-3 px-5 bg-surface-container-lowest">
        <span className="font-caption text-caption text-secondary">
          Showing {total} of {total} submitted applications
        </span>
      </div>
    </div>
  );
}
