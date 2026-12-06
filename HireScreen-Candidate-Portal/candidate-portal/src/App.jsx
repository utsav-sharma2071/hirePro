import { Navigate, Route, Routes } from 'react-router-dom';
import ProtectedRoute from './components/layout/ProtectedRoute.jsx';
import AppLayout from './components/layout/AppLayout.jsx';
import SignIn from './pages/SignIn.jsx';
import SignUp from './pages/SignUp.jsx';
import VerifyEmail from './pages/VerifyEmail.jsx';
import ConfirmEmail from './pages/ConfirmEmail.jsx';
import ResetPassword from './pages/ResetPassword.jsx';
import OpenJobs from './pages/OpenJobs.jsx';
import JobDetails from './pages/JobDetails.jsx';
import MyApplications from './pages/MyApplications.jsx';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<SignIn />} />
      <Route path="/signup" element={<SignUp />} />
      <Route path="/verify-email" element={<VerifyEmail />} />
      <Route path="/verify-email/confirm" element={<ConfirmEmail />} />
      <Route path="/reset-password" element={<ResetPassword />} />

      {/* Signed-in screens share the header and footer */}
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/jobs" element={<OpenJobs />} />
        <Route path="/jobs/:id" element={<JobDetails />} />
        <Route path="/applications" element={<MyApplications />} />
      </Route>

      <Route path="/" element={<Navigate to="/jobs" replace />} />
      <Route path="*" element={<Navigate to="/jobs" replace />} />
    </Routes>
  );
}
