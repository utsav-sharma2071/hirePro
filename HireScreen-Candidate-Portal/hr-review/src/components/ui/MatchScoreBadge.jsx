export default function MatchScoreBadge({ score, showBar = false, showBenchmarkTag = false }) {
  const num = Number.isFinite(Number(score)) ? Math.max(0, Math.min(100, Math.round(Number(score)))) : null;
  if (num === null) {
    return <span className="font-caption text-caption text-outline">—</span>;
  }

  let tone = 'bg-amber-50 text-amber-800 border-amber-200';
  let barColor = 'bg-amber-500';
  if (num >= 85) {
    tone = 'bg-emerald-50 text-emerald-700 border-emerald-200';
    barColor = 'bg-emerald-600';
  } else if (num >= 65) {
    tone = 'bg-primary-fixed text-on-primary-fixed-variant border-primary-fixed-dim';
    barColor = 'bg-primary-container';
  }

  return (
    <div className="inline-flex items-center gap-2 flex-wrap">
      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full border font-badge text-badge font-semibold ${tone}`}>
        {num}%
      </span>
      {showBenchmarkTag && num >= 85 && (
        <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
          85%+ Benchmark
        </span>
      )}
      {showBar && (
        <div className="w-16 h-1.5 rounded-full bg-surface-container overflow-hidden hidden sm:block">
          <div className={`h-full rounded-full ${barColor}`} style={{ width: `${num}%` }} />
        </div>
      )}
    </div>
  );
}
