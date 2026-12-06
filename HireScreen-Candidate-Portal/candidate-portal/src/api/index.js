// The screens import ONLY from this file.
// Each group can use the mock data or the real Candidate API, so the backend can be connected step by step:
//   VITE_USE_MOCK=true            default for everything
//   VITE_USE_MOCK_AUTH=false      sign up / sign in / verify email / forgot password use the real API
//   VITE_USE_MOCK_JOBS=false      open jobs and job details use the real API
//   VITE_USE_MOCK_APPLICATIONS=false   apply and My Applications use the real API
import * as mock from './mockApi.js';
import * as real from './client.js';

const useMock = (groupFlag) => String(groupFlag ?? import.meta.env.VITE_USE_MOCK ?? 'true').toLowerCase() !== 'false';

const auth = useMock(import.meta.env.VITE_USE_MOCK_AUTH) ? mock : real;
const jobs = useMock(import.meta.env.VITE_USE_MOCK_JOBS) ? mock : real;
const applications = useMock(import.meta.env.VITE_USE_MOCK_APPLICATIONS) ? mock : real;

export const login = (payload) => auth.login(payload);
export const forgotPassword = (payload) => auth.forgotPassword(payload);
export const resetPassword = (payload) => auth.resetPassword(payload);
export const signup = (payload) => auth.signup(payload);
export const resendVerification = (payload) => auth.resendVerification(payload);
export const verifyEmail = (payload) => auth.verifyEmail(payload);

export const listJobs = (params) => jobs.listJobs(params);
export const getJob = (params) => jobs.getJob(params);
export const getJobFilters = () => jobs.getJobFilters();

export const applyToJob = (payload) => applications.applyToJob(payload);
export const getMyApplications = () => applications.getMyApplications();
