/** Placeholder rows shown while jobs load. */
export default function JobCardSkeleton() {
  return (
    <div
      className="bg-surface-container-lowest p-4 rounded-lg shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 animate-pulse"
      aria-hidden="true"
    >
      <div className="flex flex-col gap-2 flex-1">
        <div className="h-5 w-2/3 max-w-xs rounded-lg bg-surface-container" />
        <div className="h-4 w-1/2 max-w-sm rounded-lg bg-surface-container-low" />
        <div className="flex gap-1.5 mt-1">
          <div className="h-5 w-14 rounded-lg bg-surface-container-low" />
          <div className="h-5 w-20 rounded-lg bg-surface-container-low" />
          <div className="h-5 w-16 rounded-lg bg-surface-container-low" />
        </div>
      </div>
      <div className="h-9 w-20 rounded-lg bg-surface-container" />
    </div>
  );
}
