import { useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import * as api from '../api/index.js';
import { validateEmail } from '../utils/validators.js';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import AuthBrand from '../components/layout/AuthBrand.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import TextField from '../components/ui/TextField.jsx';
import PasswordField from '../components/ui/PasswordField.jsx';

export default function SignIn() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/jobs';

  const [values, setValues] = useState({ email: '', password: '' });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState(location.state?.notice || '');
  const [loading, setLoading] = useState(false);
  const emailRef = useRef(null);
  const passwordRef = useRef(null);

  if (isAuthenticated) return <Navigate to={from} replace />;

  function handleChange(e) {
    const { name, value } = e.target;
    setValues((v) => ({ ...v, [name]: value }));
    if (errors[name]) setErrors((prev) => ({ ...prev, [name]: '' }));
    if (formError) setFormError('');
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError('');
    setNotice('');

    const next = {
      email: validateEmail(values.email),
      password: values.password ? '' : 'Password is required.',
    };
    setErrors(next);
    if (next.email || next.password) {
      (next.email ? emailRef : passwordRef).current?.focus();
      return;
    }

    setLoading(true);
    try {
      await login(values.email.trim(), values.password);
      // isAuthenticated flips and the <Navigate> above takes the user on.
    } catch (err) {
      if (err.code === 'EMAIL_NOT_VERIFIED') {
        navigate('/verify-email', { state: { email: values.email.trim() } });
        return;
      }
      setFormError(err.message || 'Something went wrong. Please try again.');
      setLoading(false);
    }
  }

  async function handleForgotPassword(e) {
    e.preventDefault();
    setFormError('');
    setNotice('');
    if (validateEmail(values.email)) {
      setErrors((prev) => ({ ...prev, email: 'Enter your email address above, then select "Forgot password?".' }));
      emailRef.current?.focus();
      return;
    }
    try {
      await api.forgotPassword({ email: values.email.trim() });
      setNotice(`If an account exists for ${values.email.trim()}, a password reset link has been sent to it.`);
    } catch (err) {
      setFormError(err.message || 'Something went wrong. Please try again.');
    }
  }

  return (
    <AuthLayout year={2025}>
      <div className="w-full bg-surface-container-lowest rounded-lg shadow-sm p-6 sm:p-space-xl flex flex-col">
        <AuthBrand />

        <div className="flex flex-col mb-space-lg">
          <h1 className="font-headline-lg text-headline-lg text-on-surface">Sign in</h1>
          <p className="font-body-default text-body-default text-on-surface-variant mt-1">
            Sign in to track your job applications and submit new ones.
          </p>
        </div>

        <form className="flex flex-col space-y-space-md" onSubmit={handleSubmit} noValidate>
          {formError && <Alert variant="error">{formError}</Alert>}
          {notice && <Alert variant="info">{notice}</Alert>}

          <TextField
            ref={emailRef}
            id="email-field"
            name="email"
            type="email"
            label="Email address"
            required
            autoComplete="email"
            placeholder="rahul.verma@example.com"
            value={values.email}
            onChange={handleChange}
            error={errors.email}
          />

          <PasswordField
            ref={passwordRef}
            id="password-field"
            name="password"
            label="Password"
            required
            autoComplete="current-password"
            placeholder="••••••••••••"
            value={values.password}
            onChange={handleChange}
            error={errors.password}
            labelAction={
              <a
                href="#"
                onClick={handleForgotPassword}
                className="font-caption text-caption text-primary hover:text-primary-container font-medium hover:underline focus:outline-none focus:underline"
              >
                Forgot password?
              </a>
            }
          />

          <div className="pt-1">
            <Button type="submit" fullWidth loading={loading} loadingText="Authenticating...">
              Sign in
            </Button>
          </div>
        </form>

        <div className="mt-space-lg pt-space-md flex flex-col items-center justify-center space-y-space-md">
          <div className="font-body-default text-body-default text-on-surface-variant text-center">
            <span>New here? </span>
            <Link
              to="/signup"
              className="font-body-medium text-body-medium text-primary hover:text-primary-container hover:underline focus:outline-none focus:underline"
            >
              Create an account
            </Link>
          </div>
          <div className="w-full bg-surface-container-low rounded-DEFAULT p-space-sm text-center">
            <p className="font-caption text-caption text-secondary">
              Candidate portal access only. Looking for employee portal?{' '}
              <a href="#" onClick={(e) => e.preventDefault()} className="text-primary hover:underline font-medium focus:outline-none">
                Contact HR support
              </a>
              .
            </p>
          </div>
        </div>
      </div>
    </AuthLayout>
  );
}
