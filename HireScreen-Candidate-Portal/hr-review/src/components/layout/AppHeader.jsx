import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CANDIDATE_PORTAL_URL } from '../../api/hrApi.js';
import { useHrAuth } from '../../context/HrAuthContext.jsx';
import Icon from '../ui/Icon.jsx';

export default function AppHeader({ onToggleMobileNav }) {
  const { user, isHrRole, signOut } = useHrAuth();
  const navigate = useNavigate();
  const [quickQuery, setQuickQuery] = useState('');

  function handleLogout() {
    signOut();
    navigate('/login', { replace: true });
  }

  function handleSearchSubmit(e) {
    e.preventDefault();
    const q = quickQuery.trim();
    navigate(q ? `/candidates?q=${encodeURIComponent(q)}` : '/candidates');
  }

  return (
    <header className="fixed top-0 left-0 right-0 z-40 h-14 bg-surface-container-lowest border-b border-[#E2E8F0]">
      <div className="h-14 px-4 sm:px-6 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onToggleMobileNav}
            aria-label="Toggle navigation menu"
            className="lg:hidden w-9 h-9 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
          >
            <Icon name="menu" className="text-[22px]" />
          </button>

          <Link to="/dashboard" className="flex items-center gap-2.5 shrink-0">
            <div className="w-8 h-8 rounded-lg bg-primary text-on-primary flex items-center justify-center font-title-sm font-bold shadow-sm">
              H
            </div>
            <span className="font-title-sm text-title-sm text-on-surface whitespace-nowrap">HireScreen</span>
            <span className="hidden sm:inline-flex px-2 py-0.5 rounded-full bg-surface-container text-primary font-badge text-[11px] font-semibold tracking-wide">
              {isHrRole ? 'HR PORTAL' : 'INTERVIEWER'}
            </span>
          </Link>
        </div>

        <form onSubmit={handleSearchSubmit} className="hidden md:flex flex-1 max-w-md relative items-center">
          <Icon name="search" className="absolute left-3 text-outline text-[18px] pointer-events-none" />
          <input
            type="text"
            aria-label="Quick search applicants or jobs"
            placeholder="Quick search applicants, jobs..."
            value={quickQuery}
            onChange={(e) => setQuickQuery(e.target.value)}
            className="w-full h-9 pl-9 pr-3 rounded-lg border border-[#E2E8F0] bg-[#F5F6F8] focus:bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:ring-1 focus:border-primary-container focus:ring-primary-container transition-colors"
          />
        </form>

        <div className="flex items-center gap-3 shrink-0">
          <a
            href={CANDIDATE_PORTAL_URL}
            target="_blank"
            rel="noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-[#E2E8F0] bg-surface-container-lowest hover:bg-surface-container-low text-on-surface font-caption text-caption font-medium transition-colors whitespace-nowrap"
          >
            <span>Candidate Portal</span>
            <Icon name="open_in_new" className="text-[14px] text-primary-container" />
          </a>

          <div className="hidden lg:flex items-center gap-2 pl-1">
            <div className="w-8 h-8 rounded-full bg-surface-container text-primary flex items-center justify-center">
              <Icon name={isHrRole ? 'admin_panel_settings' : 'rate_review'} className="text-[17px]" />
            </div>
            <div className="leading-tight">
              <span className="block font-caption text-caption font-semibold text-on-surface">
                {user?.name || 'HR Reviewer'}
              </span>
              <span className="block text-[11px] text-secondary">
                {user?.title || (isHrRole ? 'Talent Acquisition' : 'Interview Panel')}
              </span>
            </div>
          </div>

          <div className="h-4 w-[1px] bg-[#E2E8F0] hidden sm:block" />

          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-lg font-body-default text-body-default text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low transition-colors whitespace-nowrap"
          >
            <Icon name="logout" className="text-[17px]" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </div>
    </header>
  );
}
