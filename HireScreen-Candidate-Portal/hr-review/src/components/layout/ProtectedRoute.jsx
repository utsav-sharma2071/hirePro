import { Navigate, useLocation } from 'react-router-dom';
import { useHrAuth } from '../../context/HrAuthContext.jsx';
import Icon from '../ui/Icon.jsx';

export default function ProtectedRoute({ children }) {
  const { authenticated, booting } = useHrAuth();
  const location = useLocation();

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center gap-2.5 text-on-surface-variant font-body-default text-body-default">
        <Icon name="progress_activity" className="animate-spin text-[20px] text-primary-container" />
        <span>Connecting to HR workspace...</span>
      </div>
    );
  }

  if (!authenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
}
