export default function AuthLayout({ children, year = 2026 }) {
  return (
    <div className="min-h-screen flex items-center justify-center p-4 sm:p-6">
      <main className="w-full max-w-md">
        <div className="flex flex-col w-full">
          {children}
          <div className="flex flex-wrap items-center justify-between gap-x-space-md gap-y-1 mt-space-md px-1 text-on-surface-variant font-caption text-caption">
            <span>© {year} HireScreen HR Portal.</span>
            <span className="inline-flex items-center gap-1.5 text-emerald-700 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
              Private HR workspace
            </span>
          </div>
        </div>
      </main>
    </div>
  );
}
