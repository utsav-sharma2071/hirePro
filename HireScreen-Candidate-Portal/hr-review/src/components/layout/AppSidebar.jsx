import { NavLink } from 'react-router-dom';
import { useHrAuth } from '../../context/HrAuthContext.jsx';
import Icon from '../ui/Icon.jsx';

const OPS_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: 'dashboard' },
  { to: '/jobs', label: 'Jobs', icon: 'work_outline' },
  { to: '/candidates', label: 'Candidates', icon: 'groups' },
  { to: '/interviews', label: 'Interviews', icon: 'event_note' },
];

const linkClass = ({ isActive }) =>
  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-body-medium font-body-medium transition-colors ${
    isActive
      ? 'bg-surface-container-low text-primary-container font-semibold'
      : 'text-on-surface-variant hover:bg-surface-bright hover:text-on-surface'
  }`;

function SidebarContent({ onNavigate }) {
  const { isHrRole } = useHrAuth();

  return (
    <div className="flex flex-col h-full py-5 px-3">
      <div className="space-y-1">
        <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-outline">
          Recruitment Ops
        </p>
        {OPS_ITEMS.map((item) => (
          <NavLink key={item.to} to={item.to} onClick={onNavigate} className={linkClass}>
            <Icon name={item.icon} className="text-[19px]" />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </div>

      {isHrRole && (
        <div className="mt-6 pt-5 border-t border-[#E2E8F0] space-y-1">
          <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-outline">
            Integration
          </p>
          <NavLink to="/sync" onClick={onNavigate} className={linkClass}>
            <Icon name="sync" className="text-[19px]" />
            <span>Portal Sync</span>
          </NavLink>
        </div>
      )}

      <div className="mt-auto pt-4 border-t border-[#E2E8F0] px-3">
        <div className="flex items-center gap-2 font-caption text-caption text-emerald-700 font-medium">
          <span className="w-2 h-2 rounded-full bg-emerald-600" />
          <span>Active</span>
        </div>
        <p className="text-[11px] text-secondary mt-0.5">
          {isHrRole ? 'HR full access session' : 'Interviewer scorecard access'}
        </p>
      </div>
    </div>
  );
}

export default function AppSidebar({ mobileOpen, onCloseMobile }) {
  return (
    <>
      <aside className="hidden lg:flex flex-col fixed top-14 left-0 bottom-0 w-60 bg-surface-container-lowest border-r border-[#E2E8F0] z-30">
        <SidebarContent />
      </aside>

      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="fixed inset-0 bg-on-surface/40" onClick={onCloseMobile} aria-hidden="true" />
          <aside className="relative w-64 max-w-[80vw] bg-surface-container-lowest h-full border-r border-[#E2E8F0] z-10 shadow-lg">
            <div className="h-14 px-4 border-b border-[#E2E8F0] flex items-center justify-between">
              <span className="font-title-sm text-title-sm text-on-surface">HireScreen HR</span>
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close navigation menu"
                className="w-8 h-8 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
              >
                <Icon name="close" className="text-[20px]" />
              </button>
            </div>
            <div className="h-[calc(100%-56px)]">
              <SidebarContent onNavigate={onCloseMobile} />
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
