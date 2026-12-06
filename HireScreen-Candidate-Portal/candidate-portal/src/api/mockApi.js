import { JOBS } from '../mocks/jobs.js';
import { buildJobDetails, reqIdFor } from '../mocks/jobDetails.js';
import { SEED_APPLICATIONS } from '../mocks/applications.js';
import { MOCK_USERS } from '../mocks/users.js';
import { ApiError } from './errors.js';

const delay = (ms = 800) => new Promise((resolve) => setTimeout(resolve, ms));

// Typing error@example.com as the email simulates a server/network failure.
const SIMULATED_FAILURE_EMAIL = 'error@example.com';
const USERS_KEY = 'hirescreen.mock.users';
const APPLICATIONS_KEY = 'hirescreen.mock.applications';
const SESSION_KEY = 'hirescreen.candidate.session';

function readJson(key, fallback) {
  try {
    const raw = sessionStorage.getItem(key);
    if (raw) return JSON.parse(raw);
  } catch {
    /* fall through to defaults */
  }
  return fallback();
}

function writeJson(key, value) {
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable: mock data resets on reload */
  }
}

const loadUsers = () => readJson(USERS_KEY, () => MOCK_USERS.map((u) => ({ ...u })));
const saveUsers = (users) => writeJson(USERS_KEY, users);
const loadApplications = () => readJson(APPLICATIONS_KEY, () => SEED_APPLICATIONS.map((a) => ({ ...a })));
const saveApplications = (apps) => writeJson(APPLICATIONS_KEY, apps);

function sessionUserId() {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY))?.user?.id || 'HS-CAN-8812';
  } catch {
    return 'HS-CAN-8812';
  }
}

function todayIso() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function failIfSimulated(email) {
  if (email.trim().toLowerCase() === SIMULATED_FAILURE_EMAIL) {
    throw new ApiError('NETWORK_ERROR', 'We could not reach the server. Please try again in a moment.');
  }
}

// There is no real mailbox in phase 1, so the "email link" is printed in the browser console.
function logVerificationLink(email) {
  const link = `${window.location.origin}/verify-email/confirm?token=${encodeURIComponent(email)}`;
  console.info(`[mock] Verification link for ${email}: ${link}`);
}

/* ---------------- accounts ---------------- */

export async function login({ email, password }) {
  await delay(900);
  failIfSimulated(email);
  const normalised = email.trim().toLowerCase();

  const user = loadUsers().find((u) => u.email === normalised);
  if (!user || user.password !== password) {
    throw new ApiError('INVALID_CREDENTIALS', 'Incorrect email or password. Please try again.');
  }
  if (!user.verified) {
    throw new ApiError('EMAIL_NOT_VERIFIED', 'Please verify your email address to continue.');
  }

  return {
    token: `mock-token-${user.id}`,
    user: { id: user.id, name: user.name, email: user.email },
  };
}

export async function forgotPassword({ email }) {
  await delay(600);
  return { ok: true, email };
}

export async function resetPassword({ token, password }) {
  await delay(600);
  if (!token || !password) throw new ApiError('INVALID_TOKEN', 'This password reset link is invalid or has expired.');
  return { ok: true };
}

export async function signup({ fullName, email, mobile, password }) {
  await delay(1000);
  failIfSimulated(email);
  const normalised = email.trim().toLowerCase();

  const users = loadUsers();
  const existing = users.find((u) => u.email === normalised);
  if (existing && existing.verified) {
    throw new ApiError('EMAIL_EXISTS', 'An account with this email already exists. Please sign in instead.');
  }

  // An unverified account for the same email is simply replaced (e.g. "Change email address" flow).
  const remaining = users.filter((u) => u.email !== normalised);
  remaining.push({
    id: `HS-CAN-${Math.floor(1000 + Math.random() * 9000)}`,
    name: fullName.trim(),
    email: normalised,
    mobile,
    password,
    verified: false,
  });
  saveUsers(remaining);

  logVerificationLink(normalised);
  return { email: normalised, sentAt: Date.now() };
}

export async function resendVerification({ email }) {
  await delay(800);
  failIfSimulated(email);
  logVerificationLink(email.trim().toLowerCase());
  return { sentAt: Date.now() };
}

export async function verifyEmail({ token }) {
  await delay(700);
  const email = decodeURIComponent(token || '').trim().toLowerCase();
  const users = loadUsers();
  const user = users.find((u) => u.email === email);
  if (!user) {
    throw new ApiError('INVALID_TOKEN', 'This verification link is invalid or has expired.');
  }
  user.verified = true;
  saveUsers(users);
  return { ok: true };
}

/* ---------------- jobs ---------------- */

export async function listJobs({ search = '', location = '', experience = '', department = '', page = 1, pageSize = 9 } = {}) {
  await delay(500);
  // Typing __error in the search box simulates a server failure (to see the error state).
  if (search.trim() === '__error') {
    throw new ApiError('SERVER_ERROR', 'We could not load open jobs right now. Please try again.');
  }

  const needle = search.trim().toLowerCase();
  const applied = new Set(loadApplications().map((a) => a.jobId).filter(Boolean));

  const matches = JOBS.filter((job) => {
    const haystack = [job.title, job.department, job.location, job.id, ...job.skills].join(' ').toLowerCase();
    return (
      (!needle || haystack.includes(needle)) &&
      (!location || job.location.toLowerCase().includes(location.toLowerCase())) &&
      (!experience || job.experienceBucket === experience) &&
      (!department || job.department === department)
    );
  });

  const start = (page - 1) * pageSize;
  return {
    jobs: matches.slice(start, start + pageSize).map((job) => ({ ...job, applied: applied.has(job.id) })),
    total: matches.length,
    page,
    pageSize,
    stats: { activeRoles: JOBS.length, avgFirstResponse: '~48 Hrs' },
  };
}

// Filter choices for the Open Jobs screen (the real API builds these from the jobs that are open right now).
export async function getJobFilters() {
  await delay(200);
  return {
    locations: [
      { value: 'Bengaluru', label: 'Bengaluru' },
      { value: 'Pune', label: 'Pune' },
      { value: 'Gurugram', label: 'Gurugram' },
      { value: 'Hyderabad', label: 'Hyderabad' },
      { value: 'Remote', label: 'Remote - India' },
    ],
    experience: [
      { value: '0-2', label: '0-2 years' },
      { value: '3-6', label: '3-6 years' },
      { value: '6-9', label: '6-9 years' },
      { value: '10+', label: '10+ years' },
    ],
    departments: ['Engineering', 'Quality Assurance', 'Product & Analytics', 'Data'],
    popularTags: ['Java', 'React', 'PostgreSQL', 'Python', 'DevOps'],
    stats: { activeRoles: JOBS.length, avgFirstResponse: '~48 Hrs' },
  };
}

function toSummary(app) {
  return {
    reference: app.reference,
    jobTitle: app.jobTitle,
    appliedOn: app.appliedOn,
    status: app.status,
    candidateId: app.candidateId || sessionUserId(),
  };
}

export async function getJob({ id }) {
  await delay(500);
  const job = JOBS.find((j) => j.id === id);
  if (!job) {
    throw new ApiError('NOT_FOUND', 'This job is no longer open or could not be found.');
  }
  const application = loadApplications().find((a) => a.jobId === id) || null;
  return { ...buildJobDetails(job), applied: Boolean(application), application: application ? toSummary(application) : null };
}

/* ---------------- applications ---------------- */

// Typing "error" anywhere in the resume file name simulates a failed submission.
export async function applyToJob({ jobId, resume, currentLocation, totalExperience, currentCtcLpa, expectedCtcLpa, noticePeriod, relocate, consent }) {
  await delay(1200);
  void currentLocation; void totalExperience; void currentCtcLpa; void expectedCtcLpa; void noticePeriod; void relocate; void consent;

  if (resume?.name?.toLowerCase().includes('error')) {
    throw new ApiError('NETWORK_ERROR', 'We could not submit your application. Please check your connection and try again.');
  }
  const job = JOBS.find((j) => j.id === jobId);
  if (!job) {
    throw new ApiError('NOT_FOUND', 'This job is no longer open or could not be found.');
  }

  const applications = loadApplications();
  if (applications.some((a) => a.jobId === jobId)) {
    throw new ApiError('ALREADY_APPLIED', 'You have already applied for this position.');
  }

  const today = todayIso();
  const application = {
    id: `app-${Date.now()}`,
    reference: `APP-2026-${Math.floor(10000 + Math.random() * 90000)}`,
    jobId,
    jobTitle: job.title,
    reqId: reqIdFor(job),
    location: job.location,
    appliedOn: today,
    status: 'Under review',
    lastUpdated: today,
    candidateId: sessionUserId(),
  };
  saveApplications([application, ...applications]);
  return toSummary(application);
}

export async function getMyApplications() {
  await delay(500);
  const applications = loadApplications()
    .slice()
    .sort((a, b) => (a.appliedOn < b.appliedOn ? 1 : a.appliedOn > b.appliedOn ? -1 : 0))
    .map(({ id, jobTitle, reqId, location, appliedOn, status, lastUpdated }) => ({ id, jobTitle, reqId, location, appliedOn, status, lastUpdated }));
  return { applications };
}
