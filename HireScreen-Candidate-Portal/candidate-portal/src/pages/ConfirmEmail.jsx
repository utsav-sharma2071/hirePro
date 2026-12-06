import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import * as api from '../api/index.js';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import Alert from '../components/ui/Alert.jsx';
import Icon from '../components/ui/Icon.jsx';

/** Landing page for the link in the verification email: /verify-email/confirm?token=... */
export default function ConfirmEmail() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get('token');
  const [error, setError] = useState(token ? '' : 'This verification link is invalid or has expired.');

  useEffect(() => {
    if (!token) return;
    api
      .verifyEmail({ token })
      .then(() =>
        navigate('/login', {
          replace: true,
          state: { notice: 'Your email has been verified. Please sign in to continue.' },
        })
      )
      .catch((err) => setError(err.message || 'We could not verify your email. Please try again.'));
  }, [token, navigate]);

  return (
    <AuthLayout showFooter={false}>
      <div className="w-full bg-surface-container-lowest rounded-lg p-space-lg shadow-sm">
        <h1 className="text-headline-lg font-headline-lg text-on-surface mb-space-md">Verifying your email</h1>
        {error ? (
          <div className="space-y-space-md">
            <Alert variant="error">{error}</Alert>
            <Link to="/login" className="text-primary hover:underline font-medium text-body-default">
              Back to sign in
            </Link>
          </div>
        ) : (
          <div className="flex items-center gap-2 text-body-default font-body-default text-on-surface-variant">
            <Icon name="progress_activity" className="animate-spin text-[18px] text-primary" />
            Please wait while we confirm your email address...
          </div>
        )}
      </div>
    </AuthLayout>
  );
}
