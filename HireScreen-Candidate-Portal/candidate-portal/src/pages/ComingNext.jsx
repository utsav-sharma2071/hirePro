import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';

/** Temporary stand-in for screens that are built in later steps. */
export default function ComingNext({ title, showLogout = false }) {
  const { user, logout } = useAuth();
  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="bg-surface-container-lowest rounded-lg shadow-sm p-space-xl text-center max-w-md w-full">
        <h1 className="font-headline-lg text-headline-lg text-on-surface">{title}</h1>
        <p className="font-body-default text-body-default text-on-surface-variant mt-2">
          This screen is built in the next step.
          {user ? ` Signed in as ${user.name}.` : ''}
        </p>
        <div className="mt-space-md">
          {showLogout ? (
            <button onClick={logout} className="text-primary font-body-medium text-body-medium hover:underline">
              Log out
            </button>
          ) : (
            <Link to="/login" className="text-primary font-body-medium text-body-medium hover:underline">
              Back to sign in
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
