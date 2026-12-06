const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function validateEmail(value) {
  const v = (value || '').trim();
  if (!v) return 'Email address is required.';
  if (!EMAIL_RE.test(v)) return 'Enter a valid email address, for example name@example.com.';
  return '';
}

export function validateRequired(value, label) {
  return String(value ?? '').trim() ? '' : `${label} is required.`;
}

export function validateFullName(value) {
  const v = (value || '').trim();
  if (!v) return 'Full name is required.';
  if (v.length < 2) return 'Enter your full name.';
  return '';
}

/** Keeps digits only (max 10) and shows them as "98765 43210". */
export function formatMobile(value) {
  const digits = String(value || '').replace(/\D/g, '').slice(0, 10);
  return digits.length > 5 ? `${digits.slice(0, 5)} ${digits.slice(5)}` : digits;
}

export function validateMobile(value) {
  const digits = String(value || '').replace(/\D/g, '');
  if (!digits) return 'Mobile number is required.';
  if (!/^[6-9]\d{9}$/.test(digits)) return 'Enter a valid 10-digit mobile number.';
  return '';
}

export function validatePassword(value) {
  if (!value) return 'Password is required.';
  if (value.length < 8 || !/\d/.test(value)) return 'Password must be at least 8 characters and include 1 number.';
  return '';
}

export function validateConfirmPassword(password, confirm) {
  if (!confirm) return 'Please confirm your password.';
  if (password !== confirm) return 'Passwords do not match.';
  return '';
}

/* ---------- application form ---------- */

export const RESUME_MAX_BYTES = 5 * 1024 * 1024;
const RESUME_EXTENSIONS = ['pdf', 'docx'];

export function validateResume(file) {
  if (!file) return 'Resume is required. Upload a PDF or DOCX file.';
  const extension = file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '';
  if (!RESUME_EXTENSIONS.includes(extension)) return 'Unsupported file type. Please upload a PDF or DOCX file.';
  if (file.size === 0) return 'This file is empty. Please choose another file.';
  if (file.size > RESUME_MAX_BYTES) return 'This file is larger than 5 MB. Please upload a smaller file.';
  return '';
}

export function validateCurrentLocation(value) {
  const v = (value || '').trim();
  if (!v) return 'Current location is required.';
  if (v.length < 2) return 'Enter your current city or location.';
  return '';
}

export function validateExperienceYears(value) {
  const v = String(value || '').trim();
  if (!v) return 'Total experience is required.';
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(v) || parseFloat(v) > 50) return 'Enter experience in years, for example 4.5.';
  return '';
}

/** Accepts "14,00,000", "1400000", "14 LPA", "14.5 lakhs". Returns the amount in LPA, or null if unreadable. */
export function parseCtcToLpa(value) {
  const raw = String(value || '').toLowerCase().trim();
  if (!raw) return null;
  const isLpa = /(lpa|lakh|lac|\dl$)/.test(raw);
  const cleaned = raw
    .replace(/[₹,\s]|rs\.?|inr/g, '')
    .replace(/(lpa|lakhs?|lacs?|l)$/, '');
  if (!/^\d+(\.\d+)?$/.test(cleaned)) return null;
  const n = parseFloat(cleaned);
  const lpa = isLpa ? n : n >= 1000 ? n / 100000 : n;
  return Math.round(lpa * 100) / 100;
}

export function validateCtc(value, label) {
  if (!String(value || '').trim()) return `${label} is required.`;
  const lpa = parseCtcToLpa(value);
  if (lpa === null || lpa <= 0 || lpa > 1000) return 'Enter a valid amount, for example 14,00,000 or 14 LPA.';
  return '';
}
