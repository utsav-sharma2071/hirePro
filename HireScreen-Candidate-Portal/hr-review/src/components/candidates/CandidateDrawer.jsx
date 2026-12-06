import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';
import MatchScoreBadge from '../ui/MatchScoreBadge.jsx';
import SelectField from '../ui/SelectField.jsx';
import StatusBadge from '../ui/StatusBadge.jsx';
import { ANSWER_LABELS, formatDateTime, initials } from '../../utils/formatters.js';
import { getCandidateFacingStatus } from '../../utils/statuses.js';

const PIPELINE_STAGES = ['New', 'Shortlisted', 'Interview Scheduled', 'Selected'];

function InfoCell({ icon, label, value, href }) {
  return (
    <div className="p-3 rounded-lg bg-surface-container-low/40 border border-[#E2E8F0] flex flex-col gap-1">
      <span className="font-caption text-caption text-on-surface-variant uppercase tracking-wider">{label}</span>
      {href && value ? (
        <a
          href={href}
          className="font-body-medium text-body-medium text-primary-container hover:underline inline-flex items-center gap-1.5 break-all"
        >
          <Icon name={icon} className="text-[16px] text-secondary shrink-0" />
          <span>{value}</span>
        </a>
      ) : (
        <span className="font-body-medium text-body-medium text-on-surface inline-flex items-center gap-1.5 break-words">
          <Icon name={icon} className="text-[16px] text-secondary shrink-0" />
          <span>{value || 'Not provided'}</span>
        </span>
      )}
    </div>
  );
}

export default function CandidateDrawer({
  open,
  detail,
  loading,
  statuses,
  isHrRole,
  queueIndex,
  queueTotal,
  onClose,
  onPrevCandidate,
  onNextCandidate,
  onUpdateStatus,
  savingStatus,
  onCorrectProfile,
  savingProfile,
  onRescore,
  rescoring,
  onAddNote,
  savingNote,
  inlineResumeUrl,
  inlineResumeLoading,
  onLoadInlineResume,
  onOpenFullPreview,
  onDownloadResume,
  downloading,
}) {
  const [nextStatus, setNextStatus] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [noteText, setNoteText] = useState('');
  const [noteAuthor, setNoteAuthor] = useState('HR Reviewer');
  const [activeTab, setActiveTab] = useState('overview');
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileForm, setProfileForm] = useState({});

  useEffect(() => {
    setNextStatus(detail?.hrStatus || '');
    setStatusNote('');
    setActiveTab('overview');
    setEditingProfile(false);
    if (detail) {
      const md = detail.matchDetails || {};
      setProfileForm({
        fullName: detail.candidate?.fullName || '',
        email: detail.candidate?.email || '',
        mobile: detail.candidate?.mobile || '',
        currentLocation: detail.answers?.currentLocation || '',
        totalExperienceYears: md.totalExperienceYears ?? '',
        relevantExperienceYears: md.relevantExperienceYears ?? '',
        careerGapsSummary: md.careerGapsSummary || 'None detected',
        activationStatus: md.activationStatus || 'Active',
        inactiveSince: md.inactiveSince || '',
        pan: '',
      });
    }
  }, [detail?.applicationRef, detail?.hrStatus, detail?.matchScore]);

  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  const isPdf = !String(detail?.resumeName || '').toLowerCase().endsWith('.docx');

  useEffect(() => {
    if (open && activeTab === 'resume' && detail?.applicationRef && isPdf && !inlineResumeUrl && !inlineResumeLoading) {
      onLoadInlineResume(detail.applicationRef);
    }
  }, [open, activeTab, detail?.applicationRef, isPdf, inlineResumeUrl, inlineResumeLoading, onLoadInlineResume]);

  if (!open) return null;

  const candidatePreview = getCandidateFacingStatus(nextStatus || detail?.hrStatus);
  const statusChanged = Boolean(detail && nextStatus && nextStatus !== detail.hrStatus);
  const answerEntries = Object.entries(detail?.answers || {});
  const notesCount = (detail?.notes || []).length;
  const activeStageIndex = detail ? PIPELINE_STAGES.indexOf(detail.hrStatus) : -1;
  const matchDetails = detail?.matchDetails || {};
  const golden = detail?.goldenRecord || {};

  async function handleStatusSubmit(e) {
    e.preventDefault();
    if (!statusChanged) return;
    await onUpdateStatus(nextStatus, statusNote);
    setStatusNote('');
  }

  async function handleProfileSave(e) {
    e.preventDefault();
    if (!detail) return;
    await onCorrectProfile(detail.applicationRef, profileForm);
    setEditingProfile(false);
  }

  async function handleNoteSubmit(e) {
    e.preventDefault();
    if (!noteText.trim()) return;
    await onAddNote(noteText.trim(), noteAuthor.trim() || 'HR Reviewer');
    setNoteText('');
  }

  const tabs = [
    { id: 'overview', label: 'Profile & Match', icon: 'analytics' },
    { id: 'resume', label: 'Resume Viewer', icon: 'description' },
    { id: 'notes', label: `Notes & Activity (${notesCount})`, icon: 'forum' },
  ];

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Candidate review dossier">
      <div className="fixed inset-0 bg-on-surface/40 backdrop-blur-[1px]" onClick={onClose} aria-hidden="true" />

      <div className="relative w-full max-w-3xl bg-surface-container-lowest h-full shadow-2xl border-l border-[#E2E8F0] flex flex-col z-10">
        {/* Drawer Top Bar */}
        <div className="px-5 py-3 bg-surface-container-low/60 border-b border-[#E2E8F0] flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2 flex-wrap">
            {detail && (
              <>
                <span className="px-2.5 py-0.5 rounded-md bg-surface-container-lowest border border-[#E2E8F0] font-mono text-[11px] font-semibold text-on-surface">
                  {detail.applicationRef}
                </span>
                {detail.goldenCandidateId && (
                  <span className="px-2.5 py-0.5 rounded-md bg-surface-container text-primary font-mono text-[11px] font-medium">
                    Golden ID: {detail.goldenCandidateId}
                  </span>
                )}
                {golden.maskedPan && (
                  <span className="px-2 py-0.5 rounded-md bg-surface-container-lowest border border-[#E2E8F0] font-mono text-[11px] text-secondary">
                    PAN: {golden.maskedPan}
                  </span>
                )}
              </>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            {queueTotal > 0 && (
              <div className="flex items-center gap-1.5">
                <span className="font-caption text-caption text-on-surface-variant">
                  {queueIndex + 1} / {queueTotal}
                </span>
                <div className="inline-flex rounded-lg border border-[#E2E8F0] bg-surface-container-lowest overflow-hidden">
                  <button
                    type="button"
                    onClick={onPrevCandidate}
                    disabled={queueIndex <= 0}
                    aria-label="Previous candidate"
                    className="w-7 h-7 flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low disabled:opacity-40"
                  >
                    <Icon name="chevron_left" className="text-[18px]" />
                  </button>
                  <div className="w-[1px] h-7 bg-[#E2E8F0]" />
                  <button
                    type="button"
                    onClick={onNextCandidate}
                    disabled={queueIndex < 0 || queueIndex >= queueTotal - 1}
                    aria-label="Next candidate"
                    className="w-7 h-7 flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low disabled:opacity-40"
                  >
                    <Icon name="chevron_right" className="text-[18px]" />
                  </button>
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={onClose}
              aria-label="Close candidate dossier"
              className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
            >
              <Icon name="close" className="text-[20px]" />
            </button>
          </div>
        </div>

        {/* Drawer Body */}
        {loading || !detail ? (
          <div className="flex-1 flex items-center justify-center gap-2.5 text-on-surface-variant">
            <Icon name="progress_activity" className="animate-spin text-[22px] text-primary-container" />
            <span>Loading candidate dossier...</span>
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto">
            {/* Identity + Pipeline Controls */}
            <div className="p-5 sm:p-6 border-b border-[#E2E8F0]">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                <div className="flex items-start gap-3.5 min-w-0">
                  <div className="w-12 h-12 rounded-full bg-primary text-on-primary flex items-center justify-center font-title-sm text-title-sm shrink-0 shadow-sm">
                    {initials(detail.candidate?.fullName)}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h2 className="font-headline-lg text-headline-lg text-on-surface tracking-tight">
                        {detail.candidate?.fullName || 'Candidate'}
                      </h2>
                      <StatusBadge status={detail.hrStatus} />
                      <MatchScoreBadge score={detail.matchScore} showBenchmarkTag />
                      {detail.source === 'HR Upload' && (
                        <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-caption text-[11px] font-semibold">
                          HR Upload
                        </span>
                      )}
                    </div>
                    <p className="font-body-medium text-body-medium text-on-surface-variant mt-0.5">
                      {detail.jobTitle || detail.jobId}
                      {detail.jobDepartment ? ` • ${detail.jobDepartment}` : ''}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {isHrRole &&
                    (() => {
                      const isShortlistedFlow =
                        detail.hrStatus === 'Shortlisted' || detail.hrStatus === 'Interview Scheduled';
                      if (detail.hrStatus === 'Rejected' || detail.hrStatus === 'Not Selected') {
                        return (
                          <span className="h-9 px-3.5 rounded-lg bg-error-container/60 text-on-error-container font-caption text-caption font-medium inline-flex items-center gap-1.5">
                            <Icon name="block" className="text-[16px]" />
                            <span>Ineligible for Interview</span>
                          </span>
                        );
                      }
                      if (!isShortlistedFlow) {
                        return (
                          <span className="h-9 px-3.5 rounded-lg bg-amber-50 text-amber-800 border border-amber-200 font-caption text-caption font-medium inline-flex items-center gap-1.5">
                            <Icon name="how_to_reg" className="text-[16px]" />
                            <span>Shortlist Required to Schedule</span>
                          </span>
                        );
                      }
                      return (
                        <Link
                          to={`/interviews?ref=${encodeURIComponent(detail.applicationRef)}`}
                          className="h-9 px-3.5 rounded-lg bg-surface-container-low hover:bg-surface-container text-primary-container font-caption text-caption font-semibold inline-flex items-center gap-1.5 transition-colors"
                        >
                          <Icon name="event_available" className="text-[16px]" />
                          <span>Schedule Interview</span>
                        </Link>
                      );
                    })()}
                  <Button
                    variant="secondary"
                    size="sm"
                    radius="lg"
                    iconLeft="download"
                    loading={downloading}
                    onClick={onDownloadResume}
                  >
                    Resume
                  </Button>
                </div>
              </div>

              {/* Pipeline Stepper & Status Action */}
              <div className="mt-5 p-4 rounded-xl bg-surface-container-low/60 border border-[#E2E8F0] space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="font-label-default text-label-default text-on-surface">Hiring Pipeline Stage</span>
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-container-lowest border border-[#E2E8F0] font-caption text-caption text-on-surface-variant">
                    <Icon name="visibility" className="text-[14px] text-primary-container" />
                    <span>
                      Candidate Portal shows: <strong className="text-on-surface">{candidatePreview}</strong>
                    </span>
                  </span>
                </div>

                {isHrRole ? (
                  <>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {PIPELINE_STAGES.map((stage, idx) => {
                        const isCurrent = detail.hrStatus === stage;
                        const isSelected = nextStatus === stage;
                        const isPassed = activeStageIndex > idx;
                        return (
                          <button
                            key={stage}
                            type="button"
                            onClick={() => setNextStatus(stage)}
                            className={`px-3 py-2 rounded-lg border text-left transition-all cursor-pointer flex items-center justify-between gap-2 ${
                              isSelected
                                ? 'bg-surface-container-lowest border-primary-container ring-2 ring-primary-container/15 text-primary font-semibold'
                                : isCurrent || isPassed
                                  ? 'bg-surface-container-lowest/80 border-[#CBD5E1] text-on-surface'
                                  : 'bg-surface-container-lowest/50 border-[#E2E8F0] text-on-surface-variant hover:bg-surface-container-lowest'
                            }`}
                          >
                            <span className="font-caption text-caption truncate">{stage}</span>
                            {(isCurrent || isPassed) && (
                              <Icon
                                name={isCurrent ? 'radio_button_checked' : 'check_circle'}
                                className="text-[15px] text-primary-container shrink-0"
                              />
                            )}
                          </button>
                        );
                      })}
                    </div>

                    <form onSubmit={handleStatusSubmit} className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end pt-1">
                      <div className="sm:col-span-4">
                        <SelectField
                          id="drawer-status-select"
                          label="Decision status"
                          value={nextStatus}
                          options={statuses}
                          onChange={(e) => setNextStatus(e.target.value)}
                        />
                      </div>
                      <div className="sm:col-span-5 flex flex-col gap-1.5">
                        <label htmlFor="drawer-status-note" className="font-label-default text-label-default text-on-surface">
                          Internal note
                        </label>
                        <input
                          id="drawer-status-note"
                          type="text"
                          placeholder="Decision reason..."
                          value={statusNote}
                          onChange={(e) => setStatusNote(e.target.value)}
                          className="w-full h-[38px] px-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:border-primary-container"
                        />
                      </div>
                      <div className="sm:col-span-3">
                        <Button
                          type="submit"
                          fullWidth
                          size="sm"
                          radius="lg"
                          elevated
                          disabled={!statusChanged}
                          loading={savingStatus}
                          loadingText="Saving..."
                        >
                          Save Status
                        </Button>
                      </div>
                    </form>
                  </>
                ) : (
                  <p className="font-caption text-caption text-on-surface-variant">
                    Interviewer view: status decisions are managed by HR. Use Notes or Interviews to record evaluation feedback.
                  </p>
                )}
              </div>
            </div>

            {/* Tabs */}
            <div className="px-5 sm:px-6 border-b border-[#E2E8F0] bg-surface-container-lowest flex items-center gap-6 overflow-x-auto sticky top-0 z-10">
              {tabs.map((tab) => {
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`h-11 inline-flex items-center gap-1.5 border-b-2 transition-colors whitespace-nowrap cursor-pointer ${
                      isActive
                        ? 'border-primary-container text-primary-container font-body-medium font-semibold'
                        : 'border-transparent text-on-surface-variant hover:text-on-surface font-body-default'
                    }`}
                  >
                    <Icon name={tab.icon} className="text-[17px]" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>

            {/* Tab 1: Profile & Match Score */}
            {activeTab === 'overview' && (
              <div className="divide-y divide-[#E2E8F0]">
                {/* Candidate Intelligence & 85% Benchmark */}
                <div className="p-5 sm:p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3 mb-3.5">
                    <div>
                      <h3 className="font-title-sm text-title-sm text-on-surface">Candidate Intelligence & Match Score</h3>
                      <p className="font-caption text-caption text-on-surface-variant">
                        85% match benchmark • Timeline, career gaps, and activation status parsed from resume
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {isHrRole && (
                        <Button
                          variant="secondary"
                          size="sm"
                          radius="lg"
                          iconLeft="edit"
                          onClick={() => setEditingProfile((v) => !v)}
                        >
                          {editingProfile ? 'Cancel Edit' : 'Correct Parsed Data'}
                        </Button>
                      )}
                      <Button
                        variant="secondary"
                        size="sm"
                        radius="lg"
                        iconLeft="refresh"
                        loading={rescoring}
                        onClick={() => onRescore(detail.applicationRef)}
                      >
                        Rescore
                      </Button>
                    </div>
                  </div>

                  {editingProfile && (
                    <form onSubmit={handleProfileSave} className="mb-4 p-4 rounded-xl bg-surface-container-low/60 border border-[#CBD5E1] space-y-3">
                      <p className="font-label-default text-label-default text-on-surface">HR Corrections to Parsed Profile</p>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Full Name</span>
                          <input
                            type="text"
                            value={profileForm.fullName || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, fullName: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Mobile</span>
                          <input
                            type="text"
                            value={profileForm.mobile || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, mobile: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>PAN (Optional, masked)</span>
                          <input
                            type="text"
                            placeholder="ABCDE1234F"
                            value={profileForm.pan || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, pan: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface uppercase"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Total Exp (Years)</span>
                          <input
                            type="number"
                            step="0.1"
                            value={profileForm.totalExperienceYears ?? ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, totalExperienceYears: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Relevant Exp (Years)</span>
                          <input
                            type="number"
                            step="0.1"
                            value={profileForm.relevantExperienceYears ?? ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, relevantExperienceYears: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Career Gaps Summary</span>
                          <input
                            type="text"
                            value={profileForm.careerGapsSummary || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, careerGapsSummary: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Activation Status</span>
                          <select
                            value={profileForm.activationStatus || 'Active'}
                            onChange={(e) => setProfileForm((p) => ({ ...p, activationStatus: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          >
                            <option value="Active">Active</option>
                            <option value="Inactive">Inactive</option>
                          </select>
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Inactive Since</span>
                          <input
                            type="text"
                            placeholder="e.g. Mar 2025"
                            value={profileForm.inactiveSince || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, inactiveSince: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                        <label className="flex flex-col gap-1 font-caption text-caption text-on-surface-variant">
                          <span>Current Location</span>
                          <input
                            type="text"
                            value={profileForm.currentLocation || ''}
                            onChange={(e) => setProfileForm((p) => ({ ...p, currentLocation: e.target.value }))}
                            className="h-9 px-2.5 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest text-on-surface"
                          />
                        </label>
                      </div>
                      <div className="flex justify-end gap-2">
                        <Button type="submit" size="sm" radius="lg" loading={savingProfile}>
                          Save Corrections & Rescore
                        </Button>
                      </div>
                    </form>
                  )}

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
                    <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]">
                      <span className="font-caption text-caption text-on-surface-variant">Match Score</span>
                      <div className="mt-1">
                        <MatchScoreBadge score={detail.matchScore} showBar />
                      </div>
                      <p className="text-[11px] text-secondary mt-1">
                        {matchDetails.meetsBenchmark ? 'Meets 85% benchmark' : 'Below 85% benchmark'}
                      </p>
                    </div>
                    <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]">
                      <span className="font-caption text-caption text-on-surface-variant">Total / Relevant Exp</span>
                      <p className="font-title-sm text-title-sm text-on-surface mt-0.5">
                        {matchDetails.totalExperienceYears ?? '—'} / {matchDetails.relevantExperienceYears ?? '—'} yrs
                      </p>
                      <p className="text-[11px] text-secondary mt-0.5">{matchDetails.experienceFit || '—'}</p>
                    </div>
                    <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]">
                      <span className="font-caption text-caption text-on-surface-variant">Career Gaps</span>
                      <p className="font-body-medium text-body-medium text-on-surface font-semibold mt-0.5">
                        {matchDetails.careerGapsSummary || 'None detected'}
                      </p>
                    </div>
                    <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]">
                      <span className="font-caption text-caption text-on-surface-variant">Activation Status</span>
                      <div className="mt-1">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                            matchDetails.activationStatus === 'Inactive'
                              ? 'bg-amber-50 text-amber-800 border border-amber-200'
                              : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          }`}
                        >
                          {matchDetails.activationStatus || 'Active'}
                        </span>
                      </div>
                      {matchDetails.inactiveSince && (
                        <p className="text-[11px] text-secondary mt-0.5">Since {matchDetails.inactiveSince}</p>
                      )}
                    </div>
                  </div>

                  {(matchDetails.careerGaps || []).length > 0 && (
                    <div className="mb-4 p-3 rounded-lg bg-amber-50/70 border border-amber-200 font-caption text-caption text-amber-900">
                      <strong>Detected Career Gaps:</strong>{' '}
                      {matchDetails.careerGaps.map((g) => `${g.label} (${g.from} – ${g.to})`).join(' • ')}
                    </div>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <span className="block font-caption text-caption font-semibold text-emerald-700 uppercase tracking-wider mb-1.5">
                        Matched Skills ({(matchDetails.matchedSkills || []).length})
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {(matchDetails.matchedSkills || []).length > 0 ? (
                          matchDetails.matchedSkills.map((s) => (
                            <span key={s} className="px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-caption text-caption">
                              {s}
                            </span>
                          ))
                        ) : (
                          <span className="font-caption text-caption text-on-surface-variant">None detected yet</span>
                        )}
                      </div>
                    </div>
                    <div>
                      <span className="block font-caption text-caption font-semibold text-secondary uppercase tracking-wider mb-1.5">
                        Missing / Unverified Skills ({(matchDetails.missingSkills || []).length})
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {(matchDetails.missingSkills || []).length > 0 ? (
                          matchDetails.missingSkills.map((s) => (
                            <span key={s} className="px-2.5 py-0.5 rounded-full bg-surface-container-low text-on-surface-variant border border-[#E2E8F0] font-caption text-caption">
                              {s}
                            </span>
                          ))
                        ) : (
                          <span className="font-caption text-caption text-emerald-700">All listed skills matched</span>
                        )}
                      </div>
                    </div>
                  </div>

                  {(matchDetails.extractedSkills || []).length > 0 && (
                    <div className="mt-4 pt-3 border-t border-[#E2E8F0]">
                      <span className="block font-caption text-caption font-semibold text-indigo-700 uppercase tracking-wider mb-1.5">
                        All Identified Resume Skills ({matchDetails.extractedSkills.length})
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {matchDetails.extractedSkills.map((s) => (
                          <span
                            key={s}
                            className="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-caption text-caption"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {(matchDetails.aiSummary ||
                    (matchDetails.strengths || []).length > 0 ||
                    (matchDetails.concerns || []).length > 0 ||
                    (matchDetails.interviewQuestions || []).length > 0) && (
                    <div className="mt-4 pt-4 border-t border-[#E2E8F0] space-y-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-caption text-caption font-semibold text-on-surface uppercase tracking-wider">
                          AI Resume-vs-JD Analysis
                        </span>
                        <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-caption text-[11px] font-semibold">
                          {matchDetails.analysisProvider === 'groq'
                            ? `Groq AI${matchDetails.analysisModel ? ` • ${matchDetails.analysisModel}` : ''}`
                            : 'Rule-based'}
                        </span>
                      </div>

                      {matchDetails.aiSummary && (
                        <p className="font-body-medium text-body-medium text-on-surface bg-surface-container-low/60 border border-[#E2E8F0] rounded-lg p-3">
                          {matchDetails.aiSummary}
                        </p>
                      )}

                      {((matchDetails.strengths || []).length > 0 || (matchDetails.concerns || []).length > 0) && (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {(matchDetails.strengths || []).length > 0 && (
                            <div className="p-3 rounded-lg bg-emerald-50/50 border border-emerald-200/80">
                              <span className="block font-caption text-caption font-semibold text-emerald-800 uppercase tracking-wider mb-1.5">
                                Key Strengths
                              </span>
                              <ul className="list-disc list-inside space-y-1 font-caption text-caption text-emerald-950">
                                {matchDetails.strengths.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {(matchDetails.concerns || []).length > 0 && (
                            <div className="p-3 rounded-lg bg-amber-50/50 border border-amber-200/80">
                              <span className="block font-caption text-caption font-semibold text-amber-800 uppercase tracking-wider mb-1.5">
                                Gaps / Risks to Probe
                              </span>
                              <ul className="list-disc list-inside space-y-1 font-caption text-caption text-amber-950">
                                {matchDetails.concerns.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}

                      {(matchDetails.interviewQuestions || []).length > 0 && (
                        <div className="p-3 rounded-lg bg-surface-container-low/60 border border-[#E2E8F0]">
                          <span className="block font-caption text-caption font-semibold text-secondary uppercase tracking-wider mb-1.5">
                            Suggested Screening Questions
                          </span>
                          <ol className="list-decimal list-inside space-y-1 font-caption text-caption text-on-surface">
                            {matchDetails.interviewQuestions.map((q) => (
                              <li key={q}>{q}</li>
                            ))}
                          </ol>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Golden Record & Resume History */}
                <div className="p-5 sm:p-6">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="font-title-sm text-title-sm text-on-surface">Golden Record & Resume Versions</h3>
                    <span className="font-mono text-[11px] text-primary">
                      {golden.id || detail.goldenCandidateId} • {(golden.applicationRefs || [detail.applicationRef]).length} application(s)
                    </span>
                  </div>
                  <div className="space-y-2">
                    {(golden.resumeHistory || []).map((rh, idx) => (
                      <div
                        key={`${rh.applicationRef}-${idx}`}
                        className="p-2.5 rounded-lg bg-surface-container-low/50 border border-[#E2E8F0] flex items-center justify-between gap-2 font-caption text-caption"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <Icon name="description" className="text-[16px] text-primary-container shrink-0" />
                          <span className="font-medium text-on-surface truncate">{rh.resumeName}</span>
                          {idx === 0 && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-semibold">
                              Latest
                            </span>
                          )}
                        </div>
                        <span className="text-secondary shrink-0">
                          {rh.jobId} • {formatDateTime(rh.uploadedAt)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Contact Info */}
                <div className="p-5 sm:p-6">
                  <h3 className="font-title-sm text-title-sm text-on-surface mb-3.5">Contact & Submission Metadata</h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <InfoCell
                      icon="mail"
                      label="Email"
                      value={detail.candidate?.email}
                      href={detail.candidate?.email ? `mailto:${detail.candidate.email}` : undefined}
                    />
                    <InfoCell icon="call" label="Mobile" value={detail.candidate?.mobile} />
                    <InfoCell icon="location_on" label="Location" value={detail.answers?.currentLocation || detail.jobLocation} />
                    <InfoCell icon="schedule" label="Applied On" value={formatDateTime(detail.appliedAt)} />
                  </div>
                </div>

                {/* Screening Answers */}
                <div className="p-5 sm:p-6">
                  <h3 className="font-title-sm text-title-sm text-on-surface mb-3.5">Screening Questionnaire</h3>
                  {answerEntries.length > 0 ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                      {answerEntries.map(([key, value]) => (
                        <div key={key} className="p-3 rounded-lg bg-surface-container-low/40 border border-[#E2E8F0]">
                          <span className="block font-caption text-caption text-on-surface-variant uppercase tracking-wider">
                            {ANSWER_LABELS[key] || key}
                          </span>
                          <span className="block font-body-medium text-body-medium text-on-surface mt-1 whitespace-pre-wrap">
                            {value || 'Not provided'}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="font-body-default text-body-default text-on-surface-variant">No screening answers submitted.</p>
                  )}
                </div>
              </div>
            )}

            {/* Tab 2: Resume Viewer */}
            {activeTab === 'resume' && (
              <div className="p-5 sm:p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-lg bg-surface-container text-primary flex items-center justify-center font-badge text-badge font-bold shrink-0">
                      {isPdf ? 'PDF' : 'DOCX'}
                    </div>
                    <div className="min-w-0">
                      <p className="font-title-sm text-title-sm text-on-surface truncate">{detail.resumeName || 'Candidate Resume'}</p>
                      <p className="font-caption text-caption text-on-surface-variant">Private candidate document</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {isPdf && (
                      <Button variant="secondary" size="sm" radius="lg" iconLeft="fullscreen" onClick={onOpenFullPreview}>
                        Full Screen
                      </Button>
                    )}
                    <Button variant="primary" size="sm" radius="lg" iconLeft="download" loading={downloading} onClick={onDownloadResume}>
                      Download
                    </Button>
                  </div>
                </div>

                {!isPdf ? (
                  <div className="p-8 rounded-xl border border-dashed border-[#CBD5E1] bg-surface-container-low/40 text-center">
                    <Icon name="description" className="text-[36px] text-secondary mb-2" />
                    <p className="font-title-sm text-title-sm text-on-surface">DOCX Attachment</p>
                    <p className="font-body-default text-body-default text-on-surface-variant mt-1">
                      Download the DOCX file above to view it locally.
                    </p>
                  </div>
                ) : inlineResumeLoading ? (
                  <div className="h-[480px] rounded-xl border border-[#E2E8F0] bg-[#F5F6F8] flex items-center justify-center gap-2 text-on-surface-variant">
                    <Icon name="progress_activity" className="animate-spin text-[22px] text-primary-container" />
                    <span>Loading PDF preview...</span>
                  </div>
                ) : inlineResumeUrl ? (
                  <iframe
                    title={detail.resumeName || 'Candidate Resume'}
                    src={inlineResumeUrl}
                    className="w-full h-[560px] rounded-xl border border-[#E2E8F0] bg-[#F5F6F8]"
                  />
                ) : (
                  <div className="h-[280px] rounded-xl border border-[#E2E8F0] bg-[#F5F6F8] flex flex-col items-center justify-center gap-3 text-on-surface-variant">
                    <span>Could not load inline PDF preview.</span>
                    <Button variant="secondary" size="sm" radius="lg" onClick={() => onLoadInlineResume(detail.applicationRef)}>
                      Retry Preview
                    </Button>
                  </div>
                )}
              </div>
            )}

            {/* Tab 3: Notes, Interviews & Timeline */}
            {activeTab === 'notes' && (
              <div className="p-5 sm:p-6 space-y-6">
                {(detail.interviews || []).length > 0 && (
                  <div>
                    <h3 className="font-title-sm text-title-sm text-on-surface mb-2.5">Interview History</h3>
                    <div className="space-y-2">
                      {detail.interviews.map((iv) => (
                        <div key={iv.id} className="p-3 rounded-lg bg-surface-container-low/50 border border-[#E2E8F0] space-y-1">
                          <div className="flex items-center justify-between gap-3">
                            <p className="font-body-medium text-body-medium text-on-surface font-semibold">
                              {iv.round} • {iv.date} at {iv.time}
                            </p>
                            <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge">
                              {iv.status}
                            </span>
                          </div>
                          <p className="font-caption text-caption text-on-surface-variant">
                            {iv.platform} • Interviewer: {iv.interviewerName}
                          </p>
                          {iv.notTakenReason && (
                            <p className="font-caption text-caption text-error">
                              <strong>Not Taken Reason:</strong> {iv.notTakenReason}
                            </p>
                          )}
                          {iv.scorecard && (
                            <p className="font-caption text-caption text-on-surface">
                              <strong>Scorecard:</strong> {iv.scorecard.rating}/5 • {iv.scorecard.recommendation}
                              {iv.scorecard.feedback ? ` — ${iv.scorecard.feedback}` : ''}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div>
                  <h3 className="font-title-sm text-title-sm text-on-surface mb-3">Internal HR Notes</h3>
                  <form onSubmit={handleNoteSubmit} className="space-y-2.5 mb-4">
                    <input
                      type="text"
                      aria-label="Reviewer name"
                      placeholder="Your name"
                      value={noteAuthor}
                      onChange={(e) => setNoteAuthor(e.target.value)}
                      className="w-full h-[36px] px-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
                    />
                    <textarea
                      rows={3}
                      aria-label="Internal review note"
                      placeholder="Add screening impressions, compensation notes, or panel comments..."
                      value={noteText}
                      onChange={(e) => setNoteText(e.target.value)}
                      className="w-full p-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface"
                    />
                    <Button
                      type="submit"
                      size="sm"
                      radius="lg"
                      iconLeft="add_comment"
                      disabled={!noteText.trim()}
                      loading={savingNote}
                    >
                      Save Internal Note
                    </Button>
                  </form>

                  <div className="space-y-2.5">
                    {(detail.notes || []).length === 0 ? (
                      <p className="font-caption text-caption text-on-surface-variant">No internal notes yet.</p>
                    ) : (
                      detail.notes.map((n) => (
                        <div key={n.id} className="p-3 rounded-lg bg-surface-container-low/50 border border-[#E2E8F0]">
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="font-label-default text-label-default text-on-surface">{n.author}</span>
                            <span className="font-caption text-caption text-secondary">{formatDateTime(n.createdAt)}</span>
                          </div>
                          <p className="font-body-default text-body-default text-on-surface-variant whitespace-pre-wrap">{n.text}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <div>
                  <h3 className="font-title-sm text-title-sm text-on-surface mb-3">Status Activity</h3>
                  <ol className="space-y-3 border-l-2 border-surface-container-high pl-4 ml-1.5">
                    {(detail.statusHistory || []).map((entry, idx) => (
                      <li key={`${entry.changedAt}-${idx}`} className="relative">
                        <span className="w-2.5 h-2.5 rounded-full bg-primary-container absolute -left-[21px] top-1.5 ring-4 ring-surface-container-lowest" />
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <StatusBadge status={entry.hrStatus} />
                          <span className="font-caption text-caption text-secondary">
                            {entry.changedBy ? `${entry.changedBy} • ` : ''}
                            {formatDateTime(entry.changedAt)}
                          </span>
                        </div>
                        {entry.note && <p className="font-caption text-caption text-on-surface-variant mt-1">{entry.note}</p>}
                      </li>
                    ))}
                  </ol>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
