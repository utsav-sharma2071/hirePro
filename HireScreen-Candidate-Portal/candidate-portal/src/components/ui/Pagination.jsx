import Icon from './Icon.jsx';

function pageItems(current, total) {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
  const items = [1];
  const start = Math.max(2, current - 1);
  const end = Math.min(total - 1, current + 1);
  if (start > 2) items.push('…');
  for (let p = start; p <= end; p += 1) items.push(p);
  if (end < total - 1) items.push('…');
  items.push(total);
  return items;
}

export default function Pagination({ page, pageSize, total, onPageChange }) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  return (
    <div className="mt-8 flex flex-col sm:flex-row items-center justify-between gap-4 py-2">
      <div className="font-caption text-caption text-on-surface-variant">
        Showing <span className="font-body-medium text-body-medium text-on-surface">{from}-{to}</span> of{' '}
        <span className="font-body-medium text-body-medium text-on-surface">{total}</span> open positions
      </div>
      <nav aria-label="Pagination" className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="h-9 px-3 rounded-lg bg-surface-container-lowest text-on-surface-variant hover:text-on-surface font-body-medium text-body-medium flex items-center gap-1 shadow-sm transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Icon name="chevron_left" className="text-[16px]" />
          Previous
        </button>

        {pageItems(page, totalPages).map((item, index) =>
          item === '…' ? (
            <span key={`gap-${index}`} className="w-6 text-center text-on-surface-variant">
              …
            </span>
          ) : (
            <button
              key={item}
              type="button"
              aria-current={item === page ? 'page' : undefined}
              onClick={() => onPageChange(item)}
              className={
                item === page
                  ? 'w-9 h-9 rounded-lg bg-primary-container text-on-primary font-body-medium text-body-medium flex items-center justify-center shadow-sm cursor-pointer'
                  : 'w-9 h-9 rounded-lg bg-surface-container-lowest hover:bg-surface-container text-on-surface font-body-medium text-body-medium flex items-center justify-center shadow-sm transition-colors cursor-pointer'
              }
            >
              {item}
            </button>
          )
        )}

        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="h-9 px-3 rounded-lg bg-surface-container-lowest text-on-surface hover:text-primary-container font-body-medium text-body-medium flex items-center gap-1 shadow-sm transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Next
          <Icon name="chevron_right" className="text-[16px]" />
        </button>
      </nav>
    </div>
  );
}
