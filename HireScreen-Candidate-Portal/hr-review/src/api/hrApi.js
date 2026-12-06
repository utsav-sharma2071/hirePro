export const API_BASE = import.meta.env.VITE_HR_API_URL || 'http://127.0.0.1:8002';
export const CANDIDATE_PORTAL_URL = import.meta.env.VITE_CANDIDATE_PORTAL_URL || 'http://localhost:5173';

export class HrApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function authHeaders(auth) {
  if (!auth) return {};
  if (typeof auth === 'string') return { 'X-HR-Admin-Key': auth };
  if (auth.token) return { Authorization: `Bearer ${auth.token}` };
  if (auth.adminKey) return { 'X-HR-Admin-Key': auth.adminKey };
  return {};
}

async function request(path, auth, options = {}) {
  const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData;
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...authHeaders(auth),
      ...(options.body && !isForm ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body.detail || body.message || `Request failed (${response.status})`;
    throw new HrApiError(message, response.status, body.code);
  }
  return body;
}

export function loginWithPassword(email, password) {
  return request('/hr-admin/auth/login', null, {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

export function getMe(auth) {
  return request('/hr-admin/auth/me', auth);
}

export function getApplications(auth) {
  return request('/hr-admin/applications', auth);
}

export function getApplication(ref, auth) {
  return request(`/hr-admin/applications/${encodeURIComponent(ref)}`, auth);
}

export function correctCandidateProfile(ref, payload, auth) {
  return request(`/hr-admin/applications/${encodeURIComponent(ref)}/profile`, auth, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export function getMergeQueue(auth) {
  return request('/hr-admin/merge-queue', auth);
}

export function resolveMerge(mergeId, action, auth) {
  return request(`/hr-admin/merge-queue/${encodeURIComponent(mergeId)}/resolve`, auth, {
    method: 'POST',
    body: JSON.stringify({ action }),
  });
}

export function updateApplicationStatus(ref, hrStatus, note, auth) {
  return request(`/hr-admin/applications/${encodeURIComponent(ref)}/status`, auth, {
    method: 'POST',
    body: JSON.stringify({ hrStatus, note }),
  });
}

export function bulkUpdateStatus(applicationRefs, hrStatus, note, auth) {
  return request('/hr-admin/applications/bulk-status', auth, {
    method: 'POST',
    body: JSON.stringify({ applicationRefs, hrStatus, note }),
  });
}

export function rescoreApplication(ref, auth) {
  return request(`/hr-admin/applications/${encodeURIComponent(ref)}/rescore`, auth, {
    method: 'POST',
  });
}

export function addApplicationNote(ref, text, author, auth) {
  return request(`/hr-admin/applications/${encodeURIComponent(ref)}/notes`, auth, {
    method: 'POST',
    body: JSON.stringify({ text, author }),
  });
}

export async function fetchResumeBlob(ref, auth, { inline = false } = {}) {
  const query = inline ? '?inline=true' : '';
  const response = await fetch(`${API_BASE}/hr-admin/applications/${encodeURIComponent(ref)}/resume${query}`, {
    headers: authHeaders(auth),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new HrApiError(body.detail || body.message || `Resume request failed (${response.status})`, response.status);
  }
  return response.blob();
}

export function getJobs(auth) {
  return request('/hr-admin/jobs', auth);
}

export function parseJdFile(file, auth) {
  const form = new FormData();
  form.append('file', file);
  return request('/hr-admin/jobs/parse-jd', auth, {
    method: 'POST',
    body: form,
  });
}

export function createJob(payload, auth) {
  return request('/hr-admin/jobs', auth, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateJob(jobId, payload, auth) {
  return request(`/hr-admin/jobs/${encodeURIComponent(jobId)}`, auth, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export function updateJobStatus(jobId, status, auth) {
  return request(`/hr-admin/jobs/${encodeURIComponent(jobId)}/status`, auth, {
    method: 'POST',
    body: JSON.stringify({ status }),
  });
}

export function getInterviews(auth) {
  return request('/hr-admin/interviews', auth);
}

export function createInterview(payload, auth) {
  return request('/hr-admin/interviews', auth, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateInterview(interviewId, payload, auth) {
  return request(`/hr-admin/interviews/${encodeURIComponent(interviewId)}`, auth, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export function getActivity(auth, limit = 25) {
  return request(`/hr-admin/activity?limit=${limit}`, auth);
}

export function getEmailLog(auth, limit = 30) {
  return request(`/hr-admin/email-log?limit=${limit}`, auth);
}

export function drainEmailQueue(auth) {
  return request('/hr-admin/email-queue/drain', auth, { method: 'POST' });
}

export function retryDeadEmailQueue(auth) {
  return request('/hr-admin/email-queue/retry-dead', auth, { method: 'POST' });
}

export function getIntegrationHealth(auth) {
  return request('/hr-admin/integration-health', auth);
}

export function syncCandidatePortal(auth) {
  return request('/hr-admin/sync-candidate-portal', auth, { method: 'POST' });
}

export function uploadCandidateResumes(jobId, files, auth) {
  const formData = new FormData();
  formData.append('jobId', jobId);
  files.forEach((file) => {
    formData.append('resumes', file);
  });
  return request('/hr-admin/applications/upload-resumes', auth, {
    method: 'POST',
    body: formData,
  });
}
