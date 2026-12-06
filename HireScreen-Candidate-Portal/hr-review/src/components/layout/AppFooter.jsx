import { CANDIDATE_PORTAL_URL } from '../../api/hrApi.js';

export default function AppFooter() {
  return (
    <footer className="w-full border-t border-[#E2E8F0] bg-surface-container-lowest py-5">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 font-caption text-caption text-on-surface-variant">
        <p className="text-center sm:text-left">
          © 2026 HireScreen Technologies India Pvt. Ltd. Candidate data is private to authorized HR reviewers.
        </p>
        <div className="flex items-center gap-5">
          <a href={CANDIDATE_PORTAL_URL} target="_blank" rel="noreferrer" className="hover:text-on-surface transition-colors">
            Open Candidate Portal
          </a>
          <span className="text-[#CBD5E1]">•</span>
          <span className="inline-flex items-center gap-1.5 text-emerald-700 font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-600" />
            Signed HR Sync
          </span>
        </div>
      </div>
    </footer>
  );
}
