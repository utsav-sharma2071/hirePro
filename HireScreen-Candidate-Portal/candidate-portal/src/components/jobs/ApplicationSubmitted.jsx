import { forwardRef } from 'react';
import { Link } from 'react-router-dom';
import Icon from '../ui/Icon.jsx';
import { formatDate } from '../../utils/formatDate.js';

const toTitleCase = (text) => String(text).replace(/\b\w/g, (c) => c.toUpperCase());

/** Shown after applying, and whenever the candidate opens a job they have already applied to. */
const ApplicationSubmitted = forwardRef(function ApplicationSubmitted({ application, department, highlight = false }, ref) {
  return (
    <section
      ref={ref}
      className={`bg-surface-container-lowest border border-[#E2E8F0] border-l-4 border-l-emerald-600 rounded-lg p-4 sm:p-6 shadow-sm transition-shadow ${
        highlight ? 'ring-2 ring-emerald-400' : ''
      }`}
    >
      <div className="flex items-start gap-4">
        <div className="w-10 h-10 rounded-full bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0 border border-emerald-200">
          <Icon name="task_alt" className="text-[24px]" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <h2 className="font-headline-md text-headline-md text-on-surface">Application submitted successfully</h2>
            <span className="inline-flex items-center self-start px-2.5 py-0.5 rounded text-[12px] font-medium bg-secondary-container text-on-secondary-container border border-[#CBD5E1] whitespace-nowrap">
              Status: {toTitleCase(application.status)}
            </span>
          </div>

          <div className="mt-2 space-y-1 font-body-default text-body-default text-on-surface">
            <p>
              Your application for <strong className="font-semibold text-on-surface">{application.jobTitle}</strong> has been
              received on {formatDate(application.appliedOn)}.
            </p>
            <p className="font-caption text-caption text-on-surface-variant">
              Application Reference: <span className="font-mono font-medium text-on-surface">{application.reference}</span> •
              Candidate ID: <span className="font-mono text-on-surface">{application.candidateId}</span>
            </p>
          </div>

          <div className="mt-4 p-3.5 bg-surface-container-low rounded border border-[#E2E8F0]">
            <h3 className="font-label-default text-label-default text-on-surface mb-1">Next steps:</h3>
            <p className="font-body-default text-body-default text-on-surface-variant">
              Our talent acquisition team will review your profile against the role criteria. You will receive an automated
              email confirmation, and you can monitor the live status of this application in My Applications.
            </p>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Link
              to="/applications"
              className="inline-flex items-center gap-2 h-9 px-4 rounded-lg bg-surface-container-lowest border border-[#D1D5DB] text-on-surface hover:bg-[#F8FAFC] font-body-medium text-body-medium transition-colors"
            >
              <Icon name="list_alt" className="text-[18px] text-secondary" />
              <span>View My Applications</span>
            </Link>
            <Link
              to={`/jobs?department=${encodeURIComponent(department)}`}
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg text-primary hover:bg-surface-container-low font-body-medium text-body-medium transition-colors"
            >
              <span>Browse other {department.toLowerCase()} openings</span>
              <Icon name="arrow_forward" className="text-[16px]" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
});

export default ApplicationSubmitted;
