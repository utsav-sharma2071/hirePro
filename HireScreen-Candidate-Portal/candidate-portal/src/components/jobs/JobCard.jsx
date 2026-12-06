import { Link, useLocation } from 'react-router-dom';
import Icon from '../ui/Icon.jsx';
import { formatDate } from '../../utils/formatDate.js';

export default function JobCard({ job }) {
  const { pathname, search } = useLocation();
  const linkState = { from: `${pathname}${search}` };
  return (
    <div className="bg-surface-container-lowest p-4 rounded-lg shadow-sm hover:shadow-md transition-shadow flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="flex flex-col min-w-0">
        <div className="flex items-center gap-3 flex-wrap">
          <Link
            to={`/jobs/${job.id}`}
            state={linkState}
            className="font-headline-md text-headline-md text-on-surface hover:text-primary-container transition-colors"
          >
            {job.title}
          </Link>
          <span className="px-2 py-0.5 rounded-lg bg-surface-container text-on-surface font-badge text-badge">
            {job.department}
          </span>
        </div>

        <div className="flex items-center gap-2 text-on-surface-variant font-body-default text-body-default mt-1 flex-wrap">
          <span className="inline-flex items-center gap-1">
            <Icon name="location_on" className="text-[15px] text-outline" />
            {job.location}
          </span>
          <span className="text-outline-variant">•</span>
          <span className="inline-flex items-center gap-1">
            <Icon name="work_outline" className="text-[15px] text-outline" />
            {job.experience}
          </span>
          <span className="text-outline-variant">•</span>
          <span className="text-on-surface-variant font-caption text-caption">Posted {formatDate(job.postedOn)}</span>
        </div>

        <div className="flex items-center gap-1.5 mt-2 flex-wrap">
          {job.skills.map((skill) => (
            <span key={skill} className="px-2 py-0.5 rounded-lg bg-surface-container-low text-on-surface font-caption text-caption">
              {skill}
            </span>
          ))}
        </div>
      </div>

      <div className="flex sm:flex-col sm:items-end justify-between items-center gap-2 shrink-0">
        {job.applied ? (
          <div className="h-9 px-3.5 rounded-lg bg-surface-container text-on-surface-variant font-body-medium text-body-medium flex items-center justify-center gap-1.5">
            <Icon name="check_circle" className="text-[16px] text-primary-container" />
            Applied
          </div>
        ) : (
          <Link
            to={`/jobs/${job.id}`}
            state={linkState}
            className="h-9 px-4 rounded-lg bg-primary-container text-on-primary font-body-medium text-body-medium flex items-center justify-center hover:bg-primary transition-colors cursor-pointer"
          >
            Apply
          </Link>
        )}
        <span className="font-caption text-caption text-on-surface-variant">Req #{job.id}</span>
      </div>
    </div>
  );
}
