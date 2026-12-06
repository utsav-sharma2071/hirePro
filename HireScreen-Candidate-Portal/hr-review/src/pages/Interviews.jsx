import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import * as hrApi from '../api/hrApi.js';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import MatchScoreBadge from '../components/ui/MatchScoreBadge.jsx';
import SelectField from '../components/ui/SelectField.jsx';
import TextField from '../components/ui/TextField.jsx';
import ScorecardModal from '../components/interviews/ScorecardModal.jsx';
import NotTakenModal from '../components/interviews/NotTakenModal.jsx';

const PLATFORMS = ['Google Meet', 'Zoom', 'In-Person / Phone'];
const ROUNDS = [
  'Screening Call',
  'Technical Round 1',
  'Technical Round 2',
  'Managerial / System Design',
  'HR / Culture Fit',
  'Final Round',
];
const TIMES = ['09:30 AM', '10:00 AM', '11:00 AM', '12:00 PM', '02:00 PM', '03:00 PM', '04:00 PM', '05:00 PM'];
const DURATIONS = ['30 min', '45 min', '60 min', '90 min'];
const INTERVIEW_ELIGIBLE_STATUSES = new Set(['Shortlisted', 'Interview Scheduled']);

function isInterviewEligibleCandidate(candidate) {
  return Boolean(candidate && INTERVIEW_ELIGIBLE_STATUSES.has(candidate.hrStatus));
}

function isoDateOffset(days = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function generateDraftMeetingLink(platform) {
  if (platform === 'Zoom') {
    const num = Math.floor(10000000000 + Math.random() * 89999999999);
    return `https://zoom.us/j/${num}`;
  }
  const chars = 'abcdefghijkmnpqrstuvwxyz';
  const seg = (n) => Array.from({ length: n }, () => chars[Math.floor(Math.random() * chars.length)]).join('');
  return `https://meet.google.com/${seg(3)}-${seg(4)}-${seg(3)}`;
}

function createInitialForm(defaultRef = '') {
  return {
    applicationRef: defaultRef,
    platform: 'Google Meet',
    round: 'Technical Round 1',
    date: isoDateOffset(1),
    time: '11:00 AM',
    duration: '45 min',
    interviewerName: 'HR Panel Reviewer',
    interviewerEmail: '',
    bccEmails: '',
    interviewerRole: 'Talent Acquisition / Engineering Panel',
    meetingLink: '',
    focusAreas: '',
    autoUpdateStatus: true,
  };
}

export default function Interviews() {
  const { adminKey, isHrRole, user } = useHrAuth();
  const [params] = useSearchParams();
  const preselectedRef = params.get('ref') || '';

  const [candidates, setCandidates] = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [form, setForm] = useState(() => createInitialForm(preselectedRef));

  const [scopeTab, setScopeTab] = useState('all');
  const [statusTab, setStatusTab] = useState('');
  const [dateFilter, setDateFilter] = useState('');
  const [search, setSearch] = useState('');

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [scorecardTarget, setScorecardTarget] = useState(null);
  const [savingScorecard, setSavingScorecard] = useState(false);
  const [notTakenTarget, setNotTakenTarget] = useState(null);
  const [savingNotTaken, setSavingNotTaken] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [appsRes, ivRes] = await Promise.all([
        hrApi.getApplications(adminKey),
        hrApi.getInterviews(adminKey),
      ]);
      const items = appsRes.items || [];
      const eligible = items.filter(isInterviewEligibleCandidate);
      setCandidates(items);
      setInterviews(ivRes.items || []);
      const requestedCandidate = preselectedRef ? items.find((c) => c.applicationRef === preselectedRef) : null;
      if (requestedCandidate && !isInterviewEligibleCandidate(requestedCandidate)) {
        setError(
          `${requestedCandidate.name} (${requestedCandidate.applicationRef}) cannot be scheduled: only Shortlisted candidates can be scheduled for an interview (current: ${requestedCandidate.hrStatus}).`
        );
      }
      setForm((prev) => ({
        ...prev,
        applicationRef:
          preselectedRef && eligible.some((c) => c.applicationRef === preselectedRef)
            ? preselectedRef
            : eligible.some((c) => c.applicationRef === prev.applicationRef)
              ? prev.applicationRef
              : eligible[0]?.applicationRef || '',
      }));
    } catch (err) {
      setError(err.message || 'Could not load interview workspace.');
    } finally {
      setLoading(false);
    }
  }, [adminKey, preselectedRef]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const todayIso = isoDateOffset(0);

  const eligibleInterviews = useMemo(() => {
    const candMap = new Map(candidates.map((c) => [c.applicationRef, c]));
    return interviews.filter((iv) => {
      const cand = candMap.get(iv.applicationRef);
      return !cand || INTERVIEW_ELIGIBLE_STATUSES.has(cand.hrStatus) || cand.hrStatus === 'Selected';
    });
  }, [interviews, candidates]);

  const visibleInterviews = useMemo(() => {
    const q = search.trim().toLowerCase();
    return eligibleInterviews
      .filter((iv) => {
        const text = `${iv.candidateName} ${iv.jobId} ${iv.jobTitle} ${iv.round} ${iv.interviewerName} ${iv.bccEmails || ''}`.toLowerCase();
        const matchesScope =
          scopeTab === 'all' ||
          iv.interviewerName?.toLowerCase() === form.interviewerName.trim().toLowerCase() ||
          (user?.name && iv.interviewerName?.toLowerCase() === user.name.toLowerCase()) ||
          (user?.email && (iv.bccEmails || iv.interviewerEmail || '').toLowerCase().includes(user.email.toLowerCase()));
        const matchesStatus = !statusTab || iv.status === statusTab;
        const matchesDate =
          !dateFilter ||
          (dateFilter === 'today' && iv.date === todayIso) ||
          (dateFilter === 'upcoming' && iv.date >= todayIso && iv.status === 'Scheduled');
        return (!q || text.includes(q)) && matchesScope && matchesStatus && matchesDate;
      })
      .sort((a, b) => {
        const byCreated = (b.createdAt || '').localeCompare(a.createdAt || '');
        if (byCreated !== 0) return byCreated;
        const byUpdated = (b.updatedAt || '').localeCompare(a.updatedAt || '');
        if (byUpdated !== 0) return byUpdated;
        return (b.id || '').localeCompare(a.id || '');
      });
  }, [eligibleInterviews, search, scopeTab, statusTab, dateFilter, form.interviewerName, todayIso, user]);

  const counts = useMemo(
    () => ({
      all: eligibleInterviews.length,
      scheduled: eligibleInterviews.filter((iv) => iv.status === 'Scheduled').length,
      completed: eligibleInterviews.filter((iv) => iv.status === 'Completed').length,
      notTaken: eligibleInterviews.filter((iv) => iv.status === 'Not Taken').length,
      cancelled: eligibleInterviews.filter((iv) => iv.status === 'Cancelled').length,
    }),
    [eligibleInterviews]
  );

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSchedule(e) {
    e.preventDefault();
    if (!form.applicationRef) {
      setError('Select an eligible Shortlisted candidate (85%+ Match) first.');
      return;
    }
    const selectedCand = candidates.find((c) => c.applicationRef === form.applicationRef);
    if (!isInterviewEligibleCandidate(selectedCand)) {
      setError('Only Shortlisted candidates can be scheduled for an interview.');
      return;
    }
    if (!form.interviewerName.trim()) {
      setError('Interviewer name is required.');
      return;
    }
    setSubmitting(true);
    setError('');
    setNotice('');
    try {
      const res = await hrApi.createInterview(form, adminKey);
      await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      const iv = res.interview;
      const bccDisplay = iv.bccEmails || iv.interviewerEmail;
      const bccNote = bccDisplay ? ` & BCC'd to ${bccDisplay}` : '';
      setNotice(
        `Scheduled ${iv.round} for ${iv.candidateName} on ${iv.date} at ${iv.time}.` +
          (iv.meetingLink ? ` Meeting link: ${iv.meetingLink} (emailed to candidate${bccNote}).` : ` Invite queued for candidate${bccNote}.`)
      );
      setForm((prev) => ({ ...createInitialForm(prev.applicationRef), interviewerName: prev.interviewerName, interviewerEmail: prev.interviewerEmail }));
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not schedule interview.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleStatusAction(interviewId, nextStatus) {
    setError('');
    try {
      await hrApi.updateInterview(interviewId, { status: nextStatus }, adminKey);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not update interview.');
    }
  }

  async function handleSaveScorecard(interviewId, payload) {
    setSavingScorecard(true);
    setError('');
    try {
      await hrApi.updateInterview(interviewId, payload, adminKey);
      if (payload.decisionStatus) {
        await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      }
      setScorecardTarget(null);
      setNotice('Evaluation scorecard saved.');
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not save scorecard.');
    } finally {
      setSavingScorecard(false);
    }
  }

  async function handleSaveNotTaken(interviewId, payload) {
    setSavingNotTaken(true);
    setError('');
    try {
      await hrApi.updateInterview(interviewId, payload, adminKey);
      if (payload.decisionStatus) {
        await hrApi.syncCandidatePortal(adminKey).catch(() => null);
      }
      setNotTakenTarget(null);
      setNotice('Interview marked as Not Taken with reason recorded.');
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not record Not Taken reason.');
    } finally {
      setSavingNotTaken(false);
    }
  }

  const eligibleCandidates = useMemo(
    () => candidates.filter(isInterviewEligibleCandidate),
    [candidates]
  );
  const excludedCount = candidates.length - eligibleCandidates.length;

  const candidateOptions = eligibleCandidates.map((c) => ({
    value: c.applicationRef,
    label: `${c.name} — ${c.jobId} • ${c.hrStatus} (${c.matchScore ?? 0}% Fit)`,
  }));

  return (
    <div className="flex flex-col w-full gap-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <nav aria-label="Breadcrumb" className="font-caption text-caption text-on-surface-variant mb-1.5">
            <span>Home</span>
            <span className="mx-1.5 text-outline-variant">/</span>
            <span>Interviews</span>
            <span className="mx-1.5 text-outline-variant">/</span>
            <span className="text-on-surface font-medium">Schedule & Scorecards</span>
          </nav>
          <h1 className="font-display text-display text-on-surface tracking-tight">Interview Management & Scorecards</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-0.5">
            Coordinate interview rounds, sync status updates to Candidate Portal, and record panel scorecards.
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-[#E2E8F0] bg-surface-container-lowest p-1 self-start">
          <button
            type="button"
            onClick={() => setScopeTab('all')}
            className={`px-3 py-1.5 rounded-md font-caption text-caption font-medium transition-colors ${
              scopeTab === 'all' ? 'bg-primary text-on-primary' : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            All Pipeline Interviews ({counts.all})
          </button>
          <button
            type="button"
            onClick={() => setScopeTab('mine')}
            className={`px-3 py-1.5 rounded-md font-caption text-caption font-medium transition-colors ${
              scopeTab === 'mine' ? 'bg-primary text-on-primary' : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Assigned to Me
          </button>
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

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Left: Schedule Interview Form (HR Role only) */}
        <section className="xl:col-span-5 bg-surface-container-lowest rounded-xl border border-[#E2E8F0] shadow-sm p-5 sm:p-6">
          {isHrRole ? (
            <>
              <h2 className="font-headline-md text-headline-md text-on-surface">Schedule New Interview Round</h2>
              <p className="font-caption text-caption text-on-surface-variant mt-0.5 mb-4">
                Select a candidate from the pipeline to book a round and sync their Candidate Portal status.
              </p>

              <form onSubmit={handleSchedule} className="space-y-4">
            <div>
              <span className="block font-label-default text-label-default text-on-surface mb-1.5">Platform</span>
              <div className="grid grid-cols-3 gap-2">
                {PLATFORMS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => updateField('platform', p)}
                    className={`h-9 px-2 rounded-lg border font-caption text-caption font-medium transition-colors ${
                      form.platform === p
                        ? 'bg-surface-container-low border-primary-container text-primary-container font-semibold'
                        : 'bg-surface-container-lowest border-[#D1D5DB] text-on-surface-variant hover:bg-surface-bright'
                    }`}
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1">
              <div className="flex items-end gap-2">
                <div className="flex-1">
                  <SelectField
                    id="iv-candidate"
                    label="Candidate Selection (Shortlisted Only)"
                    required
                    placeholder={eligibleCandidates.length ? 'Select shortlisted candidate...' : 'No Shortlisted candidates yet'}
                    options={candidateOptions}
                    value={form.applicationRef}
                    onChange={(e) => updateField('applicationRef', e.target.value)}
                  />
                </div>
                {form.applicationRef && (
                  <Link
                    to={`/candidates?ref=${encodeURIComponent(form.applicationRef)}`}
                    className="h-[38px] px-3 rounded-lg border border-[#D1D5DB] hover:bg-surface-container-low font-caption text-caption font-medium text-on-surface inline-flex items-center shrink-0"
                  >
                    Dossier
                  </Link>
                )}
              </div>
              {excludedCount > 0 && (
                <p className="font-caption text-[11px] text-on-surface-variant">
                  Only Shortlisted candidates appear here ({excludedCount} non-shortlisted / rejected hidden).
                </p>
              )}
            </div>

            <SelectField
              id="iv-round"
              label="Interview Stage / Round"
              required
              options={ROUNDS}
              value={form.round}
              onChange={(e) => updateField('round', e.target.value)}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <div className="flex items-center justify-between">
                  <label htmlFor="iv-date" className="font-label-default text-label-default text-on-surface">
                    Interview Date <span className="text-error">*</span>
                  </label>
                  <div className="flex gap-2 font-caption text-caption">
                    <button type="button" onClick={() => updateField('date', isoDateOffset(0))} className="text-primary-container hover:underline">
                      Today
                    </button>
                    <button type="button" onClick={() => updateField('date', isoDateOffset(1))} className="text-primary-container hover:underline">
                      Tomorrow
                    </button>
                  </div>
                </div>
                <input
                  id="iv-date"
                  type="date"
                  value={form.date}
                  onChange={(e) => updateField('date', e.target.value)}
                  className="w-full h-[38px] px-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <SelectField
                  id="iv-time"
                  label="Start Time"
                  options={TIMES}
                  value={form.time}
                  onChange={(e) => updateField('time', e.target.value)}
                />
                <SelectField
                  id="iv-duration"
                  label="Duration"
                  options={DURATIONS}
                  value={form.duration}
                  onChange={(e) => updateField('duration', e.target.value)}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <TextField
                id="iv-interviewer-name"
                label="Interviewer Name"
                required
                variant="bordered"
                value={form.interviewerName}
                onChange={(e) => updateField('interviewerName', e.target.value)}
              />
              <TextField
                id="iv-interviewer-email"
                label="Interviewer Email (BCC)"
                type="email"
                variant="bordered"
                placeholder="interviewer@company.com"
                value={form.interviewerEmail}
                onChange={(e) => updateField('interviewerEmail', e.target.value)}
              />
            </div>

            <TextField
              id="iv-bcc-emails"
              label="Additional Interviewer Email(s) for BCC (Optional)"
              variant="bordered"
              placeholder="panel2@company.com, techlead@company.com"
              helperText="Primary Interviewer Email and any comma-separated addresses here receive the invite in BCC."
              value={form.bccEmails}
              onChange={(e) => updateField('bccEmails', e.target.value)}
            />

            <div className="space-y-1.5">
              <div className="flex items-end gap-2">
                <div className="flex-1">
                  <TextField
                    id="iv-link"
                    label={form.platform === 'In-Person / Phone' ? 'Location / Dial-In Details' : `Meeting Link (${form.platform})`}
                    variant="bordered"
                    placeholder={
                      form.platform === 'Google Meet'
                        ? 'Paste https://meet.google.com/xxx-xxxx-xxx (or leave blank to auto-create)'
                        : form.platform === 'Zoom'
                          ? 'Paste https://zoom.us/j/... (or leave blank to auto-create)'
                          : 'Office address or phone dial-in...'
                    }
                    value={form.meetingLink}
                    onChange={(e) => updateField('meetingLink', e.target.value)}
                  />
                </div>
                {form.platform === 'Google Meet' && (
                  <a
                    href="https://meet.google.com/new"
                    target="_blank"
                    rel="noreferrer"
                    className="h-[38px] px-3 rounded-lg border border-[#D1D5DB] hover:bg-surface-container-low font-caption text-caption font-medium text-primary-container inline-flex items-center gap-1 shrink-0"
                    title="Open Google Meet to generate a real meeting URL"
                  >
                    <span>New Meet</span>
                    <Icon name="open_in_new" className="text-[14px]" />
                  </a>
                )}
                {form.platform !== 'In-Person / Phone' && (
                  <Button
                    type="button"
                    variant="secondary"
                    radius="lg"
                    iconLeft="auto_awesome"
                    onClick={() => updateField('meetingLink', generateDraftMeetingLink(form.platform))}
                  >
                    Generate
                  </Button>
                )}
              </div>
              {form.platform !== 'In-Person / Phone' && (
                <p className="font-caption text-[11px] text-on-surface-variant">
                  If you provide a Meet URL above, that exact link is sent; otherwise a new meeting link is created automatically when scheduled.
                </p>
              )}
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="iv-focus" className="font-label-default text-label-default text-on-surface">
                Assessment Focus Areas (Optional)
              </label>
              <textarea
                id="iv-focus"
                rows={2}
                placeholder="Key technical competencies or system design areas to calibrate..."
                value={form.focusAreas}
                onChange={(e) => updateField('focusAreas', e.target.value)}
                className="w-full p-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
              />
            </div>

            <label className="flex items-start gap-2.5 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={form.autoUpdateStatus}
                onChange={(e) => updateField('autoUpdateStatus', e.target.checked)}
                className="w-4 h-4 mt-0.5 rounded border-[#CBD5E1] text-primary-container focus:ring-primary-container"
              />
              <span className="font-caption text-caption text-on-surface-variant">
                Automatically update candidate HR status to <strong className="text-on-surface">Interview Scheduled</strong> (Candidate Portal shows <strong className="text-on-surface">Interview scheduled</strong>)
              </span>
            </label>

            <div className="pt-2 flex items-center justify-end gap-2.5">
              <Button variant="secondary" radius="lg" onClick={() => setForm(createInitialForm(form.applicationRef))}>
                Reset
              </Button>
              <Button type="submit" radius="lg" elevated loading={submitting} loadingText="Scheduling..." disabled={!candidates.length}>
                Confirm & Schedule
              </Button>
            </div>
          </form>
            </>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-surface-container flex items-center justify-center text-primary-container">
                  <Icon name="badge" className="text-[22px]" />
                </div>
                <div>
                  <h2 className="font-headline-md text-headline-md text-on-surface">Interviewer Workspace</h2>
                  <p className="font-caption text-caption text-on-surface-variant">
                    Signed in as {user?.name || 'Interviewer'} ({user?.role || 'interviewer'})
                  </p>
                </div>
              </div>
              <p className="font-body-default text-body-default text-on-surface-variant leading-relaxed">
                As an Interviewer, you can review scheduled rounds, join meeting links, submit evaluation scorecards, or mark an interview as <strong className="text-on-surface">Not Taken</strong> with a documented reason.
              </p>
              <div className="p-3.5 rounded-lg bg-surface-container-low border border-[#E2E8F0] font-caption text-caption text-on-surface-variant">
                Scheduling new rounds and final Selected / Not Selected status changes remain restricted to HR Operations.
              </div>
            </div>
          )}
        </section>

        {/* Right: Interview Pipeline & Scorecards */}
        <section className="xl:col-span-7 bg-surface-container-lowest rounded-xl border border-[#E2E8F0] shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-[#E2E8F0] flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <h2 className="font-headline-md text-headline-md text-on-surface">Interview Pipeline</h2>
              <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge font-semibold">
                {visibleInterviews.length} of {counts.all}
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {[
                { label: `All (${counts.all})`, value: '' },
                { label: `Scheduled (${counts.scheduled})`, value: 'Scheduled' },
                { label: `Completed (${counts.completed})`, value: 'Completed' },
                { label: `Not Taken (${counts.notTaken})`, value: 'Not Taken' },
                { label: `Cancelled (${counts.cancelled})`, value: 'Cancelled' },
              ].map((t) => (
                <button
                  key={t.label}
                  type="button"
                  onClick={() => setStatusTab(t.value)}
                  className={`px-2.5 py-1 rounded-full font-caption text-caption font-medium transition-colors ${
                    statusTab === t.value
                      ? 'bg-primary text-on-primary'
                      : 'bg-surface-container-low text-on-surface-variant hover:bg-surface-container'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="p-4 border-b border-[#E2E8F0] bg-surface-container-low/30 flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Icon name="search" className="absolute left-3 top-1/2 -translate-y-1/2 text-outline text-[18px]" />
              <input
                type="text"
                placeholder="Search candidate, role, round, interviewer..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full h-9 pl-9 pr-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
              />
            </div>

            <select
              aria-label="Filter interviews by date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="h-9 px-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
            >
              <option value="">All Dates</option>
              <option value="today">Today Only</option>
              <option value="upcoming">Upcoming Scheduled</option>
            </select>
          </div>

          <div className="divide-y divide-[#E2E8F0]">
            {loading ? (
              <div className="p-10 text-center text-on-surface-variant">Loading interviews...</div>
            ) : visibleInterviews.length > 0 ? (
              visibleInterviews.map((iv) => (
                <div key={iv.id} className="p-4 sm:p-5 flex flex-col gap-3 hover:bg-surface-bright transition-colors">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <Link
                          to={`/candidates?ref=${encodeURIComponent(iv.applicationRef)}`}
                          className="font-title-sm text-title-sm text-on-surface hover:text-primary-container"
                        >
                          {iv.candidateName}
                        </Link>
                        <MatchScoreBadge score={iv.matchScore} />
                        <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge">
                          {iv.round}
                        </span>
                      </div>
                      <p className="font-caption text-caption text-on-surface-variant mt-0.5">
                        {iv.jobId} — {iv.jobTitle} • Interviewer: {iv.interviewerName}
                        {(iv.bccEmails || iv.interviewerEmail) && ` • BCC: ${iv.bccEmails || iv.interviewerEmail}`}
                      </p>
                    </div>

                    <span
                      className={`px-2.5 py-0.5 rounded-full font-badge text-badge font-semibold ${
                        iv.status === 'Completed'
                          ? 'bg-emerald-50 text-emerald-700'
                          : iv.status === 'Not Taken'
                            ? 'bg-amber-50 text-amber-800 border border-amber-200'
                            : iv.status === 'Cancelled'
                              ? 'bg-error-container text-on-error-container'
                              : 'bg-teal-100 text-teal-800'
                      }`}
                    >
                      {iv.status}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 font-caption text-caption text-on-surface-variant">
                    <span className="inline-flex items-center gap-1">
                      <Icon name="calendar_today" className="text-[15px] text-secondary" />
                      {iv.date} at {iv.time} ({iv.duration})
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Icon name="videocam" className="text-[15px] text-secondary" />
                      {iv.platform}
                    </span>
                    {iv.meetingLink && (
                      <span className="inline-flex items-center gap-2">
                        <a
                          href={iv.meetingLink}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-primary-container hover:underline font-medium"
                        >
                          <span>Join Link</span>
                          <Icon name="open_in_new" className="text-[14px]" />
                        </a>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(iv.meetingLink);
                            setNotice(`Copied meeting link for ${iv.candidateName}.`);
                          }}
                          className="text-on-surface-variant hover:text-primary-container inline-flex items-center gap-0.5 cursor-pointer"
                          title="Copy meeting link"
                        >
                          <Icon name="content_copy" className="text-[13px]" />
                          <span>Copy</span>
                        </button>
                      </span>
                    )}
                  </div>

                  {iv.notTakenReason && (
                    <div className="p-3 rounded-lg bg-amber-50/80 border border-amber-200 font-caption text-caption text-amber-900">
                      <strong>Not Taken Reason:</strong> {iv.notTakenReason}
                    </div>
                  )}

                  {iv.scorecard && (
                    <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0] flex flex-wrap items-center justify-between gap-2">
                      <div className="font-caption text-caption text-on-surface">
                        <strong>Scorecard:</strong> {iv.scorecard.rating}/5 •{' '}
                        <span className="font-semibold text-primary">{iv.scorecard.recommendation}</span>
                        {iv.scorecard.feedback && <span className="text-on-surface-variant"> — {iv.scorecard.feedback}</span>}
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Button variant="primary" size="sm" radius="lg" iconLeft="grading" onClick={() => setScorecardTarget(iv)}>
                      {iv.scorecard ? 'Edit Scorecard' : 'Submit Scorecard'}
                    </Button>
                    {iv.status === 'Scheduled' && (
                      <>
                        <Button variant="secondary" size="sm" radius="lg" onClick={() => handleStatusAction(iv.id, 'Completed')}>
                          Mark Completed
                        </Button>
                        <Button variant="secondary" size="sm" radius="lg" iconLeft="event_busy" onClick={() => setNotTakenTarget(iv)}>
                          Mark Not Taken
                        </Button>
                        {isHrRole && (
                          <Button variant="secondary" size="sm" radius="lg" onClick={() => handleStatusAction(iv.id, 'Cancelled')}>
                            Cancel
                          </Button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <div className="py-12 px-6 text-center flex flex-col items-center">
                <div className="w-12 h-12 rounded-full bg-surface-container flex items-center justify-center text-primary-container mb-3">
                  <Icon name="event_busy" className="text-[24px]" />
                </div>
                <p className="font-title-sm text-title-sm text-on-surface">No interviews match the current filters</p>
                <p className="font-caption text-caption text-on-surface-variant mt-1">
                  Use the form on the left to schedule a round for any candidate in your pipeline.
                </p>
              </div>
            )}
          </div>
        </section>
      </div>

      <ScorecardModal
        open={Boolean(scorecardTarget)}
        interview={scorecardTarget}
        isHrRole={isHrRole}
        saving={savingScorecard}
        onClose={() => setScorecardTarget(null)}
        onSave={handleSaveScorecard}
      />

      <NotTakenModal
        open={Boolean(notTakenTarget)}
        interview={notTakenTarget}
        isHrRole={isHrRole}
        saving={savingNotTaken}
        onClose={() => setNotTakenTarget(null)}
        onSave={handleSaveNotTaken}
      />
    </div>
  );
}
