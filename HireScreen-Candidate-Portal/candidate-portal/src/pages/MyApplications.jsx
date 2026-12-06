import { useEffect, useState } from 'react';
import * as api from '../api/index.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import ApplicationsTable from '../components/applications/ApplicationsTable.jsx';
import EmptyApplications from '../components/applications/EmptyApplications.jsx';
import StatusLifecycleReference from '../components/applications/StatusLifecycleReference.jsx';

function TableSkeleton() {
  return (
    <div className="bg-surface-container-lowest rounded-lg shadow-sm overflow-hidden mb-8 animate-pulse" aria-hidden="true">
      <div className="h-11 bg-surface-container-low" />
      {Array.from({ length: 4 }, (_, i) => (
        <div key={i} className="py-4 px-5 flex items-center gap-6 border-t border-surface-container-high">
          <div className="flex-1 space-y-2">
            <div className="h-4 w-1/2 max-w-xs rounded bg-surface-container" />
            <div className="h-3 w-24 rounded bg-surface-container-low" />
          </div>
          <div className="h-6 w-24 rounded bg-surface-container hidden sm:block" />
        </div>
      ))}
    </div>
  );
}

export default function MyApplications() {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;

    function load(silent) {
      if (!silent) {
        setLoading(true);
        setError('');
      }
      api
        .getMyApplications()
        .then((result) => {
          if (cancelled) return;
          setApplications(result.applications);
          setError('');
          setLoading(false);
        })
        .catch((err) => {
          if (cancelled || silent) return; // a failed background refresh keeps what is on screen
          setError(err.message || 'We could not load your applications right now. Please try again.');
          setLoading(false);
        });
    }

    load(false);

    // "Updates are reflected here in real time": refresh quietly when the candidate returns to this tab.
    const onVisible = () => {
      if (document.visibilityState === 'visible') load(true);
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [reloadKey]);

  const count = applications.length;

  return (
    <div className="flex flex-col w-full">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="font-caption text-caption text-secondary uppercase tracking-wider font-semibold">Candidate Portal</span>
            <span className="text-outline-variant">•</span>
            <span className="font-caption text-caption text-on-surface-variant">Live Tracking</span>
          </div>
          <h1 className="font-display text-display text-on-surface tracking-tight">My Applications</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Track the status of your submitted job applications. Updates are reflected here in real time.
          </p>
        </div>

        {!loading && !error && count > 0 && (
          <div className="flex items-center gap-3 self-start sm:self-auto">
            <div className="bg-surface-container px-3 py-1.5 rounded-lg flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-primary-container animate-pulse" />
              <span className="font-label-default text-label-default text-on-surface">
                <strong className="font-semibold text-primary">{count}</strong> Active {count === 1 ? 'Inquiry' : 'Inquiries'}
              </span>
            </div>
          </div>
        )}
      </div>

      {loading && <TableSkeleton />}

      {!loading && error && (
        <div className="bg-surface-container-lowest rounded-lg shadow-sm p-4 mb-8 flex flex-col gap-3">
          <Alert variant="error">{error}</Alert>
          <div>
            <Button variant="secondary" size="sm" radius="lg" onClick={() => setReloadKey((k) => k + 1)}>
              Try again
            </Button>
          </div>
        </div>
      )}

      {!loading && !error && count === 0 && <EmptyApplications />}
      {!loading && !error && count > 0 && <ApplicationsTable applications={applications} />}

      <StatusLifecycleReference />
    </div>
  );
}
