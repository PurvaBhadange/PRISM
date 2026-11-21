import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import AlertsPage from './pages/AlertsPage';
import AlertDetailPage from './pages/AlertDetailPage';
import IncidentsPage from './pages/IncidentsPage';
import IncidentDetailPage from './pages/IncidentDetailPage';
import AccountProfilePage from './pages/AccountProfilePage';
import GraphViewPage from './pages/GraphViewPage';
import AuditLogPage from './pages/AuditLogPage';
import ModelCardPage from './pages/ModelCardPage';
import AdminUsersPage from './pages/AdminUsersPage';

function RequireAuth({ children, requiredRole }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-500 text-xs font-mono">
        Verifying security session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requiredRole === 'admin' && user.role !== 'admin') {
    return <Navigate to="/" replace />;
  }

  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/*"
            element={
              <RequireAuth>
                <Layout>
                  <Routes>
                    <Route path="/" element={<DashboardPage />} />
                    <Route path="/alerts" element={<AlertsPage />} />
                    <Route path="/alerts/:id" element={<AlertDetailPage />} />
                    <Route path="/incidents" element={<IncidentsPage />} />
                    <Route path="/incidents/:id" element={<IncidentDetailPage />} />
                    <Route path="/accounts/:id" element={<AccountProfilePage />} />
                    <Route path="/accounts/:id/graph" element={<GraphViewPage />} />
                    <Route path="/audit" element={<AuditLogPage />} />
                    <Route path="/model-card" element={<ModelCardPage />} />
                    <Route
                      path="/admin/users"
                      element={
                        <RequireAuth requiredRole="admin">
                          <AdminUsersPage />
                        </RequireAuth>
                      }
                    />
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Layout>
              </RequireAuth>
            }
          />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
