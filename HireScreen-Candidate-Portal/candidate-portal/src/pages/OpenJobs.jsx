import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import * as api from '../api/index.js';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import Icon from '../components/ui/Icon.jsx';
import Pagination from '../components/ui/Pagination.jsx';
import JobCard from '../components/jobs/JobCard.jsx';
import JobCardSkeleton from '../components/jobs/JobCardSkeleton.jsx';
import JobFilters from '../components/jobs/JobFilters.jsx';

const PAGE_SIZE = 9;

export default function OpenJobs() {
  // Filters and page live in the URL so "Back to Open Jobs" keeps the candidate's place.
  const [params, setParams] = useSearchParams();
  const q = params.get('q') || '';
  const location = params.get('location') || '';
  const experience = params.get('experience') || '';
  const department = params.get('department') || '';
  const page = Math.max(1, parseInt(params.get('page') || '1', 10) || 1);

  const [searchText, setSearchText] = useState(q);
  const [data, setData] = useState({ jobs: [], total: 0 });
  const [stats, setStats] = useState(null);
  const [filterOptions, setFilterOptions] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const updateParams = useCallback(
    (changes, { replace = true } = {}) => {
      const next = new URLSearchParams(params);
      Object.entries(changes).forEach(([key, value]) => {
        if (value) next.set(key, value);
        else next.delete(key);
      });
      setParams(next, { replace });
    },
    [params, setParams]
  );

  // Search box is debounced so we do not call the API on every keystroke.
  useEffect(() => {
    const trimmed = searchText.trim();
    if (trimmed === q) return undefined;
    const timer = setTimeout(() => updateParams({ q: trimmed, page: '' }), 300);
    return () => clearTimeout(timer);
  }, [searchText, q, updateParams]);

  // Dropdown choices, popular tags and the "active roles" count come from the API once, when the page opens.
  useEffect(() => {
    let cancelled = false;
    api
      .getJobFilters()
      .then((result) => {
        if (cancelled) return;
        setFilterOptions(result);
        if (result.stats) setStats(result.stats);
      })
      .catch(() => {
        /* the job list still works without the dropdown choices */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    api
      .listJobs({ search: q, location, experience, department, page, pageSize: PAGE_SIZE })
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'We could not load open jobs right now. Please try again.');
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, location, experience, department, page, reloadKey]);

  // If the URL asks for a page that no longer exists (e.g. after filtering), go to the last one.
  const totalPages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  useEffect(() => {
    if (!loading && !error && data.total > 0 && page > totalPages) {
      updateParams({ page: totalPages > 1 ? String(totalPages) : '' });
    }
  }, [loading, error, data.total, page, totalPages, updateParams]);

  function handleFilterChange(name, value) {
    updateParams({ [name]: value, page: '' });
  }

  function handleTagClick(tag) {
    setSearchText(tag);
    updateParams({ q: tag, page: '' });
  }

  function handleClear() {
    setSearchText('');
    setParams(new URLSearchParams(), { replace: true });
  }

  function handlePageChange(nextPage) {
    updateParams({ page: nextPage > 1 ? String(nextPage) : '' }, { replace: false });
    window.scrollTo({ top: 0 });
  }

  const hasFilters = Boolean(q || location || experience || department);

  return (
    <div className="flex flex-col w-full">
      <div className="mb-8 flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div className="max-w-2xl">
          <div className="flex items-center gap-2 mb-2">
            <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-lg bg-surface-container text-on-surface-variant font-caption text-caption uppercase tracking-wider">
              <span className="w-1.5 h-1.5 rounded-full bg-primary-container" />
              Recruitment Portal • India Operations
            </span>
          </div>
          <h1 className="font-display text-display text-on-surface tracking-tight">Open Jobs</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Explore current career opportunities across our engineering, product, and operations teams in India.
          </p>
        </div>

        <div className="flex items-center gap-4 bg-surface-container-lowest p-3 rounded-lg shadow-sm self-start md:self-auto">
          <div className="flex items-center gap-3 pr-4">
            <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center text-primary-container">
              <Icon name="hub" className="text-[20px]" />
            </div>
            <div>
              <div className="font-title-sm text-title-sm text-on-surface">{stats ? `${stats.activeRoles} Roles` : '— Roles'}</div>
              <div className="font-caption text-caption text-on-surface-variant">Active Openings</div>
            </div>
          </div>
          {stats?.avgFirstResponse && (
            <>
              <div className="w-px h-8 bg-surface-variant" />
              <div className="flex items-center gap-3 pl-2">
                <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center text-primary-container">
                  <Icon name="schedule" className="text-[20px]" />
                </div>
                <div>
                  <div className="font-title-sm text-title-sm text-on-surface">{stats.avgFirstResponse}</div>
                  <div className="font-caption text-caption text-on-surface-variant">Avg. First Response</div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      <JobFilters
        search={searchText}
        location={location}
        experience={experience}
        department={department}
        options={filterOptions || undefined}
        onSearchChange={setSearchText}
        onFilterChange={handleFilterChange}
        onClear={handleClear}
        onTagClick={handleTagClick}
      />

      <div className="flex flex-col gap-3" aria-busy={loading}>
        {loading &&
          Array.from({ length: 3 }, (_, i) => <JobCardSkeleton key={i} />)}

        {!loading && error && (
          <div className="bg-surface-container-lowest p-4 rounded-lg shadow-sm flex flex-col gap-3">
            <Alert variant="error">{error}</Alert>
            <div>
              <Button variant="secondary" size="sm" radius="lg" onClick={() => setReloadKey((k) => k + 1)}>
                Try again
              </Button>
            </div>
          </div>
        )}

        {!loading && !error && data.jobs.length === 0 && (
          <div className="bg-surface-container-lowest p-6 rounded-lg shadow-sm text-center">
            <h2 className="font-headline-md text-headline-md text-on-surface">No jobs found</h2>
            <p className="font-body-default text-body-default text-on-surface-variant mt-1">
              {hasFilters ? 'No open positions match your search or filters.' : 'There are no open positions right now.'}
            </p>
            {hasFilters && (
              <button
                type="button"
                onClick={handleClear}
                className="mt-3 font-label-default text-label-default text-primary-container hover:underline cursor-pointer"
              >
                Clear filters
              </button>
            )}
          </div>
        )}

        {!loading && !error && data.jobs.map((job) => <JobCard key={job.id} job={job} />)}
      </div>

      {!loading && !error && data.total > 0 && (
        <Pagination page={Math.min(page, totalPages)} pageSize={PAGE_SIZE} total={data.total} onPageChange={handlePageChange} />
      )}
    </div>
  );
}
