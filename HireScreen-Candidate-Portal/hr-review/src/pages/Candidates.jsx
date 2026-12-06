import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import * as hrApi from '../api/hrApi.js';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import { downloadCsv } from '../utils/csvExport.js';
import { formatDate } from '../utils/formatters.js';
import { HR_STATUSES, getCandidateFacingStatus } from '../utils/statuses.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import MatchScoreBadge from '../components/ui/MatchScoreBadge.jsx';
import StatusBadge from '../components/ui/StatusBadge.jsx';
import CandidateDrawer from '../components/candidates/CandidateDrawer.jsx';
import MergeQueueModal from '../components/candidates/MergeQueueModal.jsx';
import UploadResumesModal from '../components/candidates/UploadResumesModal.jsx';
import ResumePreviewModal from '../components/applications/ResumePreviewModal.jsx';

const DEFAULT_STATUS_LIST = HR_STATUSES.map((s) => s.label);

export default function Candidates() {
  const { auth, isHrRole } = useHrAuth();
  const navigate = useNavigate();
  const { jobId: routeJobId } = useParams();
  const [params, setParams] = useSearchParams();

  const [applications, setApplications] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [statuses, setStatuses] = useState(DEFAULT_STATUS_LIST);
  const [pendingMerges, setPendingMerges] = useState(0);
  const [mergeItems, setMergeItems] = useState([]);
  const [mergeModalOpen, setMergeModalOpen] = useState(false);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [resolvingMergeId, setResolvingMergeId] = useState('');

  const [search, setSearch] = useState(params.get('q') || '');
  const [statusFilter, setStatusFilter] = useState(params.get('status') || '');
  const [jobFilter, setJobFilter] = useState(routeJobId || params.get('jobId') || '');
  const [matchFilter, setMatchFilter] = useState('');
  const [sortBy, setSortBy] = useState('match_desc');

  const [selectedRefs, setSelectedRefs] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeRef, setActiveRef] = useState('');
  const [detail, setDetail] = useState(null);

  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [savingStatus, setSavingStatus] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [rescoring, setRescoring] = useState(false);
  const [savingNote, setSavingNote] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [inlineResume, setInlineResume] = useState({ ref: '', url: '', loading: false });
  const [fullPreviewOpen, setFullPreviewOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setSearch(params.get('q') || '');
    setStatusFilter(params.get('status') || '');
    setJobFilter(routeJobId || params.get('jobId') || '');
    const directRef = params.get('ref');
    if (directRef) {
      setActiveRef(directRef);
      setDrawerOpen(true);
    }
  }, [params]);

  const loadData = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) setLoading(true);
      try {
        const [appsRes, jobsRes, mqRes] = await Promise.all([
          hrApi.getApplications(auth),
          hrApi.getJobs(auth).catch(() => ({ items: [] })),
          hrApi.getMergeQueue(auth).catch(() => ({ items: [] })),
        ]);
        setApplications(appsRes.items || []);
        setPendingMerges(appsRes.pendingMerges || 0);
        setMergeItems(mqRes.items || []);
        if (appsRes.statuses?.length) setStatuses(appsRes.statuses);
        setJobs(jobsRes.items || []);
      } catch (err) {
        setError(err.message || 'Could not load candidates.');
      } finally {
        setLoading(false);
      }
    },
    [auth]
  );

  const loadDetail = useCallback(
    async (ref) => {
      if (!ref) {
        setDetail(null);
        return;
      }
      setDetailLoading(true);
      try {
        const res = await hrApi.getApplication(ref, auth);
        setDetail(res);
      } catch (err) {
        setError(err.message || 'Could not load candidate dossier.');
      } finally {
        setDetailLoading(false);
      }
    },
    [auth]
  );

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (!drawerOpen || !activeRef) return;
    setInlineResume((prev) => {
      if (prev.url) URL.revokeObjectURL(prev.url);
      return { ref: '', url: '', loading: false };
    });
    setFullPreviewOpen(false);
    loadDetail(activeRef);
  }, [drawerOpen, activeRef, loadDetail]);

  useEffect(() => {
    return () => {
      if (inlineResume.url) URL.revokeObjectURL(inlineResume.url);
    };
  }, [inlineResume.url]);

  const visibleApplications = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = applications.filter((app) => {
      const skillsText = (app.matchDetails?.matchedSkills || []).join(' ');
      const text = `${app.applicationRef} ${app.goldenCandidateId || ''} ${app.name} ${app.email} ${app.jobTitle} ${app.jobId} ${skillsText}`.toLowerCase();
      const score = Number(app.matchScore || 0);
      const matchesMatch =
        !matchFilter ||
        (matchFilter === '85+' && score >= 85) ||
        (matchFilter === '65-84' && score >= 65 && score < 85) ||
        (matchFilter === '<65' && score < 65);
      return (
        (!q || text.includes(q)) &&
        (!statusFilter || app.hrStatus === statusFilter) &&
        (!jobFilter || app.jobId === jobFilter) &&
        matchesMatch
      );
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === 'match_desc') return (b.matchScore || 0) - (a.matchScore || 0);
      if (sortBy === 'match_asc') return (a.matchScore || 0) - (b.matchScore || 0);
      if (sortBy === 'name') return String(a.name || '').localeCompare(String(b.name || ''));
      return String(b.receivedAt || '').localeCompare(String(a.receivedAt || ''));
    });
  }, [applications, search, statusFilter, jobFilter, matchFilter, sortBy]);

  const counts = useMemo(
    () => ({
      total: applications.length,
      benchmark: applications.filter((a) => (a.matchScore || 0) >= 85).length,
      shortlisted: applications.filter((a) => a.hrStatus === 'Shortlisted').length,
      interviews: applications.filter((a) => a.hrStatus === 'Interview Scheduled').length,
      onHold: applications.filter((a) => a.hrStatus === 'On Hold').length,
    }),
    [applications]
  );

  const jobsWithApps = useMemo(() => {
    const map = {};
    applications.forEach((a) => {
      map[a.jobId] = (map[a.jobId] || 0) + 1;
    });
    return jobs.filter((j) => map[j.id] > 0).map((j) => ({ ...j, count: map[j.id] }));
  }, [jobs, applications]);

  const activeIndex = useMemo(
    () => visibleApplications.findIndex((a) => a.applicationRef === activeRef),
    [visibleApplications, activeRef]
  );

  function updateFilterParam(key, value) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  function toggleSelect(ref) {
    setSelectedRefs((prev) => (prev.includes(ref) ? prev.filter((r) => r !== ref) : [...prev, ref]));
  }

  function toggleSelectAll() {
    const visibleIds = visibleApplications.map((a) => a.applicationRef);
    const allSelected = visibleIds.length > 0 && visibleIds.every((id) => selectedRefs.includes(id));
    setSelectedRefs(allSelected ? [] : visibleIds);
  }

  async function handleBulkAction(targetStatus) {
    if (!selectedRefs.length) return;
    setBulkBusy(true);
    setError('');
    setNotice('');
    try {
      const res = await hrApi.bulkUpdateStatus(selectedRefs, targetStatus, `Bulk action: ${targetStatus}`, auth);
      await hrApi.syncCandidatePortal(auth).catch(() => null);
      setNotice(`Updated ${res.count} candidate(s) to "${targetStatus}".`);
      setSelectedRefs([]);
      await loadData({ silent: true });
    } catch (err) {
      setError(err.message || 'Bulk update failed.');
    } finally {
      setBulkBusy(false);
    }
  }

  async function handleUpdateStatus(nextStatus, statusNote) {
    if (!detail) return;
    setSavingStatus(true);
    setError('');
    setNotice('');
    try {
      await hrApi.updateApplicationStatus(detail.applicationRef, nextStatus, statusNote, auth);
      const syncResult = await hrApi.syncCandidatePortal(auth).catch(() => null);
      const candidateLabel = getCandidateFacingStatus(nextStatus);
      const syncMsg =
        syncResult?.configured && syncResult?.synced
          ? ' Synced immediately to Candidate Portal.'
          : ' Candidate Portal reflects updates on the next sync cycle.';
      setNotice(`Updated ${detail.candidate?.fullName || detail.applicationRef} to "${nextStatus}" (Candidate sees "${candidateLabel}").${syncMsg}`);
      await Promise.all([loadData({ silent: true }), loadDetail(detail.applicationRef)]);
    } catch (err) {
      setError(err.message || 'Could not update status.');
    } finally {
      setSavingStatus(false);
    }
  }

  async function handleCorrectProfile(ref, payload) {
    setSavingProfile(true);
    setError('');
    try {
      await hrApi.correctCandidateProfile(ref, payload, auth);
      setNotice('Saved parsed profile corrections and recalculated Match %.');
      await Promise.all([loadData({ silent: true }), loadDetail(ref)]);
    } catch (err) {
      setError(err.message || 'Could not save corrections.');
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleResolveMerge(mergeId, action) {
    setResolvingMergeId(mergeId);
    setError('');
    try {
      await hrApi.resolveMerge(mergeId, action, auth);
      setNotice(action === 'merge' ? 'Merged candidate into Golden Record.' : 'Marked records as separate candidates.');
      await loadData({ silent: true });
    } catch (err) {
      setError(err.message || 'Could not resolve merge item.');
    } finally {
      setResolvingMergeId('');
    }
  }

  async function handleRescore(ref) {
    setRescoring(true);
    setError('');
    try {
      const res = await hrApi.rescoreApplication(ref, auth);
      setDetail((prev) => (prev ? { ...prev, matchScore: res.matchScore, matchDetails: res.matchDetails } : prev));
      await loadData({ silent: true });
    } catch (err) {
      setError(err.message || 'Could not recalculate match score.');
    } finally {
      setRescoring(false);
    }
  }

  async function handleAddNote(text, author) {
    if (!detail) return;
    setSavingNote(true);
    setError('');
    try {
      const res = await hrApi.addApplicationNote(detail.applicationRef, text, author, auth);
      setDetail((prev) => (prev ? { ...prev, notes: res.notes } : prev));
      await loadData({ silent: true });
    } catch (err) {
      setError(err.message || 'Could not save note.');
    } finally {
      setSavingNote(false);
    }
  }

  const handleLoadInlineResume = useCallback(
    async (ref) => {
      if (!ref) return;
      setInlineResume((prev) => ({ ...prev, ref, loading: true }));
      setError('');
      try {
        const blob = await hrApi.fetchResumeBlob(ref, auth, { inline: true });
        const blobUrl = URL.createObjectURL(blob);
        setInlineResume((prev) => {
          if (prev.url) URL.revokeObjectURL(prev.url);
          return { ref, url: blobUrl, loading: false };
        });
      } catch (err) {
        setInlineResume({ ref, url: '', loading: false });
        setError(err.message || 'Could not preview resume.');
      }
    },
    [auth]
  );

  async function handleDownloadResume() {
    if (!detail) return;
    setDownloading(true);
    setError('');
    try {
      const blob = await hrApi.fetchResumeBlob(detail.applicationRef, auth);
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = detail.resumeName || 'candidate-resume';
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    } catch (err) {
      setError(err.message || 'Could not download resume.');
    } finally {
      setDownloading(false);
    }
  }

  async function handleOpenFullPreview() {
    if (!detail) return;
    if (inlineResume.ref === detail.applicationRef && inlineResume.url) {
      setFullPreviewOpen(true);
      return;
    }
    await handleLoadInlineResume(detail.applicationRef);
    setFullPreviewOpen(true);
  }

  function handleExportCsv() {
    downloadCsv(
      'hirescreen-candidate-pipeline.csv',
      ['Golden ID', 'Ref', 'Candidate Name', 'Email', 'Mobile', 'Job ID', 'Job Title', 'Match %', 'Total Exp', 'Relevant Exp', 'Career Gaps', 'Activation', 'HR Status', 'Candidate Sees'],
      visibleApplications.map((a) => [
        a.goldenCandidateId || '',
        a.applicationRef,
        a.name,
        a.email,
        a.mobile,
        a.jobId,
        a.jobTitle,
        a.matchScore ?? 0,
        a.matchDetails?.totalExperienceYears ?? a.totalExperience ?? '',
        a.matchDetails?.relevantExperienceYears ?? '',
        a.matchDetails?.careerGapsSummary ?? '',
        a.matchDetails?.activationStatus ?? 'Active',
        a.hrStatus,
        getCandidateFacingStatus(a.hrStatus),
      ])
    );
  }

  const allVisibleSelected =
    visibleApplications.length > 0 && visibleApplications.every((a) => selectedRefs.includes(a.applicationRef));

  const kpiCards = [
    { label: 'TOTAL SOURCED', value: counts.total, onClick: () => { setMatchFilter(''); setStatusFilter(''); updateFilterParam('status', ''); }, active: !statusFilter && !matchFilter },
    { label: '85%+ BENCHMARK', value: counts.benchmark, onClick: () => { setMatchFilter('85+'); setStatusFilter(''); }, active: matchFilter === '85+' },
    { label: 'SHORTLISTED', value: counts.shortlisted, onClick: () => { setMatchFilter(''); setStatusFilter('Shortlisted'); updateFilterParam('status', 'Shortlisted'); }, active: statusFilter === 'Shortlisted' },
    { label: 'INTERVIEWS', value: counts.interviews, onClick: () => { setMatchFilter(''); setStatusFilter('Interview Scheduled'); updateFilterParam('status', 'Interview Scheduled'); }, active: statusFilter === 'Interview Scheduled' },
    { label: 'ON HOLD', value: counts.onHold, onClick: () => { setMatchFilter(''); setStatusFilter('On Hold'); updateFilterParam('status', 'On Hold'); }, active: statusFilter === 'On Hold' },
  ];

  const selectedJob = useMemo(() => jobs.find((j) => j.id === jobFilter) || null, [jobs, jobFilter]);
  const jobScopedCount = useMemo(
    () => (jobFilter ? applications.filter((a) => a.jobId === jobFilter).length : applications.length),
    [applications, jobFilter]
  );

  return (
    <div className="flex flex-col w-full gap-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <nav aria-label="Breadcrumb" className="font-caption text-caption text-on-surface-variant mb-1.5 flex items-center flex-wrap">
            <Link to="/dashboard" className="hover:text-primary transition-colors">
              Home
            </Link>
            <span className="mx-1.5 text-outline-variant">/</span>
            {routeJobId ? (
              <>
                <Link to="/jobs" className="hover:text-primary transition-colors">
                  Jobs
                </Link>
                <span className="mx-1.5 text-outline-variant">/</span>
                <span className="text-on-surface font-medium">{selectedJob ? selectedJob.id : routeJobId}</span>
              </>
            ) : (
              <span className="text-on-surface font-medium">Candidates</span>
            )}
          </nav>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="font-display text-display text-on-surface tracking-tight">
              {selectedJob ? selectedJob.title : 'Candidate Pipeline'}
            </h1>
            <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge font-semibold">
              {jobScopedCount} {jobScopedCount === 1 ? 'Applicant' : 'Applicants'}
            </span>
          </div>
          {selectedJob ? (
            <div className="mt-1 space-y-1.5">
              <p className="font-body-default text-body-default text-on-surface-variant">
                {selectedJob.id} • {selectedJob.department} • {selectedJob.location}
                {selectedJob.experience ? ` • ${selectedJob.experience}` : ''}
              </p>
              <div className="flex flex-wrap items-center gap-1.5">
                {(selectedJob.skills || []).slice(0, 8).map((skill) => (
                  <span
                    key={skill}
                    className="px-2 py-0.5 rounded-full bg-surface-container-low border border-[#E2E8F0] font-caption text-[11px] text-on-surface-variant"
                  >
                    {skill}
                  </span>
                ))}
                {routeJobId && (
                  <Link
                    to="/candidates"
                    className="ml-1 font-caption text-caption font-medium text-primary hover:underline"
                  >
                    View all candidates →
                  </Link>
                )}
              </div>
            </div>
          ) : (
            <p className="font-body-default text-body-default text-on-surface-variant mt-0.5">
              Golden Record deduplication, 85% benchmark scoring, experience split, career gaps, and activation insights.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {isHrRole && (
            <Button
              variant="secondary"
              size="sm"
              radius="lg"
              iconLeft="upload_file"
              onClick={() => setUploadModalOpen(true)}
            >
              Upload Resumes
            </Button>
          )}
          {isHrRole && (
            <Button
              variant={pendingMerges > 0 ? 'primary' : 'secondary'}
              size="sm"
              radius="lg"
              iconLeft="merge_type"
              onClick={() => setMergeModalOpen(true)}
            >
              Merge Queue ({pendingMerges})
            </Button>
          )}
          <Button variant="secondary" size="sm" radius="lg" iconLeft="download" onClick={handleExportCsv}>
            Export CSV
          </Button>
          <Button variant="primary" size="sm" radius="lg" elevated iconLeft="refresh" loading={loading} onClick={() => loadData()}>
            Refresh
          </Button>
        </div>
      </div>

      {/* Merge Queue Alert */}
      {isHrRole && pendingMerges > 0 && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-amber-900 font-body-medium text-body-medium">
            <Icon name="warning" className="text-[20px] text-amber-700" />
            <span>
              <strong>{pendingMerges}</strong> potential duplicate candidate record(s) flagged for Golden Record merge review.
            </span>
          </div>
          <Button variant="secondary" size="sm" radius="lg" onClick={() => setMergeModalOpen(true)}>
            Review & Merge
          </Button>
        </div>
      )}

      {/* Requisition Filter Pills */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-caption text-caption text-secondary mr-1">Positions:</span>
        <button
          type="button"
          onClick={() => {
            if (routeJobId) {
              navigate('/candidates');
            } else {
              setJobFilter('');
              updateFilterParam('jobId', '');
            }
          }}
          className={`h-8 px-3 rounded-full border font-caption text-caption font-medium transition-colors ${
            !jobFilter
              ? 'bg-primary text-on-primary border-primary'
              : 'bg-surface-container-lowest text-on-surface-variant border-[#E2E8F0] hover:bg-surface-container-low'
          }`}
        >
          All Positions ({applications.length})
        </button>
        {jobsWithApps.map((j) => (
          <button
            key={j.id}
            type="button"
            onClick={() => {
              if (routeJobId) {
                navigate(`/jobs/${encodeURIComponent(j.id)}`);
              } else {
                setJobFilter(j.id);
                updateFilterParam('jobId', j.id);
              }
            }}
            className={`h-8 px-3 rounded-full border font-caption text-caption font-medium transition-colors ${
              jobFilter === j.id
                ? 'bg-primary text-on-primary border-primary'
                : 'bg-surface-container-lowest text-on-surface-variant border-[#E2E8F0] hover:bg-surface-container-low'
            }`}
          >
            {j.id} ({j.count})
          </button>
        ))}
      </div>

      {/* 5 Pipeline KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {kpiCards.map((c) => (
          <button
            key={c.label}
            type="button"
            onClick={c.onClick}
            className={`text-left p-3.5 rounded-xl border transition-all cursor-pointer ${
              c.active
                ? 'bg-surface-container-lowest border-primary-container ring-2 ring-primary-container/15 shadow-sm'
                : 'bg-surface-container-lowest border-[#E2E8F0] hover:border-[#CBD5E1] shadow-sm'
            }`}
          >
            <span className="text-[11px] font-semibold uppercase tracking-wider text-on-surface-variant">{c.label}</span>
            <p className="font-display text-display text-on-surface mt-1 leading-none">{c.value}</p>
          </button>
        ))}
      </div>

      {/* Bulk Actions & Filter Bar */}
      <div className="bg-surface-container-lowest p-4 rounded-xl border border-[#E2E8F0] shadow-sm space-y-3">
        {isHrRole && (
          <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-3">
              <label className="inline-flex items-center gap-2 cursor-pointer font-caption text-caption text-on-surface font-medium">
                <input
                  type="checkbox"
                  checked={allVisibleSelected}
                  onChange={toggleSelectAll}
                  className="w-4 h-4 rounded border-[#CBD5E1] text-primary-container focus:ring-primary-container"
                />
                <span>Select All ({visibleApplications.length})</span>
              </label>
              <span className="font-caption text-caption text-secondary">{selectedRefs.length} selected</span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {(() => {
                const selectedApps = applications.filter((a) => selectedRefs.includes(a.applicationRef));
                const canScheduleSingle =
                  selectedApps.length === 1 &&
                  (selectedApps[0].hrStatus === 'Shortlisted' || selectedApps[0].hrStatus === 'Interview Scheduled');
                return (
                  <>
                    <Button
                      variant="secondary"
                      size="sm"
                      radius="lg"
                      disabled={!selectedRefs.length || bulkBusy}
                      onClick={() => handleBulkAction('Shortlisted')}
                    >
                      Shortlist ({selectedRefs.length})
                    </Button>
                    <Button variant="secondary" size="sm" radius="lg" disabled={!selectedRefs.length || bulkBusy} onClick={() => handleBulkAction('On Hold')}>
                      Put On Hold ({selectedRefs.length})
                    </Button>
                    <Button variant="secondary" size="sm" radius="lg" disabled={!selectedRefs.length || bulkBusy} onClick={() => handleBulkAction('Not Selected')}>
                      Not Selected ({selectedRefs.length})
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      radius="lg"
                      iconLeft="event_available"
                      disabled={!canScheduleSingle}
                      title={!canScheduleSingle ? 'Select 1 Shortlisted candidate to schedule interview' : undefined}
                      onClick={() => navigate(`/interviews?ref=${encodeURIComponent(selectedRefs[0])}`)}
                    >
                      Schedule Interview
                    </Button>
                  </>
                );
              })()}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
          <div className="md:col-span-4 relative flex items-center">
            <Icon name="search" className="absolute left-3 text-outline text-[18px] pointer-events-none" />
            <input
              type="text"
              placeholder="Search name, email, Golden ID, skills..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full h-9 pl-9 pr-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:border-primary-container"
            />
          </div>

          <div className="md:col-span-2 relative">
            <select
              aria-label="Filter by match score"
              value={matchFilter}
              onChange={(e) => setMatchFilter(e.target.value)}
              className="w-full h-9 pl-3 pr-7 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface appearance-none cursor-pointer"
            >
              <option value="">All Scores</option>
              <option value="85+">85%+ Benchmark</option>
              <option value="65-84">65% – 84%</option>
              <option value="<65">Below 65%</option>
            </select>
            <Icon name="keyboard_arrow_down" className="absolute right-2 top-2 text-outline pointer-events-none text-[18px]" />
          </div>

          <div className="md:col-span-3 relative">
            <select
              aria-label="Filter by HR status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                updateFilterParam('status', e.target.value);
              }}
              className="w-full h-9 pl-3 pr-7 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface appearance-none cursor-pointer"
            >
              <option value="">All HR Statuses</option>
              {statuses.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <Icon name="keyboard_arrow_down" className="absolute right-2 top-2 text-outline pointer-events-none text-[18px]" />
          </div>

          <div className="md:col-span-2 relative">
            <select
              aria-label="Sort candidates"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full h-9 pl-3 pr-7 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface appearance-none cursor-pointer"
            >
              <option value="match_desc">Match % (High → Low)</option>
              <option value="match_asc">Match % (Low → High)</option>
              <option value="newest">Most Recent</option>
              <option value="name">Name (A → Z)</option>
            </select>
            <Icon name="keyboard_arrow_down" className="absolute right-2 top-2 text-outline pointer-events-none text-[18px]" />
          </div>

          <div className="md:col-span-1 flex md:justify-end">
            <button
              type="button"
              onClick={() => {
                setSearch('');
                setStatusFilter('');
                setJobFilter('');
                setMatchFilter('');
                setParams(new URLSearchParams(), { replace: true });
              }}
              className="font-label-default text-label-default text-primary-container hover:underline whitespace-nowrap"
            >
              Reset
            </button>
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

      {/* Candidates Table */}
      <div className="bg-surface-container-lowest rounded-xl border border-[#E2E8F0] shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-on-surface-variant">Loading candidate pipeline...</div>
        ) : visibleApplications.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low/60 text-on-surface-variant border-b border-[#E2E8F0]">
                  {isHrRole && <th className="py-3 px-3.5 w-10" />}
                  <th className="py-3 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider">Candidate</th>
                  <th className="py-3 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider">Requisition</th>
                  <th className="py-3 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Match %</th>
                  <th className="py-3 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Total / Rel Exp</th>
                  <th className="py-3 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Gaps & Status</th>
                  <th className="py-3 px-3 font-caption text-caption font-semibold uppercase tracking-wider">HR Status</th>
                  <th className="py-3 px-3 font-caption text-caption font-semibold uppercase tracking-wider">Applied</th>
                  <th className="py-3 px-3.5 font-caption text-caption font-semibold uppercase tracking-wider text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {visibleApplications.map((app) => {
                  const checked = selectedRefs.includes(app.applicationRef);
                  const md = app.matchDetails || {};
                  return (
                    <tr
                      key={app.applicationRef}
                      className={`hover:bg-surface-bright transition-colors ${checked ? 'bg-surface-container-low/40' : ''}`}
                    >
                      {isHrRole && (
                        <td className="py-3 px-3.5">
                          <input
                            type="checkbox"
                            aria-label={`Select ${app.name}`}
                            checked={checked}
                            onChange={() => toggleSelect(app.applicationRef)}
                            className="w-4 h-4 rounded border-[#CBD5E1] text-primary-container focus:ring-primary-container"
                          />
                        </td>
                      )}
                      <td className="py-3 px-3.5">
                        <button
                          type="button"
                          onClick={() => {
                            setActiveRef(app.applicationRef);
                            setDrawerOpen(true);
                          }}
                          className="text-left group"
                        >
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-body-medium text-body-medium font-semibold text-on-surface group-hover:text-primary-container transition-colors">
                              {app.name || 'Candidate'}
                            </span>
                            {app.goldenAppCount > 1 && (
                              <span className="px-1.5 py-0.5 rounded bg-surface-container text-primary text-[10px] font-semibold">
                                {app.goldenAppCount} apps
                              </span>
                            )}
                          </div>
                          <div className="font-caption text-caption text-secondary">
                            {app.email}
                            {app.goldenCandidateId ? ` • ${app.goldenCandidateId}` : ''}
                          </div>
                        </button>
                      </td>
                      <td className="py-3 px-3.5">
                        <div className="font-body-default text-body-default text-on-surface leading-snug">
                          {app.jobTitle || app.jobId}
                        </div>
                        <div className="font-mono text-[11px] text-secondary">
                          {app.jobId} • {app.applicationRef}
                        </div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <MatchScoreBadge score={app.matchScore} showBar />
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap font-caption text-caption text-on-surface-variant">
                        <div className="text-on-surface font-medium">
                          {md.totalExperienceYears ?? app.totalExperience ?? '—'} yrs total
                        </div>
                        <div>{md.relevantExperienceYears ?? '—'} yrs rel</div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap font-caption text-caption">
                        <div className="text-on-surface">{md.careerGapsSummary || 'None detected'}</div>
                        <div className={md.activationStatus === 'Inactive' ? 'text-amber-700 font-medium' : 'text-emerald-700 font-medium'}>
                          {md.activationStatus || 'Active'}
                          {md.inactiveSince ? ` (${md.inactiveSince})` : ''}
                        </div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <StatusBadge status={app.hrStatus} />
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap font-caption text-caption text-secondary">
                        {formatDate(app.receivedAt)}
                      </td>
                      <td className="py-3 px-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setActiveRef(app.applicationRef);
                              setDrawerOpen(true);
                            }}
                            className="h-7 px-2.5 rounded-lg bg-surface-container-low hover:bg-surface-container text-primary-container font-caption text-caption font-semibold"
                          >
                            Review
                          </button>
                          {isHrRole && (
                            <button
                              type="button"
                              onClick={() => navigate(`/interviews?ref=${encodeURIComponent(app.applicationRef)}`)}
                              title="Schedule Interview"
                              className="w-7 h-7 rounded-lg border border-[#E2E8F0] hover:bg-surface-container-low text-on-surface-variant flex items-center justify-center"
                            >
                              <Icon name="event_available" className="text-[16px]" />
                            </button>
                          )}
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
              <Icon name="group_off" className="text-[24px]" />
            </div>
            <h2 className="font-headline-md text-headline-md text-on-surface">
              {applications.length ? 'No matching candidates' : 'No candidate applications yet'}
            </h2>
            <p className="font-body-default text-body-default text-on-surface-variant mt-1 max-w-md">
              {applications.length
                ? 'Try clearing your search, 85% benchmark filter, or status filters.'
                : 'When candidates apply on the Candidate Portal, they will appear here with automated Match % scores.'}
            </p>
          </div>
        )}

        <div className="px-4 py-3 border-t border-[#E2E8F0] flex items-center justify-between font-caption text-caption text-on-surface-variant">
          <span>
            Showing {visibleApplications.length} of {applications.length} applications
          </span>
          <span>85%+ benchmark highlighted • No candidate is auto-rejected</span>
        </div>
      </div>

      <CandidateDrawer
        open={drawerOpen}
        detail={detail}
        loading={detailLoading}
        statuses={statuses}
        isHrRole={isHrRole}
        queueIndex={activeIndex}
        queueTotal={visibleApplications.length}
        onClose={() => {
          setDrawerOpen(false);
          if (params.get('ref')) updateFilterParam('ref', '');
        }}
        onPrevCandidate={() => {
          if (activeIndex > 0) setActiveRef(visibleApplications[activeIndex - 1].applicationRef);
        }}
        onNextCandidate={() => {
          if (activeIndex >= 0 && activeIndex < visibleApplications.length - 1) {
            setActiveRef(visibleApplications[activeIndex + 1].applicationRef);
          }
        }}
        onUpdateStatus={handleUpdateStatus}
        savingStatus={savingStatus}
        onCorrectProfile={handleCorrectProfile}
        savingProfile={savingProfile}
        onRescore={handleRescore}
        rescoring={rescoring}
        onAddNote={handleAddNote}
        savingNote={savingNote}
        inlineResumeUrl={inlineResume.ref === detail?.applicationRef ? inlineResume.url : ''}
        inlineResumeLoading={inlineResume.loading}
        onLoadInlineResume={handleLoadInlineResume}
        onOpenFullPreview={handleOpenFullPreview}
        onDownloadResume={handleDownloadResume}
        downloading={downloading}
      />

      <MergeQueueModal
        open={mergeModalOpen}
        items={mergeItems}
        busyId={resolvingMergeId}
        onClose={() => setMergeModalOpen(false)}
        onResolve={handleResolveMerge}
      />

      <ResumePreviewModal
        url={fullPreviewOpen && inlineResume.ref === detail?.applicationRef ? inlineResume.url : ''}
        fileName={detail?.resumeName || 'Candidate Resume'}
        onClose={() => setFullPreviewOpen(false)}
        onDownload={handleDownloadResume}
      />

      <UploadResumesModal
        open={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        jobs={jobs}
        defaultJobId={jobFilter}
        onUpload={async (targetJobId, files) => {
          const res = await hrApi.uploadCandidateResumes(targetJobId, files, auth);
          await loadData({ silent: true });
          if (res.uploadedCount > 0) {
            setNotice(`Processed ${res.uploadedCount} uploaded resume(s) with AI screening.`);
          }
          return res;
        }}
        onSelectApplication={(ref) => {
          setActiveRef(ref);
          setDrawerOpen(true);
        }}
      />
    </div>
  );
}
