import { useEffect, useRef, useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useHrAuth } from '../context/HrAuthContext.jsx';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import AuthBrand from '../components/layout/AuthBrand.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import PasswordField from '../components/ui/PasswordField.jsx';
import TextField from '../components/ui/TextField.jsx';

export default function SignIn() {
  const { authenticated, bootError, signIn, signInWithPassword } = useHrAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/dashboard';

  const [mode, setMode] = useState('account');
  const [email, setEmail] = useState('hr@hirescreen.local');
  const [password, setPassword] = useState('');
  const [adminKey, setAdminKey] = useState('');
  const [error, setError] = useState(bootError || '');
  const [loading, setLoading] = useState(false);
  const keyInputRef = useRef(null);

  useEffect(() => {
    if (bootError) setError(bootError);
  }, [bootError]);

  if (authenticated) return <Navigate to={from} replace />;

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'account') {
        if (!email.trim() || !password) {
          setError('Email and password are required.');
          setLoading(false);
          return;
        }
        await signInWithPassword(email.trim(), password);
      } else {
        const trimmed = adminKey.trim();
        if (!trimmed) {
          setError('HR admin key is required.');
          keyInputRef.current?.focus();
          setLoading(false);
          return;
        }
        await signIn(trimmed);
      }
      navigate(from, { replace: true });
    } catch (err) {
      setError(err.message || 'Could not sign in to HR Portal.');
      setLoading(false);
    }
  }

  return (
    <AuthLayout year={2026}>
      <div className="w-full bg-surface-container-lowest rounded-xl shadow-sm border border-[#E2E8F0] p-6 sm:p-space-xl flex flex-col">
        <AuthBrand />

        <div className="flex flex-col mb-4">
          <h1 className="font-headline-lg text-headline-lg text-on-surface">Sign in to HR Portal</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Access candidate screening, match scores, requisitions, and interview scorecards.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-[#F5F6F8] border border-[#E2E8F0] mb-5">
          <button
            type="button"
            onClick={() => { setMode('account'); setError(''); }}
            className={`h-8 rounded-md font-caption text-caption font-semibold transition-colors ${
              mode === 'account' ? 'bg-surface-container-lowest text-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            HR / Interviewer Login
          </button>
          <button
            type="button"
            onClick={() => { setMode('key'); setError(''); }}
            className={`h-8 rounded-md font-caption text-caption font-semibold transition-colors ${
              mode === 'key' ? 'bg-surface-container-lowest text-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Admin Key
          </button>
        </div>

        <form className="flex flex-col space-y-space-md" onSubmit={handleSubmit} noValidate>
          {error && <Alert variant="error">{error}</Alert>}

          {mode === 'account' ? (
            <>
              <TextField
                id="hr-email"
                name="email"
                type="email"
                label="Work email"
                required
                autoComplete="email"
                placeholder="hr@hirescreen.local"
                value={email}
                onChange={(e) => { setEmail(e.target.value); if (error) setError(''); }}
              />
              <PasswordField
                id="hr-password"
                name="password"
                label="Password"
                required
                autoComplete="current-password"
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => { setPassword(e.target.value); if (error) setError(''); }}
              />
            </>
          ) : (
            <PasswordField
              ref={keyInputRef}
              id="hr-admin-key"
              name="hrAdminKey"
              label="HR admin key"
              required
              autoComplete="current-password"
              placeholder="Enter HR_ADMIN_KEY"
              value={adminKey}
              onChange={(e) => { setAdminKey(e.target.value); if (error) setError(''); }}
            />
          )}

          <div className="pt-1">
            <Button type="submit" fullWidth radius="lg" elevated loading={loading} loadingText="Signing in...">
              Sign in
            </Button>
          </div>
        </form>

        <div className="mt-space-lg pt-space-md">
          <div className="w-full bg-surface-container-low rounded-lg p-3 text-left font-caption text-caption text-secondary space-y-1">
            {mode === 'account' ? (
              <>
                <p className="font-semibold text-on-surface">Local role accounts (default password: <code className="font-mono text-primary">HireScreen@123</code>):</p>
                <p>• HR Lead: <code className="font-mono text-primary">hr@hirescreen.local</code></p>
                <p>• Interviewer: <code className="font-mono text-primary">interviewer@hirescreen.local</code></p>
              </>
            ) : (
              <p className="text-center">
                Use <code className="px-1.5 py-0.5 rounded bg-surface-container text-primary font-mono">HR_ADMIN_KEY</code> from{' '}
                <code className="px-1.5 py-0.5 rounded bg-surface-container text-primary font-mono">hr-simulator/.env</code>.
              </p>
            )}
          </div>
        </div>
      </div>
    </AuthLayout>
  );
}
