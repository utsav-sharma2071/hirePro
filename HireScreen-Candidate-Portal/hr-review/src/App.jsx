import { Navigate, Route, Routes } from 'react-router-dom';
import { HrAuthProvider } from './context/HrAuthContext.jsx';
import ProtectedRoute from './components/layout/ProtectedRoute.jsx';
import AppLayout from './components/layout/AppLayout.jsx';
import SignIn from './pages/SignIn.jsx';
import Dashboard from './pages/Dashboard.jsx';
import JobRequisitions from './pages/JobRequisitions.jsx';
import Candidates from './pages/Candidates.jsx';
import Interviews from './pages/Interviews.jsx';
import PortalSync from './pages/PortalSync.jsx';

export default function App() {
  return (
    <HrAuthProvider>
      <Routes>
        <Route path="/login" element={<SignIn />} />

        <Route
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/jobs" element={<JobRequisitions />} />
          <Route path="/jobs/:jobId" element={<Candidates />} />
          <Route path="/candidates" element={<Candidates />} />
          <Route path="/interviews" element={<Interviews />} />
          <Route path="/sync" element={<PortalSync />} />
          <Route path="/applications" element={<Navigate to="/candidates" replace />} />
        </Route>

        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </HrAuthProvider>
  );
}
