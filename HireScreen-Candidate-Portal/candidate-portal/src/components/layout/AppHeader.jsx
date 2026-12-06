import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext.jsx';
import Icon from '../ui/Icon.jsx';

const navClass = ({ isActive }) =>
  isActive
    ? 'h-14 flex items-center transition-colors text-primary-container font-body-medium font-semibold border-b-2 border-primary-container whitespace-nowrap'
    : 'h-14 flex items-center transition-colors text-on-surface-variant hover:text-on-surface font-body-default text-body-default whitespace-nowrap';

export default function AppHeader() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate('/login', { replace: true });
  }

  return (
    <header className="fixed top-0 left-0 right-0 z-50 h-14 bg-surface-container-lowest border-b border-[#E2E8F0]">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
        <div className="flex items-center gap-4 sm:gap-8">
          {/* Text logo (replaces the broken prototype image). Hidden on very small screens to make room for the menu. */}
          <Link to="/jobs" className="hidden sm:flex items-center gap-3">
            <span className="font-title-sm text-title-sm text-on-surface whitespace-nowrap">HireScreen Careers</span>
          </Link>
          <div className="h-5 w-[1px] bg-[#E2E8F0] hidden sm:block" />
          <nav className="flex items-center gap-4 sm:gap-6 h-14">
            <NavLink to="/jobs" className={navClass}>
              Open Jobs
            </NavLink>
            <NavLink to="/applications" className={navClass}>
              My Applications
            </NavLink>
          </nav>
        </div>

        <div className="flex items-center gap-3 sm:gap-4">
          <div className="flex items-center gap-2">
            <span className="font-body-medium text-body-medium text-on-surface hidden md:inline">{user?.name}</span>
            <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center">
              <Icon name="person" className="text-on-primary text-[18px]" />
            </div>
          </div>
          <div className="h-4 w-[1px] bg-[#E2E8F0]" />
          <button
            type="button"
            onClick={handleLogout}
            className="font-body-default text-body-default text-on-surface-variant hover:text-on-surface transition-colors"
          >
            Logout
          </button>
        </div>
      </div>
    </header>
  );
}
