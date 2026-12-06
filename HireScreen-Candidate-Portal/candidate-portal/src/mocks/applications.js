// Applications this candidate already has (phase 1 mock). New applications are added on top at runtime.
// jobId links an application to an open job (so the job shows "Applied"); null means the role is no longer listed.
export const SEED_APPLICATIONS = [
  { id: 'app-0791', reference: 'APP-2026-97311', jobId: 'HS-2032', jobTitle: 'Data Engineer II', reqId: 'REQ-2026-0791', location: 'Hyderabad', appliedOn: '2026-11-08', status: 'Interview scheduled', lastUpdated: '2026-11-11' },
  { id: 'app-0755', reference: 'APP-2026-95580', jobId: 'HS-2004', jobTitle: 'Product Operations Specialist', reqId: 'REQ-2026-0755', location: 'Gurugram', appliedOn: '2026-10-25', status: 'Shortlisted', lastUpdated: '2026-10-30' },
  { id: 'app-0610', reference: 'APP-2026-93204', jobId: null, jobTitle: 'QA Automation Engineer', reqId: 'REQ-2026-0610', location: 'Pune', appliedOn: '2026-10-15', status: 'Not selected', lastUpdated: '2026-10-22' },
  { id: 'app-0520', reference: 'APP-2026-90117', jobId: null, jobTitle: 'Full Stack Developer', reqId: 'REQ-2026-0520', location: 'Bengaluru', appliedOn: '2026-09-28', status: 'Application received', lastUpdated: '2026-09-28' },
];
