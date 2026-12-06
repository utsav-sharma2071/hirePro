import { useCallback, useEffect, useState } from 'react';
import * as hrApi from '../api/hrApi.js';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import { HR_STATUSES } from '../utils/statuses.js';
import { formatDateTime } from '../utils/formatters.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import StatusBadge from '../components/ui/StatusBadge.jsx';

function ConnectionRow({ title, ok, detail, badge }) {
  return (
    <div className="flex items-start justify-between gap-4 py-3.5 border-b border-[#E2E8F0] last:border-b-0">
      <div className="flex items-start gap-3">
        <span className={`w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${ok ? 'bg-emerald-600' : 'bg-amber-500'}`} />
        <div>
          <p className="font-body-medium text-body-medium text-on-surface font-semibold">{title}</p>
          <p className="font-caption text-caption text-on-surface-variant mt-0.5">{detail}</p>
        </div>
      </div>
      <span
        className={`px-2.5 py-0.5 rounded text-badge font-badge whitespace-nowrap ${
          ok ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'
        }`}
      >
        {badge}
      </span>
    </div>
  );
}

export default function PortalSync() {
  const { adminKey } = useHrAuth();
  const [health, setHealth] = useState(null);
  const [emailLog, setEmailLog] = useState([]);
  const [emailQueue, setEmailQueue] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [queueBusy, setQueueBusy] = useState(false);
  const [syncReport, setSyncReport] = useState(null);
  const [error, setError] = useState('');

  const loadHealth = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [res, logRes] = await Promise.all([
        hrApi.getIntegrationHealth(adminKey),
        hrApi.getEmailLog(adminKey, 25).catch(() => ({ items: [] })),
      ]);
      setHealth(res);
      setEmailLog(logRes.items || []);
      setEmailQueue(logRes.queue || null);
    } catch (err) {
      setError(err.message || 'Could not inspect portal integration status.');
    } finally {
      setLoading(false);
    }
  }, [adminKey]);

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  async function handleSyncNow() {
    setSyncing(true);
    setError('');
    setSyncReport(null);
    try {
      const res = await hrApi.syncCandidatePortal(adminKey);
      setSyncReport(res);
      await loadHealth();
    } catch (err) {
      setError(err.message || 'Sync request failed.');
    } finally {
      setSyncing(false);
    }
  }

  return (
    <div className="flex flex-col w-full gap-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div className="max-w-2xl">
          <div className="flex items-center gap-2 mb-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-container text-on-surface-variant font-caption text-caption uppercase tracking-wider">
              <span className="w-1.5 h-1.5 rounded-full bg-primary-container" />
              HR Operations • Candidate Portal Bridge
            </span>
          </div>
          <h1 className="font-display text-display text-on-surface tracking-tight">Portal Sync & Lifecycle</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Monitor the signed connection between the HR Portal and Candidate Portal and trigger immediate synchronization.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 self-start md:self-auto">
          <a
            href={health?.candidatePortalUrl || hrApi.CANDIDATE_PORTAL_URL}
            target="_blank"
            rel="noreferrer"
            className="h-[38px] px-4 rounded-lg bg-surface-container-lowest shadow-[inset_0_0_0_1px_#D1D5DB] hover:bg-surface-container-low text-on-surface font-body-medium text-body-medium inline-flex items-center gap-2 transition-colors"
          >
            <span>Open Candidate Portal</span>
            <Icon name="open_in_new" className="text-[17px]" />
          </a>
          <Button radius="lg" elevated iconLeft="sync" loading={syncing} loadingText="Syncing..." onClick={handleSyncNow}>
            Sync to Candidate Portal Now
          </Button>
        </div>
      </div>

      {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}

      {syncReport && (
        <Alert
          variant={syncReport.configured && syncReport.synced ? 'success' : 'info'}
          onDismiss={() => setSyncReport(null)}
        >
          {!syncReport.configured ? (
            syncReport.message
          ) : syncReport.synced ? (
            <span>
              Synced at {formatDateTime(syncReport.syncedAt)} — Jobs: {syncReport.jobs?.created ?? 0} created,{' '}
              {syncReport.jobs?.updated ?? 0} updated, {syncReport.jobs?.open_total ?? 0} open. Statuses:{' '}
              {syncReport.statuses?.applied ?? 0} updated on Candidate Portal.
            </span>
          ) : (
            syncReport.error || 'Sync completed with warnings.'
          )}
        </Alert>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Integration Status Card */}
        <section className="lg:col-span-7 bg-surface-container-lowest rounded-xl shadow-sm border border-[#E2E8F0] p-5 sm:p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-headline-md text-headline-md text-on-surface">Integration Health</h2>
              <p className="font-caption text-caption text-on-surface-variant">
                HMAC-SHA256 signed API boundary between HR and Candidate Portal
              </p>
            </div>
            <Button variant="secondary" size="sm" radius="lg" iconLeft="refresh" loading={loading} onClick={loadHealth}>
              Check
            </Button>
          </div>

          <ConnectionRow
            title="HR Operations API"
            ok={Boolean(health?.hrApiReachable)}
            detail={`Serving ${health?.summary?.jobsOpen ?? '—'} open requisitions, ${health?.summary?.applicationsTotal ?? '—'} applications, ${health?.summary?.candidatesGoldenTotal ?? '—'} Golden Records (${health?.summary?.pendingMerges ?? 0} pending merges)`}
            badge={health?.hrApiReachable ? 'Connected' : 'Checking'}
          />
          <ConnectionRow
            title="Candidate Backend Health"
            ok={Boolean(health?.candidateBackendReachable)}
            detail={
              health?.candidateBackendUrl
                ? `Configured at ${health.candidateBackendUrl}`
                : 'CANDIDATE_BACKEND_URL not configured in hr-simulator/.env'
            }
            badge={health?.candidateBackendReachable ? 'Online' : 'Offline / Unset'}
          />
          <ConnectionRow
            title="Instant Push-Sync Bridge"
            ok={Boolean(health?.candidateSyncConfigured)}
            detail={
              health?.candidateSyncConfigured
                ? 'HR Portal updates can immediately trigger /jobs/sync and /admin/sync-statuses.'
                : 'Optional: set CANDIDATE_BACKEND_URL and SYNC_ADMIN_KEY in hr-simulator/.env for one-click sync.'
            }
            badge={health?.candidateSyncConfigured ? 'Enabled' : 'Polling Only'}
          />
        </section>

        {/* Quick Architecture Summary */}
        <section className="lg:col-span-5 bg-surface-container-lowest rounded-xl shadow-sm border border-[#E2E8F0] p-5 sm:p-6 flex flex-col justify-between">
          <div>
            <h2 className="font-headline-md text-headline-md text-on-surface mb-2">Security & Privacy Boundary</h2>
            <p className="font-body-default text-body-default text-on-surface-variant leading-relaxed">
              The Candidate Portal never queries HR storage directly. Only candidate-safe requisition fields and mapped
              application statuses cross the signed <code className="font-mono text-primary">/integration/*</code> boundary.
            </p>
          </div>

          <div className="mt-5 p-4 rounded-lg bg-surface-container-low space-y-2 font-caption text-caption text-on-surface-variant">
            <div className="flex items-center gap-2 text-on-surface font-medium">
              <Icon name="lock" className="text-[16px] text-primary-container" />
              <span>Always kept private inside HR Portal:</span>
            </div>
            <ul className="list-disc list-inside space-y-1 pl-1">
              <li>Internal HR reviewer notes and status change comments</li>
              <li>Candidate resumes, mobile numbers, and screening CTC/notice answers</li>
              <li>Applicant counts per requisition and draft/on-hold internal states</li>
            </ul>
          </div>
        </section>
      </div>

      {/* Email & Candidate Notification Delivery Log */}
      <section className="bg-surface-container-lowest rounded-xl shadow-sm border border-[#E2E8F0] p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="font-headline-md text-headline-md text-on-surface">Candidate Notification & Audit Log</h2>
            <p className="font-caption text-caption text-on-surface-variant">
              Tracks status updates, rejections, and interview invite emails processed by the delivery queue.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {emailQueue && (
              <>
                <span className="px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 font-badge text-badge font-semibold">
                  Queued: {emailQueue.pending ?? 0}
                </span>
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-badge text-badge font-semibold">
                  Sent: {emailQueue.sent ?? 0}
                </span>
                {(emailQueue.dead ?? 0) > 0 && (
                  <span className="px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container font-badge text-badge font-semibold">
                    Dead Letter: {emailQueue.dead}
                  </span>
                )}
                {(emailQueue.pending ?? 0) > 0 && (
                  <Button
                    variant="secondary"
                    size="sm"
                    radius="lg"
                    loading={queueBusy}
                    onClick={async () => {
                      setQueueBusy(true);
                      try {
                        await hrApi.drainEmailQueue(adminKey);
                        await loadHealth();
                      } finally {
                        setQueueBusy(false);
                      }
                    }}
                  >
                    Flush Queue
                  </Button>
                )}
                {(emailQueue.dead ?? 0) > 0 && (
                  <Button
                    variant="secondary"
                    size="sm"
                    radius="lg"
                    loading={queueBusy}
                    onClick={async () => {
                      setQueueBusy(true);
                      try {
                        await hrApi.retryDeadEmailQueue(adminKey);
                        await loadHealth();
                      } finally {
                        setQueueBusy(false);
                      }
                    }}
                  >
                    Retry Dead
                  </Button>
                )}
              </>
            )}
            <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-primary font-badge text-badge font-semibold">
              {emailLog.length} recent events
            </span>
          </div>
        </div>

        {emailLog.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E2E8F0] font-caption text-caption text-on-surface-variant uppercase tracking-wider">
                  <th className="py-2 pr-3 font-semibold">Timestamp</th>
                  <th className="py-2 px-3 font-semibold">Event / Template</th>
                  <th className="py-2 px-3 font-semibold">Candidate / Target</th>
                  <th className="py-2 px-3 font-semibold">Ref</th>
                  <th className="py-2 pl-3 font-semibold text-right">Delivery</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] font-caption text-caption">
                {emailLog.map((entry) => (
                  <tr key={entry.id} className="hover:bg-surface-container-low/50">
                    <td className="py-2.5 pr-3 text-on-surface-variant whitespace-nowrap">
                      {formatDateTime(entry.createdAt)}
                    </td>
                    <td className="py-2.5 px-3 text-on-surface font-medium">
                      {entry.subject || entry.kind}
                    </td>
                    <td className="py-2.5 px-3 text-on-surface-variant">{entry.to || '—'}</td>
                    <td className="py-2.5 px-3 font-mono text-primary">{entry.applicationRef || entry.ref || '—'}</td>
                    <td className="py-2.5 pl-3 text-right whitespace-nowrap">
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-badge text-badge font-semibold">
                        {entry.status || 'logged'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="py-8 text-center font-caption text-caption text-on-surface-variant">
            No status or interview notification events recorded yet. Change a candidate status or schedule an interview to populate this log.
          </div>
        )}
      </section>

      {/* HR-to-Candidate Status Mapping Reference (mirrors StatusLifecycleReference.jsx) */}
      <section className="bg-surface-container-low rounded-xl p-5 sm:p-6 border border-[#E2E8F0]">
        <div className="flex items-center gap-2 mb-4">
          <Icon name="sync_alt" className="text-primary-container text-[20px]" />
          <span className="font-title-sm text-title-sm text-on-surface">
            HR-to-Candidate Status Mapping Reference
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {HR_STATUSES.map((item) => (
            <div
              key={item.label}
              className="bg-surface-container-lowest rounded-xl p-4 border border-[#E2E8F0] flex flex-col gap-2 shadow-sm"
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <StatusBadge status={item.label} />
                <Icon name="arrow_forward" className="text-[16px] text-outline" />
                <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-on-surface font-badge text-badge">
                  {item.candidateLabel}
                </span>
              </div>
              <p className="font-caption text-caption text-on-surface-variant">{item.description}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
