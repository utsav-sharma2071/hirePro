import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import * as hrApi from '../api/hrApi.js';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import { downloadCsv } from '../utils/csvExport.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import MatchScoreBadge from '../components/ui/MatchScoreBadge.jsx';
import JobModal from '../components/jobs/JobModal.jsx';
import { getJobStatusStyle } from '../utils/statuses.js';

const DEFAULT_STATUSES = ['Open', 'Closed', 'On Hold', 'Draft'];
const DEFAULT_TYPES = ['Full-time', 'Part-time', 'Contract', 'Internship'];

const selectClass =
  'w-full h-9 px-3 pr-8 rounded-lg bg-surface-container-lowest border border-[#D1D5DB] font-body-default text-body-default text-on-surface appearance-none focus:outline-none focus:ring-1 focus:border-primary-container focus:ring-primary-container cursor-pointer';

export default function JobRequisitions() {
  const { adminKey, isHrRole } = useHrAuth();
  const [params, setParams] = useSearchParams();
  const [jobs, setJobs] = useState([]);
  const [statuses, setStatuses] = useState(DEFAULT_STATUSES);
  const [employmentTypes, setEmploymentTypes] = useState(DEFAULT_TYPES);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState(params.get('status') || '');
  const [departmentFilter, setDepartmentFilter] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingJob, setEditingJob] = useState(null);
  const [savingJob, setSavingJob] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setStatusFilter(params.get('status') || '');
  }, [params]);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await hrApi.getJobs(adminKey);
      setJobs(res.items || []);
      if (res.statuses?.length) setStatuses(res.statuses);
      if (res.employmentTypes?.length) setEmploymentTypes(res.employmentTypes);
    } catch (err) {
      setError(err.message || 'Could not load job requisitions.');
    } finally {
      setLoading(false);
    }
  }, [adminKey]);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const departments = useMemo(
    () => Array.from(new Set(jobs.map((j) => j.department).filter(Boolean))).sort(),
    [jobs]
  );
  const locations = useMemo(
    () => Array.from(new Set(jobs.map((j) => j.locationShort || j.location).filter(Boolean))).sort(),
    [jobs]
  );

  const visibleJobs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return jobs.filter((job) => {
      const text = `${job.id} ${job.title} ${job.department} ${job.location} ${(job.skills || []).join(' ')}`.toLowerCase();
      const loc = job.locationShort || job.location || '';
      return (
        (!q || text.includes(q)) &&
        (!statusFilter || job.status === statusFilter) &&
        (!departmentFilter || job.department === departmentFilter) &&
        (!locationFilter || loc === locationFilter)
      );
    });
  }, [jobs, search, statusFilter, departmentFilter, locationFilter]);

  const totalPages = Math.max(1, Math.ceil(visibleJobs.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedJobs = visibleJobs.slice((safePage - 1) * pageSize, safePage * pageSize);

  const counts = useMemo(
    () => ({
      all: jobs.length,
      open: jobs.filter((j) => j.status === 'Open').length,
      onHold: jobs.filter((j) => j.status === 'On Hold').length,
      closed: jobs.filter((j) => j.status === 'Closed').length,
      draft: jobs.filter((j) => j.status === 'Draft').length,
    }),
    [jobs]
  );

  function selectStatusTab(nextStatus) {
    setStatusFilter(nextStatus);
    setPage(1);
    const next = new URLSearchParams(params);
    if (nextStatus) next.set('status', nextStatus);
    else next.delete('status');
    setParams(next, { replace: true });
  }

  async function handleStatusChange(jobId, nextStatus) {
    setError('');
    setNotice('');
    try {
      await hrApi.updateJobStatus(jobId, nextStatus, adminKey);
      const syncResult = await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      const syncText =
        syncResult?.configured && syncResult?.synced
          ? ' Synced immediately to Candidate Portal.'
          : ' Candidate Portal will pick this up on the next job sync.';
      setNotice(`Updated ${jobId} to ${nextStatus}.${syncText}`);
      await loadJobs();
    } catch (err) {
      setError(err.message || 'Could not update job status.');
    }
  }

  async function handleSaveModal(payload) {
    setSavingJob(true);
    setError('');
    setNotice('');
    try {
      if (editingJob) {
        await hrApi.updateJob(editingJob.id, payload, adminKey);
        setNotice(`Saved changes to ${editingJob.id} and re-scored matching candidates.`);
      } else {
        const res = await hrApi.createJob(payload, adminKey);
        setNotice(`Created requisition ${res.job?.id || ''}.`);
      }
      await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      setModalOpen(false);
      setEditingJob(null);
      await loadJobs();
    } catch (err) {
      setError(err.message || 'Could not save job requisition.');
    } finally {
      setSavingJob(false);
    }
  }

  function handleExportCsv() {
    downloadCsv(
      'hirescreen-job-requisitions.csv',
      ['Requisition ID', 'Title', 'Department', 'Location', 'Experience', 'Openings', 'Applications', 'Avg Match %', 'Status', 'Created Date'],
      visibleJobs.map((j) => [
        j.id,
        j.title,
        j.department,
        j.location,
        j.experience,
        j.openings || 1,
        j.applicantCount || 0,
        j.avgMatch ?? '',
        j.status,
        j.createdDate || '',
      ])
    );
  }

  const filterTabs = [
    { label: 'All Jobs', value: '', count: counts.all },
    { label: 'Open', value: 'Open', count: counts.open },
    { label: 'On Hold', value: 'On Hold', count: counts.onHold },
    { label: 'Closed', value: 'Closed', count: counts.closed },
    { label: 'Drafts', value: 'Draft', count: counts.draft },
  ];

  return (
    <div className="flex flex-col w-full gap-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 font-caption text-caption text-on-surface-variant mb-1.5 flex-wrap">
            <span>Home</span>
            <span className="text-outline-variant">/</span>
            <span>Jobs</span>
            <span className="text-outline-variant">/</span>
            <span className="text-on-surface font-medium">Manage Openings</span>
            <span className="inline-flex items-center gap-1.5 ml-2 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
              Candidate Portal Sync Active
            </span>
          </div>
          <h1 className="font-display text-display text-on-surface tracking-tight">Job Roles & Requisitions</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-0.5">
            Create requisitions, define skill keywords for Match % scoring, and manage Candidate Portal visibility.
          </p>
        </div>

        {isHrRole && (
          <Button
            radius="lg"
            elevated
            iconLeft="add"
            onClick={() => {
              setEditingJob(null);
              setModalOpen(true);
            }}
          >
            Create New Job Role
          </Button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {filterTabs.map((tab) => {
          const active = statusFilter === tab.value;
          return (
            <button
              key={tab.label}
              type="button"
              onClick={() => selectStatusTab(tab.value)}
              className={`h-9 px-3.5 rounded-full border font-caption text-caption font-medium inline-flex items-center gap-2 transition-colors cursor-pointer ${
                active
                  ? 'bg-primary text-on-primary border-primary shadow-sm'
                  : 'bg-surface-container-lowest text-on-surface-variant border-[#E2E8F0] hover:bg-surface-container-low hover:text-on-surface'
              }`}
            >
              <span>{tab.label}</span>
              <span
                className={`px-1.5 py-0.5 rounded-full text-[11px] leading-none ${
                  active ? 'bg-on-primary/20 text-on-primary' : 'bg-surface-container text-primary'
                }`}
              >
                {tab.count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Filter Bar */}
      <div className="bg-surface-container-lowest p-4 rounded-xl shadow-sm border border-[#E2E8F0]">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
          <div className="md:col-span-4 relative flex items-center">
            <Icon name="search" className="absolute left-3 text-outline text-[18px] pointer-events-none" />
            <input
              type="text"
              aria-label="Filter title or REQ code"
              placeholder="Filter title or REQ code..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="w-full h-9 pl-9 pr-3 rounded-lg bg-surface-container-lowest border border-[#D1D5DB] font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:ring-1 focus:border-primary-container focus:ring-primary-container"
            />
          </div>

          <div className="md:col-span-3 relative">
            <select
              aria-label="Filter by department"
              className={selectClass}
              value={departmentFilter}
              onChange={(e) => {
                setDepartmentFilter(e.target.value);
                setPage(1);
              }}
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

          <div className="md:col-span-3 relative">
            <select
              aria-label="Filter by location"
              className={selectClass}
              value={locationFilter}
              onChange={(e) => {
                setLocationFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Locations</option>
              {locations.map((loc) => (
                <option key={loc} value={loc}>
                  {loc}
                </option>
              ))}
            </select>
            <Icon name="keyboard_arrow_down" className="absolute right-2.5 top-2 text-outline pointer-events-none text-[18px]" />
          </div>

          <div className="md:col-span-2 flex items-center justify-between md:justify-end gap-3">
            <button
              type="button"
              onClick={() => {
                setSearch('');
                selectStatusTab('');
                setDepartmentFilter('');
                setLocationFilter('');
              }}
              className="font-label-default text-label-default text-primary-container hover:underline whitespace-nowrap"
            >
              Reset
            </button>
            <Button variant="secondary" size="sm" radius="lg" iconLeft="download" onClick={handleExportCsv}>
              CSV
            </Button>
          </div>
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

      {/* Requisitions Table */}
      <div className="bg-surface-container-lowest rounded-xl shadow-sm border border-[#E2E8F0] overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-on-surface-variant">Loading job requisitions...</div>
        ) : pagedJobs.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low/60 text-on-surface-variant border-b border-[#E2E8F0]">
                  <th className="py-2.5 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider">Requisition & Title</th>
                  <th className="py-2.5 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider">Department & Location</th>
                  <th className="py-2.5 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Experience</th>
                  <th className="py-2.5 px-3 font-caption text-caption font-semibold uppercase tracking-wider text-center">Apps</th>
                  <th className="py-2.5 px-3 font-caption text-caption font-semibold uppercase tracking-wider text-center">Avg Match</th>
                  <th className="py-2.5 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Status</th>
                  <th className="py-2.5 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {pagedJobs.map((job) => {
                  const statusStyle = getJobStatusStyle(job.status);
                  return (
                    <tr key={job.id} className="hover:bg-surface-bright transition-colors">
                      <td className="py-3 px-3.5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-surface-container-high text-primary font-mono text-[11px] font-semibold shrink-0">
                            {job.id}
                          </span>
                          <span className="font-body-medium text-body-medium text-on-surface font-semibold leading-snug">
                            {job.title}
                          </span>
                        </div>
                        <div className="font-caption text-caption text-secondary mt-0.5">
                          {job.employmentType || 'Full-time'} • {job.openings || 1} {job.openings === 1 ? 'opening' : 'openings'}
                        </div>
                      </td>
                      <td className="py-3 px-3.5">
                        <div className="font-body-default text-body-default text-on-surface">{job.department}</div>
                        <div className="font-caption text-caption text-secondary">{job.locationShort || job.location}</div>
                      </td>
                      <td className="py-3 px-3 font-caption text-caption text-on-surface-variant whitespace-nowrap">
                        {job.experience}
                      </td>
                      <td className="py-3 px-3 text-center whitespace-nowrap">
                        <Link
                          to={`/candidates?jobId=${encodeURIComponent(job.id)}`}
                          className="inline-flex items-center justify-center min-w-[26px] h-6 px-2 rounded-full bg-surface-container-low hover:bg-surface-container text-primary-container font-badge text-badge font-semibold"
                        >
                          {job.applicantCount || 0}
                        </Link>
                      </td>
                      <td className="py-3 px-3 text-center whitespace-nowrap">
                        <MatchScoreBadge score={job.avgMatch} />
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        {isHrRole ? (
                          <div className="relative inline-flex items-center">
                            <select
                              aria-label={`Change status for ${job.id}`}
                              value={job.status}
                              onChange={(e) => handleStatusChange(job.id, e.target.value)}
                              className={`h-7 pl-2.5 pr-6 rounded-full border border-transparent font-badge text-badge font-semibold appearance-none cursor-pointer focus:outline-none focus:ring-1 focus:ring-primary-container ${statusStyle.badge}`}
                            >
                              {statuses.map((s) => (
                                <option key={s} value={s} className="bg-surface-container-lowest text-on-surface">
                                  {s}
                                </option>
                              ))}
                            </select>
                            <Icon name="expand_more" className="absolute right-1.5 text-[15px] pointer-events-none opacity-75" />
                          </div>
                        ) : (
                          <span className={`inline-flex items-center h-7 px-2.5 rounded-full font-badge text-badge font-semibold ${statusStyle.badge}`}>
                            {job.status}
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          {isHrRole && (
                            <button
                              type="button"
                              onClick={() => {
                                setEditingJob(job);
                                setModalOpen(true);
                              }}
                              className="h-7 px-2.5 rounded-lg border border-[#E2E8F0] hover:bg-surface-container-low font-caption text-caption font-medium text-on-surface"
                            >
                              Edit
                            </button>
                          )}
                          <Link
                            to={`/candidates?jobId=${encodeURIComponent(job.id)}`}
                            className="h-7 px-2.5 rounded-lg bg-surface-container-low hover:bg-surface-container font-caption text-caption font-medium text-primary-container inline-flex items-center"
                          >
                            View
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="py-14 px-6 text-center flex flex-col items-center">
            <div className="w-12 h-12 rounded-full bg-surface-container flex items-center justify-center text-primary-container mb-3">
              <Icon name="work_outline" className="text-[24px]" />
            </div>
            <h2 className="font-headline-md text-headline-md text-on-surface">No Job Requisitions Found</h2>
            <p className="font-body-default text-body-default text-on-surface-variant mt-1">
              Try clearing your filters or create a new job role.
            </p>
            <Button
              variant="primary"
              size="sm"
              radius="lg"
              className="mt-4"
              iconLeft="add"
              onClick={() => {
                setEditingJob(null);
                setModalOpen(true);
              }}
            >
              Create Requisition
            </Button>
          </div>
        )}

        <div className="px-4 py-3 border-t border-[#E2E8F0] flex flex-wrap items-center justify-between gap-3 font-caption text-caption text-on-surface-variant">
          <div className="flex items-center gap-2">
            <span>Rows per page:</span>
            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              className="h-7 px-2 rounded border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
            >
              {[10, 25, 50].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
            <span>
              • {visibleJobs.length} of {jobs.length} postings
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-2.5 py-1 rounded-lg border border-[#E2E8F0] disabled:opacity-40 hover:bg-surface-container-low"
            >
              Previous
            </button>
            <span>
              Page {safePage} of {totalPages}
            </span>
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
      </div>

      <JobModal
        open={modalOpen}
        job={editingJob}
        statuses={statuses}
        employmentTypes={employmentTypes}
        saving={savingJob}
        onClose={() => {
          setModalOpen(false);
          setEditingJob(null);
        }}
        onSave={handleSaveModal}
      />
    </div>
  );
}
