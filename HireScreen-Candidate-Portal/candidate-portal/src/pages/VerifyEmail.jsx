import { useEffect, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import * as api from '../api/index.js';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import CardTag from '../components/ui/CardTag.jsx';
import Icon from '../components/ui/Icon.jsx';

const RESEND_COOLDOWN_SECONDS = 30;

function sentAgoText(sentAt, now) {
  const minutes = Math.floor((now - sentAt) / 60000);
  if (minutes < 1) return 'Verification email sent just now';
  if (minutes === 1) return 'Verification email sent 1 minute ago';
  return `Verification email sent ${minutes} minutes ago`;
}

export default function VerifyEmail() {
  const location = useLocation();
  const navigate = useNavigate();
  const email = location.state?.email;
  const prefill = location.state?.prefill;

  // When arriving from sign-in there is no send time yet; the real API should return the last-sent time.
  const [sentAt, setSentAt] = useState(location.state?.sentAt || Date.now());
  const [now, setNow] = useState(Date.now());
  const [cooldown, setCooldown] = useState(0);
  const [sending, setSending] = useState(false);
  const [justSent, setJustSent] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 15000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const id = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(id);
  }, [cooldown]);

  if (!email) return <Navigate to="/login" replace />;

  async function handleResend() {
    setError('');
    setSending(true);
    try {
      const result = await api.resendVerification({ email });
      setSentAt(result.sentAt);
      setNow(Date.now());
      setJustSent(true);
      setCooldown(RESEND_COOLDOWN_SECONDS);
      setTimeout(() => setJustSent(false), 1200);
    } catch (err) {
      setError(err.message || 'We could not resend the email. Please try again.');
    } finally {
      setSending(false);
    }
  }

  let resendLabel = 'Resend email';
  if (sending) resendLabel = 'Sending...';
  else if (justSent) resendLabel = 'Dispatched link!';
  else if (cooldown > 0) resendLabel = `Resend email in ${cooldown}s`;

  return (
    <AuthLayout showFooter={false}>
      <div className="w-full bg-surface-container-lowest rounded-lg p-space-lg shadow-sm">
        <div className="flex items-start justify-between mb-space-md">
          <div>
            <CardTag>Identity Verification</CardTag>
            <h1 className="text-headline-lg font-headline-lg text-on-surface">Verify your email</h1>
          </div>
          <div className="w-9 h-9 rounded-lg bg-surface-container-high flex items-center justify-center text-primary shrink-0">
            <Icon name="mark_email_unread" className="text-[20px]" />
          </div>
        </div>

        <div className="bg-surface-container-high text-on-surface p-space-md rounded-lg mb-space-md">
          <div className="flex items-start gap-2.5">
            <Icon name="info" className="text-[18px] text-primary shrink-0 mt-0.5" />
            <div className="text-body-default font-body-default leading-snug">
              We have sent a verification link to{' '}
              <strong className="font-medium text-primary break-all">{email}</strong>. Verify your email to continue.
            </div>
          </div>
        </div>

        <div className="space-y-space-sm mb-space-lg">
          <p className="text-body-default font-body-default text-on-surface-variant leading-relaxed">
            Click the link in your inbox to verify your identity and start submitting applications. If you do not see
            the email in your inbox within 2 minutes, please check your spam folder.
          </p>
          <div className="flex items-center gap-2 text-caption font-caption text-secondary bg-surface-container-low px-3 py-2 rounded-lg">
            <span className="w-2 h-2 rounded-full bg-primary shrink-0 animate-pulse" />
            <span>{sentAgoText(sentAt, now)}</span>
          </div>
        </div>

        <div className="space-y-space-sm">
          {error && <Alert variant="error">{error}</Alert>}

          <Button
            variant="tonal"
            size="sm"
            radius="lg"
            fullWidth
            iconLeft="forward_to_inbox"
            iconLeftClassName="text-primary"
            disabled={sending || justSent || cooldown > 0}
            onClick={handleResend}
            className="disabled:opacity-60"
          >
            {resendLabel}
          </Button>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
            <button
              type="button"
              onClick={() => navigate('/signup', { state: { prefill } })}
              className="text-caption font-caption text-primary hover:underline font-medium inline-flex items-center gap-1"
            >
              <Icon name="edit" className="text-[14px]" />
              Change email address
            </button>
            <Link
              to="/login"
              className="text-caption font-caption text-secondary hover:text-on-surface inline-flex items-center gap-1"
            >
              Back to sign in
            </Link>
          </div>
        </div>

        <div className="mt-space-lg bg-surface-container-low -mx-space-lg -mb-space-lg p-space-md rounded-b-lg flex flex-wrap items-center justify-between gap-1 text-caption font-caption text-secondary">
          <span>Security reference: AUTH-7492-IN</span>
          <span className="inline-flex items-center gap-1 text-primary">
            <Icon name="lock" className="text-[14px]" />
            256-bit TLS Encrypted
          </span>
        </div>
      </div>
    </AuthLayout>
  );
}
