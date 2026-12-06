import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import * as api from '../api/index.js';
import { validateConfirmPassword, validatePassword } from '../utils/validators.js';
import AuthBrand from '../components/layout/AuthBrand.jsx';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import PasswordField from '../components/ui/PasswordField.jsx';

export default function ResetPassword() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get('token') || '';

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState(token ? '' : 'This password reset link is invalid or missing a token.');
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError('');
    const next = {
      password: validatePassword(password),
      confirm: validateConfirmPassword(password, confirm),
    };
    setErrors(next);
    if (next.password || next.confirm || !token) return;

    setLoading(true);
    try {
      await api.resetPassword({ token, password });
      navigate('/login', {
        replace: true,
        state: { notice: 'Your password has been updated. Please sign in with your new password.' },
      });
    } catch (err) {
      setFormError(err.message || 'Could not reset password. Please request a new reset link.');
      setLoading(false);
    }
  }

  return (
    <AuthLayout year={2025}>
      <div className="w-full bg-surface-container-lowest rounded-lg shadow-sm p-6 sm:p-space-xl flex flex-col">
        <AuthBrand />

        <div className="flex flex-col mb-space-lg">
          <h1 className="font-headline-lg text-headline-lg text-on-surface">Choose a new password</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Enter a new password for your HireScreen Careers account.
          </p>
        </div>

        <form className="flex flex-col space-y-space-md" onSubmit={handleSubmit} noValidate>
          {formError && <Alert variant="error">{formError}</Alert>}

          <PasswordField
            id="new-password"
            name="password"
            label="New password"
            required
            autoComplete="new-password"
            placeholder="At least 8 characters with 1 number"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (errors.password) setErrors((p) => ({ ...p, password: '' }));
            }}
            error={errors.password}
          />

          <PasswordField
            id="confirm-password"
            name="confirm"
            label="Confirm new password"
            required
            autoComplete="new-password"
            placeholder="Re-enter your password"
            value={confirm}
            onChange={(e) => {
              setConfirm(e.target.value);
              if (errors.confirm) setErrors((p) => ({ ...p, confirm: '' }));
            }}
            error={errors.confirm}
          />

          <div className="pt-1">
            <Button type="submit" fullWidth loading={loading} loadingText="Updating password..." disabled={!token}>
              Reset password
            </Button>
          </div>
        </form>

        <div className="mt-space-lg pt-space-md text-center">
          <Link to="/login" className="font-body-medium text-body-medium text-primary hover:underline">
            Back to sign in
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
