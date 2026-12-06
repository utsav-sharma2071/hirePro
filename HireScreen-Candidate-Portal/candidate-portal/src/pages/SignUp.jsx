import { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import * as api from '../api/index.js';
import {
  formatMobile,
  validateConfirmPassword,
  validateEmail,
  validateFullName,
  validateMobile,
  validatePassword,
} from '../utils/validators.js';
import AuthLayout from '../components/layout/AuthLayout.jsx';
import Alert from '../components/ui/Alert.jsx';
import Button from '../components/ui/Button.jsx';
import CardTag from '../components/ui/CardTag.jsx';
import Checkbox from '../components/ui/Checkbox.jsx';
import PasswordField from '../components/ui/PasswordField.jsx';
import PhoneField from '../components/ui/PhoneField.jsx';
import TextField from '../components/ui/TextField.jsx';

const EMPTY = { fullName: '', email: '', mobile: '', password: '', confirmPassword: '', consent: false };
const FIELD_ORDER = ['fullName', 'email', 'mobile', 'password', 'confirmPassword', 'consent'];

function checkField(name, v) {
  switch (name) {
    case 'fullName':
      return validateFullName(v.fullName);
    case 'email':
      return validateEmail(v.email);
    case 'mobile':
      return validateMobile(v.mobile);
    case 'password':
      return validatePassword(v.password);
    case 'confirmPassword':
      return validateConfirmPassword(v.password, v.confirmPassword);
    case 'consent':
      return v.consent ? '' : 'You must agree to the Candidate Privacy Notice to create an account.';
    default:
      return '';
  }
}

export default function SignUp() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  // "Change email address" on the verify screen sends the details back here (passwords are never kept).
  const [values, setValues] = useState({ ...EMPTY, ...(location.state?.prefill || {}) });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [loading, setLoading] = useState(false);

  if (isAuthenticated) return <Navigate to="/jobs" replace />;

  function handleChange(e) {
    const { name, type, checked } = e.target;
    let value = type === 'checkbox' ? checked : e.target.value;
    if (name === 'mobile') value = formatMobile(value);
    setValues((v) => ({ ...v, [name]: value }));
    if (errors[name]) setErrors((prev) => ({ ...prev, [name]: '' }));
    if (formError) setFormError('');
  }

  function handleBlur(e) {
    const { name } = e.target;
    if (name === 'consent') return;
    setErrors((prev) => ({ ...prev, [name]: checkField(name, values) }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError('');

    const next = {};
    FIELD_ORDER.forEach((name) => {
      next[name] = checkField(name, values);
    });
    setErrors(next);
    const firstInvalid = FIELD_ORDER.find((name) => next[name]);
    if (firstInvalid) {
      document.getElementById(firstInvalid)?.focus();
      return;
    }

    setLoading(true);
    try {
      const fullName = values.fullName.trim();
      const email = values.email.trim();
      const result = await api.signup({
        fullName,
        email,
        mobile: values.mobile.replace(/\s/g, ''),
        password: values.password,
      });
      navigate('/verify-email', {
        state: { email, sentAt: result.sentAt, prefill: { fullName, email, mobile: values.mobile } },
      });
    } catch (err) {
      setFormError(err.message || 'Something went wrong. Please try again.');
      setLoading(false);
    }
  }

  return (
    <AuthLayout showFooter={false}>
      <div className="w-full bg-surface-container-lowest rounded-lg p-space-lg shadow-sm">
        <div className="mb-space-md">
          <CardTag>Candidate Portal Registration</CardTag>
          <h1 className="text-headline-lg font-headline-lg text-on-surface">Create candidate account</h1>
          <p className="text-caption font-caption text-on-surface-variant mt-1">
            Submit your basic profile credentials to monitor application milestones.
          </p>
        </div>

        <form className="space-y-space-md" onSubmit={handleSubmit} noValidate>
          {formError && <Alert variant="error">{formError}</Alert>}

          <TextField
            id="fullName"
            name="fullName"
            variant="filled"
            label="Full Name"
            required
            autoComplete="name"
            placeholder="e.g. Rahul Verma"
            value={values.fullName}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.fullName}
          />

          <TextField
            id="email"
            name="email"
            type="email"
            variant="filled"
            label="Work or Personal Email"
            required
            autoComplete="email"
            placeholder="rahul.verma@gmail.com"
            hint="A unique token link will be dispatched to this mailbox"
            value={values.email}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.email}
          />

          <PhoneField
            id="mobile"
            name="mobile"
            label="Mobile Number"
            required
            placeholder="98765 43210"
            value={values.mobile}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.mobile}
          />

          <PasswordField
            id="password"
            name="password"
            variant="filled"
            label="Create Password"
            required
            autoComplete="new-password"
            placeholder="••••••••••••"
            hint="At least 8 characters with 1 number"
            value={values.password}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.password}
          />

          <PasswordField
            id="confirmPassword"
            name="confirmPassword"
            variant="filled"
            label="Confirm Password"
            required
            autoComplete="new-password"
            placeholder="••••••••••••"
            value={values.confirmPassword}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.confirmPassword}
          />

          <Checkbox id="consent" name="consent" checked={values.consent} onChange={handleChange} error={errors.consent}>
            I agree to the{' '}
            <a href="#" onClick={(e) => e.preventDefault()} className="text-primary hover:underline font-medium">
              Candidate Privacy Notice
            </a>{' '}
            and consent to processing my resume data for enterprise recruitment purposes.
          </Checkbox>

          <Button
            type="submit"
            size="sm"
            radius="lg"
            elevated
            fullWidth
            loading={loading}
            loadingText="Creating account..."
            iconRight="arrow_forward"
          >
            Create account
          </Button>
        </form>

        <div className="mt-space-lg bg-surface-container-low -mx-space-lg -mb-space-lg p-space-md rounded-b-lg flex items-center justify-center gap-1.5 text-caption font-caption">
          <span className="text-secondary">Already have an account?</span>
          <Link to="/login" className="text-primary hover:underline font-medium">
            Sign in
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
