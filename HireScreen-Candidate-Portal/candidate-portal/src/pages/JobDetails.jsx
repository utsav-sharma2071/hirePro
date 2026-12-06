import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import * as api from '../api/index.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import ApplicationSubmitted from '../components/jobs/ApplicationSubmitted.jsx';
import ApplyForm from '../components/jobs/ApplyForm.jsx';
import JobDetailsCard from '../components/jobs/JobDetailsCard.jsx';

function DetailsSkeleton() {
  return (
    <div className="bg-surface-container-lowest border border-[#E2E8F0] rounded-lg p-6 shadow-sm animate-pulse" aria-hidden="true">
      <div className="h-4 w-40 rounded bg-surface-container mb-4" />
      <div className="h-6 w-2/3 max-w-md rounded bg-surface-container mb-2" />
      <div className="h-4 w-1/2 max-w-sm rounded bg-surface-container-low mb-8" />
      <div className="h-16 rounded bg-surface-container-low mb-6" />
      <div className="space-y-2">
        <div className="h-4 rounded bg-surface-container-low" />
        <div className="h-4 rounded bg-surface-container-low" />
        <div className="h-4 w-3/4 rounded bg-surface-container-low" />
      </div>
    </div>
  );
}

export default function JobDetails() {
  const { id } = useParams();
  const location = useLocation();
  const backTo = location.state?.from || '/jobs';

  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [justSubmitted, setJustSubmitted] = useState(false);
  const [highlight, setHighlight] = useState(false);
  const confirmationRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setJob(null);
    api
      .getJob({ id })
      .then((result) => {
        if (cancelled) return;
        setJob(result);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err);
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [id, reloadKey]);

  // After a successful submit, bring the confirmation into view and flash a ring around it.
  useEffect(() => {
    if (!justSubmitted) return undefined;
    confirmationRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setHighlight(true);
    const timer = setTimeout(() => setHighlight(false), 2000);
    return () => clearTimeout(timer);
  }, [justSubmitted]);

  function handleApplyClick() {
    const target = document.getElementById('apply-section');
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    document.getElementById('resume-browse')?.focus({ preventScroll: true });
  }

  function handleSubmitted(application) {
    setJob((current) => ({ ...current, applied: true, application }));
    setJustSubmitted(true);
  }

  return (
    <div>
      <div className="mb-4">
        <Link
          to={backTo}
          className="inline-flex items-center gap-1.5 font-body-default text-body-default text-secondary hover:text-on-surface transition-colors"
        >
          <Icon name="arrow_back" className="text-[18px]" />
          <span>Back to Open Jobs</span>
        </Link>
      </div>

      {loading && <DetailsSkeleton />}

      {!loading && error && (
        <div className="bg-surface-container-lowest border border-[#E2E8F0] rounded-lg p-6 shadow-sm flex flex-col gap-3">
          <Alert variant="error">{error.message || 'We could not load this job right now. Please try again.'}</Alert>
          <div className="flex items-center gap-3">
            {error.code !== 'NOT_FOUND' && (
              <Button variant="secondary" size="sm" radius="lg" onClick={() => setReloadKey((k) => k + 1)}>
                Try again
              </Button>
            )}
            <Link to="/jobs" className="text-primary font-body-medium text-body-medium hover:underline">
              Browse open jobs
            </Link>
          </div>
        </div>
      )}

      {!loading && !error && job && (
        <div className="space-y-6">
          <JobDetailsCard job={job} onApplyClick={handleApplyClick} />
          {job.reapplyAfter ? (
            <section className="bg-surface-container-lowest border border-[#E2E8F0] rounded-lg p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <h2 className="font-title-sm text-title-sm text-on-surface flex items-center gap-2">
                  <Icon name="schedule" className="text-[20px] text-amber-700" />
                  <span>3-Month Reapplication Cooldown Active</span>
                </h2>
                <p className="font-body-default text-body-default text-on-surface-variant">
                  You were recently not selected for this position. Per our hiring policy, you can apply for this same role again starting{' '}
                  <strong className="text-on-surface">{job.reapplyAfter}</strong>.
                </p>
              </div>
              <Link
                to="/jobs"
                className="h-9 px-4 rounded-lg bg-surface-container-low hover:bg-surface-container font-body-medium text-body-medium text-primary-container inline-flex items-center justify-center shrink-0"
              >
                Explore Other Openings
              </Link>
            </section>
          ) : job.applied && job.application ? (
            <ApplicationSubmitted
              ref={confirmationRef}
              application={job.application}
              department={job.listDepartment}
              highlight={highlight}
            />
          ) : (
            <ApplyForm job={job} onSubmitted={handleSubmitted} />
          )}
        </div>
      )}
    </div>
  );
}
