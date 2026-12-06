/** Small uppercase label above card titles ("Candidate Portal Registration"). */
export default function CardTag({ children }) {
  return (
    <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-surface-container-high text-primary font-caption text-caption uppercase tracking-wider mb-2">
      {children}
    </div>
  );
}
