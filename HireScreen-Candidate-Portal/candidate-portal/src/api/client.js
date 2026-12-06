// Real Candidate API calls (the Python backend, default http://localhost:8001).
// This file also translates the backend's answers into the shapes the screens already use,
// so the screens did not have to change.
import { ApiError } from './errors.js';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
const SESSION_KEY = 'hirescreen.candidate.session';

function getSession() {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY)) || null;
  } catch {
    return null;
  }
}

async function request(path, { method = 'GET', body, token = getSession()?.token } = {}) {
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
  let response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      // For FormData the browser adds Content-Type itself (it must include the file boundary).
      headers: {
        ...(isForm || !body ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new ApiError('NETWORK_ERROR', 'We could not reach the server. Please try again in a moment.');
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    // Expired or invalid login while using the portal: go back to the sign-in page.
    if (response.status === 401 && token && !path.startsWith('/auth/')) {
      try {
        sessionStorage.removeItem(SESSION_KEY);
      } catch {
        /* ignore */
      }
      window.location.assign('/login');
    }
    // FastAPI's own validation errors use {detail: [...]}; ours use {code, message, fields}.
    throw new ApiError(
      data.code || 'REQUEST_FAILED',
      data.message || 'Something went wrong. Please try again.',
      data.fields
    );
  }
  return data;
}

/* ---------------- helpers ---------------- */

// "2026-11-30T20:15:00Z" (UTC) -> "2026-12-01" in the candidate's own time zone, as the screens expect.
function localDateIso(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso || '').slice(0, 10);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toApplicationSummary(item) {
  return {
    reference: item.id,
    jobTitle: item.jobTitle,
    appliedOn: localDateIso(item.appliedAt),
    status: item.status,
    candidateId: getSession()?.user?.id || '',
  };
}

function toJobListItem(job) {
  return {
    id: job.id,
    title: job.title,
    department: job.department,
    location: job.location,
    experience: job.experience,
    postedOn: job.postedAt,
    skills: job.skills || [],
    applied: Boolean(job.applied),
    reapplyAfter: job.reapplyAfter || null,
  };
}

const trimNumber = (n) => String(Math.round(n * 100) / 100);

/* ---------------- accounts ---------------- */

export const login = ({ email, password }) => request('/auth/login', { method: 'POST', body: { email, password } });
export const forgotPassword = ({ email }) => request('/auth/forgot-password', { method: 'POST', body: { email } });
export const resetPassword = ({ token, password }) => request('/auth/reset-password', { method: 'POST', body: { token, password } });
export const signup = (payload) => request('/auth/signup', { method: 'POST', body: payload });
export const resendVerification = ({ email }) => request('/auth/resend-verification', { method: 'POST', body: { email } });
export const verifyEmail = ({ token }) => request('/auth/verify-email', { method: 'POST', body: { token } });

/* ---------------- jobs ---------------- */

// The "experience" filter is not offered by the real API (the dropdown is hidden), so it is ignored here.
export async function listJobs({ search, location, department, page, pageSize } = {}) {
  const qs = new URLSearchParams();
  Object.entries({ q: search, location, department, page, pageSize }).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
  });
  const result = await request(`/jobs?${qs.toString()}`);
  return {
    jobs: (result.items || []).map(toJobListItem),
    total: result.total,
    page: result.page,
    pageSize: result.pageSize,
  };
}

// Dropdown choices and popular tags come from the jobs that are really open right now.
export async function getJobFilters() {
  const f = await request('/jobs/filters');
  return {
    locations: (f.locations || []).map((x) => ({ value: x.value, label: x.value })),
    departments: (f.departments || []).map((x) => x.value),
    experience: [], // not available from HR yet: the dropdown is hidden when this is empty
    popularTags: (f.popularTags || []).map((x) => x.tag),
    stats: { activeRoles: f.totalOpen || 0 },
  };
}

export async function getJob({ id }) {
  let job;
  try {
    job = await request(`/jobs/${encodeURIComponent(id)}`);
  } catch (err) {
    if (err.code === 'JOB_NOT_FOUND' || err.code === 'JOB_CLOSED') throw new ApiError('NOT_FOUND', err.message);
    throw err;
  }

  // If the candidate already applied, the screen shows their confirmation card.
  let application = null;
  if (job.applied) {
    const mine = await request('/applications').catch(() => ({ items: [] }));
    const found = (mine.items || []).find((a) => a.jobId === job.id);
    application = found ? toApplicationSummary(found) : null;
  }

  return {
    id: job.id,
    reqId: job.id,
    title: job.title,
    listDepartment: job.department,
    group: job.department,
    location: job.location,
    experience: job.experience,
    employment: job.type,
    postedOn: job.postedAt,
    workModel: '', // HR does not provide this: the screen hides empty items
    relocateTo: null, // HR does not provide this: the "willing to relocate" question is not asked
    about: job.description,
    responsibilities: [],
    requiredSkills: [],
    otherRequirements: job.education ? [job.education] : [],
    applied: Boolean(job.applied && application),
    reapplyAfter: job.reapplyAfter || null,
    application,
  };
}

/* ---------------- applications ---------------- */

// Sent as multipart form data: the resume file plus one text field per question.
export async function applyToJob({ jobId, resume, currentLocation, totalExperience, currentCtcLpa, expectedCtcLpa, noticePeriod }) {
  const form = new FormData();
  form.append('resume', resume);
  form.append('currentLocation', currentLocation || '');
  form.append('totalExperience', `${trimNumber(totalExperience)} years`);
  form.append('noticePeriod', noticePeriod || '');
  if (currentCtcLpa != null) form.append('currentCtc', `${trimNumber(currentCtcLpa)} LPA`);
  if (expectedCtcLpa != null) form.append('expectedCtc', `${trimNumber(expectedCtcLpa)} LPA`);
  const created = await request(`/jobs/${encodeURIComponent(jobId)}/apply`, { method: 'POST', body: form });
  return toApplicationSummary(created);
}

export async function getMyApplications() {
  const result = await request('/applications');
  return {
    applications: (result.items || []).map((a) => ({
      id: a.id,
      jobTitle: a.jobTitle,
      reqId: a.jobId,
      location: a.location,
      appliedOn: localDateIso(a.appliedAt),
      status: a.status,
      lastUpdated: localDateIso(a.updatedAt),
    })),
  };
}
