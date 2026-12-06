import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import * as hrApi from '../api/hrApi.js';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import { formatDateTime } from '../utils/formatters.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import MatchScoreBadge from '../components/ui/MatchScoreBadge.jsx';
import StatusBadge from '../components/ui/StatusBadge.jsx';
import JobModal from '../components/jobs/JobModal.jsx';

const PAGE_SIZE = 6;

const ACTIVITY_ICONS = {
  application_received: { icon: 'person_add', tone: 'bg-primary-fixed text-on-primary-fixed-variant' },
  status_changed: { icon: 'swap_horiz', tone: 'bg-surface-container text-primary-container' },
  job_created: { icon: 'add_business', tone: 'bg-emerald-50 text-emerald-700' },
  job_updated: { icon: 'edit_note', tone: 'bg-amber-50 text-amber-700' },
  interview_scheduled: { icon: 'event_available', tone: 'bg-teal-100 text-teal-800' },
  scorecard_submitted: { icon: 'grading', tone: 'bg-emerald-50 text-emerald-700' },
};

export default function Dashboard() {
  const { adminKey, isHrRole } = useHrAuth();
  const navigate = useNavigate();

  const [jobs, setJobs] = useState([]);
  const [applications, setApplications] = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [activity, setActivity] = useState([]);
  const [statuses, setStatuses] = useState(['Open', 'Closed', 'On Hold', 'Draft']);
  const [employmentTypes, setEmploymentTypes] = useState(['Full-time', 'Part-time', 'Contract', 'Internship']);

  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [savingJob, setSavingJob] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [jobsRes, appsRes, ivRes, actRes] = await Promise.all([
        hrApi.getJobs(adminKey),
        hrApi.getApplications(adminKey),
        hrApi.getInterviews(adminKey).catch(() => ({ items: [] })),
        hrApi.getActivity(adminKey, 15).catch(() => ({ items: [] })),
      ]);
      setJobs(jobsRes.items || []);
      if (jobsRes.statuses?.length) setStatuses(jobsRes.statuses);
      if (jobsRes.employmentTypes?.length) setEmploymentTypes(jobsRes.employmentTypes);
      setApplications(appsRes.items || []);
      setInterviews(ivRes.items || []);
      setActivity(actRes.items || []);
    } catch (err) {
      setError(err.message || 'Could not load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  }, [adminKey]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const kpis = useMemo(
    () => [
      {
        label: 'ACTIVE REQUISITIONS',
        value: jobs.filter((j) => j.status === 'Open').length,
        icon: 'work_outline',
        to: '/jobs?status=Open',
      },
      {
        label: 'CANDIDATE PROFILES',
        value: applications.length,
        icon: 'description',
        to: '/candidates',
      },
      {
        label: 'SHORTLISTED',
        value: applications.filter((a) => a.hrStatus === 'Shortlisted').length,
        icon: 'person_check',
        to: '/candidates?status=Shortlisted',
      },
      {
        label: 'ON HOLD / REVIEW',
        value: applications.filter((a) => a.hrStatus === 'On Hold' || a.hrStatus === 'New').length,
        icon: 'pause_circle',
        to: '/candidates?status=On%20Hold',
      },
      {
        label: 'UPCOMING SESSIONS',
        value: interviews.filter((iv) => iv.status === 'Scheduled').length,
        icon: 'event_available',
        to: '/interviews',
      },
    ],
    [jobs, applications, interviews]
  );

  const openJobs = useMemo(() => jobs.filter((j) => j.status === 'Open'), [jobs]);
  const departments = useMemo(
    () => Array.from(new Set(openJobs.map((j) => j.department).filter(Boolean))).sort(),
    [openJobs]
  );

  const filteredOpenJobs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return openJobs.filter((j) => {
      const matchesQ = !q || `${j.id} ${j.title} ${j.department} ${j.location}`.toLowerCase().includes(q);
      const matchesDept = !department || j.department === department;
      return matchesQ && matchesDept;
    });
  }, [openJobs, search, department]);

  const totalPages = Math.max(1, Math.ceil(filteredOpenJobs.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedJobs = filteredOpenJobs.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  async function handleCreateJob(payload) {
    setSavingJob(true);
    setError('');
    try {
      const res = await hrApi.createJob(payload, adminKey);
      await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      setModalOpen(false);
      setNotice(`Created requisition ${res.job?.id || ''} (${payload.title}).`);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not create job role.');
    } finally {
      setSavingJob(false);
    }
  }

  return (
    <div className="flex flex-col w-full gap-6">
      {/* Breadcrumb & Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <nav aria-label="Breadcrumb" className="font-caption text-caption text-on-surface-variant mb-1.5">
            <span>Home</span>
            <span className="mx-1.5 text-outline-variant">/</span>
            <span className="text-on-surface font-medium">Dashboard</span>
          </nav>
          <h1 className="font-display text-display text-on-surface tracking-tight">Recruitment Dashboard</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-0.5">
            Live overview of open requisitions, candidate match scores, and scheduled interviews.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button variant="secondary" radius="lg" iconLeft="groups" onClick={() => navigate('/candidates')}>
            Candidate Pipeline
          </Button>
          {isHrRole && (
            <Button variant="primary" radius="lg" elevated iconLeft="add" onClick={() => setModalOpen(true)}>
              Create Job Role
            </Button>
          )}
        </div>
      </div>

      {(error || notice) && (
        <Alert
          variant={error ? 'error' : 'success'}
          onDismiss={() => {
            setError('');
            setNotice('');
          }}
        >
          {error || notice}
        </Alert>
      )}

      {/* 5 Clickable KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {kpis.map((card) => (
          <Link
            key={card.label}
            to={card.to}
            className="group bg-surface-container-lowest p-4 rounded-xl border border-[#E2E8F0] shadow-sm hover:border-primary-container hover:shadow-md transition-all flex flex-col justify-between gap-4"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-on-surface-variant">
                {card.label}
              </span>
              <Icon name={card.icon} className="text-[19px] text-secondary group-hover:text-primary-container transition-colors" />
            </div>
            <div className="flex items-end justify-between">
              <span className="font-display text-[28px] leading-none font-semibold text-on-surface">
                {loading ? '—' : card.value}
              </span>
              <Icon
                name="arrow_forward"
                className="text-[18px] text-outline group-hover:text-primary-container group-hover:translate-x-0.5 transition-all"
              />
            </div>
          </Link>
        ))}
      </div>

      {/* Active Job Openings (full width) followed by Recent Activity below */}
      <div className="flex flex-col gap-5">
        {/* Active Job Openings Table */}
        <section className="bg-surface-container-lowest rounded-xl border border-[#E2E8F0] shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-[#E2E8F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <h2 className="font-headline-md text-headline-md text-on-surface">Active Job Openings</h2>
              <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge font-semibold">
                {openJobs.length} Active
              </span>
            </div>
            <Link to="/jobs" className="font-label-default text-label-default text-primary-container hover:underline">
              Manage all jobs →
            </Link>
          </div>

          <div className="p-4 border-b border-[#E2E8F0] bg-surface-container-low/30 flex flex-col sm:flex-row gap-3 items-center">
            <div className="relative flex-1 w-full">
              <Icon name="search" className="absolute left-3 top-1/2 -translate-y-1/2 text-outline text-[18px]" />
              <input
                type="text"
                placeholder="Search jobs by title, department..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                className="w-full h-9 pl-9 pr-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:border-primary-container"
              />
            </div>

            <div className="flex items-center gap-2.5 w-full sm:w-auto">
              <div className="relative flex-1 sm:w-48">
                <select
                  aria-label="Filter open jobs by department"
                  value={department}
                  onChange={(e) => {
                    setDepartment(e.target.value);
                    setPage(1);
                  }}
                  className="w-full h-9 pl-3 pr-8 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface appearance-none cursor-pointer focus:outline-none focus:border-primary-container"
                >
                  <option value="">All Departments</option>
                  {departments.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
                <Icon name="keyboard_arrow_down" className="absolute right-2.5 top-2 text-outline pointer-events-none text-[18px]" />
              </div>
              <StatusBadge status="Open" kind="job" />
            </div>
          </div>

          {pagedJobs.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low/60 text-on-surface-variant border-b border-[#E2E8F0]">
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider">Title & Code</th>
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider">Department</th>
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider text-center">Apps</th>
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider text-center">Avg Match</th>
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider text-center">Shortlisted</th>
                    <th className="py-3 px-4 font-caption text-caption font-semibold uppercase tracking-wider text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {pagedJobs.map((job) => (
                    <tr
                      key={job.id}
                      onClick={() => navigate(`/jobs/${encodeURIComponent(job.id)}`)}
                      className="hover:bg-surface-bright transition-colors cursor-pointer"
                    >
                      <td className="py-3.5 px-4">
                        <div className="font-body-medium text-body-medium text-on-surface font-semibold hover:text-primary transition-colors">
                          {job.title}
                        </div>
                        <div className="font-mono text-[11px] text-secondary mt-0.5">
                          {job.id} • {job.locationShort || job.location}
                        </div>
                      </td>
                      <td className="py-3.5 px-4 font-body-default text-body-default text-on-surface-variant">
                        {job.department}
                      </td>
                      <td className="py-3.5 px-4 text-center font-body-medium text-body-medium text-on-surface">
                        {job.applicantCount || 0}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <MatchScoreBadge score={job.avgMatch} />
                      </td>
                      <td className="py-3.5 px-4 text-center font-body-medium text-body-medium text-on-surface">
                        {job.shortlistedCount || 0}
                      </td>
                      <td className="py-3.5 px-4 text-right whitespace-nowrap">
                        <Link
                          to={`/jobs/${encodeURIComponent(job.id)}`}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-low hover:bg-surface-container text-primary-container font-caption text-caption font-medium transition-colors"
                        >
                          <span>Review</span>
                          <Icon name="arrow_forward" className="text-[14px]" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="py-14 px-6 text-center flex flex-col items-center">
              <div className="w-12 h-12 rounded-full bg-surface-container flex items-center justify-center text-primary-container mb-3">
                <Icon name="work_off" className="text-[24px]" />
              </div>
              <p className="font-title-sm text-title-sm text-on-surface">No Job Requisitions Found</p>
              <p className="font-caption text-caption text-on-surface-variant mt-1 max-w-xs">
                No active openings match your current filter.
              </p>
              <Button variant="primary" size="sm" radius="lg" className="mt-4" iconLeft="add" onClick={() => setModalOpen(true)}>
                Create Job Requisition
              </Button>
            </div>
          )}

          <div className="px-4 py-3 border-t border-[#E2E8F0] flex items-center justify-between gap-3 font-caption text-caption text-on-surface-variant">
            <span>
              Showing {filteredOpenJobs.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1}–
              {Math.min(safePage * PAGE_SIZE, filteredOpenJobs.length)} of {filteredOpenJobs.length} open jobs
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-2.5 py-1 rounded-lg border border-[#E2E8F0] disabled:opacity-40 hover:bg-surface-container-low"
              >
                Previous
              </button>
              <span className="px-2.5 py-1 rounded-lg bg-primary text-on-primary font-medium">{safePage}</span>
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="px-2.5 py-1 rounded-lg border border-[#E2E8F0] disabled:opacity-40 hover:bg-surface-container-low"
              >
                Next
              </button>
            </div>
          </div>
        </section>

        {/* Recent Activity Feed */}
        <section className="bg-surface-container-lowest rounded-xl border border-[#E2E8F0] shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-[#E2E8F0] flex items-center justify-between">
            <h2 className="font-headline-md text-headline-md text-on-surface">Recent Activity</h2>
            <button
              type="button"
              onClick={loadAll}
              aria-label="Refresh recent activity"
              className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
            >
              <Icon name="sync" className="text-[18px]" />
            </button>
          </div>

          <div className="divide-y divide-[#E2E8F0] max-h-[360px] overflow-y-auto">
            {activity.length > 0 ? (
              activity.map((event) => {
                const style = ACTIVITY_ICONS[event.kind] || ACTIVITY_ICONS.status_changed;
                return (
                  <div key={event.id} className="p-4 flex items-start gap-3">
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${style.tone}`}>
                      <Icon name={style.icon} className="text-[16px]" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="font-body-medium text-body-medium text-on-surface leading-snug">{event.title}</p>
                      {event.detail && (
                        <p className="font-caption text-caption text-on-surface-variant mt-0.5 truncate">{event.detail}</p>
                      )}
                      <p className="text-[11px] text-secondary mt-1">{formatDateTime(event.createdAt)}</p>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-6 text-center font-caption text-caption text-on-surface-variant">
                Activity logs will appear as candidates apply and HR actions are recorded.
              </div>
            )}
          </div>

          <div className="px-4 py-3 border-t border-[#E2E8F0] bg-surface-container-low/40 text-center">
            <Link to="/sync" className="font-label-default text-label-default text-primary-container hover:underline">
              View portal sync & integration status →
            </Link>
          </div>
        </section>
      </div>

      <JobModal
        open={modalOpen}
        job={null}
        statuses={statuses}
        employmentTypes={employmentTypes}
        saving={savingJob}
        onClose={() => setModalOpen(false)}
        onSave={handleCreateJob}
      />
    </div>
  );
}
