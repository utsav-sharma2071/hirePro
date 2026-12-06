import Icon from '../ui/Icon.jsx';
import Button from '../ui/Button.jsx';
import EmphasisText from '../ui/EmphasisText.jsx';
import { formatDate } from '../../utils/formatDate.js';

function Meta({ label, icon, value }) {
  if (!value) return null; // e.g. HR does not provide a work model
  return (
    <div>
      <span className="block font-caption text-caption text-on-surface-variant uppercase tracking-wider">{label}</span>
      <span className="font-body-medium text-body-medium text-on-surface mt-0.5 flex items-center gap-1">
        <Icon name={icon} className="text-[16px] text-secondary" />
        {value}
      </span>
    </div>
  );
}

function BulletSection({ title, items }) {
  if (!items || items.length === 0) return null;
  return (
    <div>
      <h2 className="font-title-sm text-title-sm text-on-surface mb-3">{title}</h2>
      <ul className="space-y-2 text-on-surface-variant list-disc list-inside">
        {items.map((item) => (
          <li key={item} className="leading-relaxed">
            <EmphasisText text={item} />
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function JobDetailsCard({ job, onApplyClick }) {
  return (
    <section className="bg-surface-container-lowest border border-[#E2E8F0] rounded-lg p-4 sm:p-6 shadow-sm">
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-6 border-b border-[#E2E8F0]">
        <div className="min-w-0">
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-surface-container-high text-primary border border-primary-fixed">
              {job.reqId}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
              Actively Hiring
            </span>
          </div>
          <h1 className="font-headline-lg text-headline-lg text-on-surface font-semibold tracking-tight">{job.title}</h1>
          {job.group && <p className="font-body-default text-body-default text-on-surface-variant mt-1">{job.group}</p>}
        </div>
        <div className="flex items-center gap-3">
          {job.reapplyAfter ? (
            <div className="h-9 px-3.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 font-body-medium text-body-medium flex items-center justify-center gap-1.5">
              <Icon name="schedule" className="text-[16px]" />
              Reapply after {formatDate(job.reapplyAfter)}
            </div>
          ) : job.applied ? (
            <div className="h-9 px-3.5 rounded-lg bg-surface-container text-on-surface-variant font-body-medium text-body-medium flex items-center justify-center gap-1.5">
              <Icon name="check_circle" className="text-[16px] text-primary-container" />
              Applied
            </div>
          ) : (
            <Button size="header" radius="lg" elevated onClick={onApplyClick}>
              Apply Now
            </Button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 py-5 border-b border-[#E2E8F0] bg-surface-container-low/40 rounded -mx-2 px-3 my-4">
        <Meta label="Location" icon="location_on" value={job.location} />
        <Meta label="Experience" icon="work_outline" value={job.experience} />
        <Meta label="Department" icon="lan" value={job.department} />
        <Meta label="Employment" icon="schedule" value={job.employment} />
        <Meta label="Posted Date" icon="calendar_today" value={formatDate(job.postedOn)} />
        <Meta label="Work Model" icon="domain" value={job.workModel} />
      </div>

      <div className="space-y-6 pt-2 font-body-default text-body-default text-on-surface">
        <div>
          <h2 className="font-title-sm text-title-sm text-on-surface mb-2">About the Role</h2>
          <p className="text-on-surface-variant leading-relaxed whitespace-pre-line">{job.about}</p>
        </div>
        <BulletSection title="Key Responsibilities" items={job.responsibilities} />
        <BulletSection title="Required Skills & Qualifications" items={job.requiredSkills} />
        <BulletSection title="Other Requirements & Eligibility" items={job.otherRequirements} />
      </div>
    </section>
  );
}
