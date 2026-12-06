import { Link } from 'react-router-dom';

/** Centred card page used by sign-in, sign-up and verify-email. */
export default function AuthLayout({ children, year = 2025, showFooter = true }) {
  return (
    <div className="min-h-screen flex items-center justify-center p-4 sm:p-6">
      <main className="w-full max-w-md">
        <div className="flex flex-col w-full">
          {children}
          {showFooter && (
            <div className="flex flex-wrap items-center justify-between gap-x-space-md gap-y-1 mt-space-md px-1 text-on-surface-variant font-caption text-caption">
              <span>© {year} HireScreen Careers. All rights reserved.</span>
              <div className="flex items-center gap-space-sm">
                <Link to="#" className="hover:underline focus:outline-none">
                  Privacy Policy
                </Link>
                <span className="text-outline-variant">•</span>
                <Link to="#" className="hover:underline focus:outline-none">
                  Terms
                </Link>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
