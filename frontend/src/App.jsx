import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import DashboardPage from './pages/DashboardPage';
import AlertsPage from './pages/AlertsPage';
import AlertDetailPage from './pages/AlertDetailPage';
import IncidentsPage from './pages/IncidentsPage';
import IncidentDetailPage from './pages/IncidentDetailPage';
import AccountProfilePage from './pages/AccountProfilePage';
import GraphViewPage from './pages/GraphViewPage';
import AuditLogPage from './pages/AuditLogPage';
import ModelCardPage from './pages/ModelCardPage';

export default function App() {
  return (
    <BrowserRouter>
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
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
