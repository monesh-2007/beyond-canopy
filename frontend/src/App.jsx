import React, { Suspense, lazy } from 'react';
import { Route, Routes } from 'react-router-dom';
import { EcologicalDataProvider } from './context/EcologicalDataContext';
import { AuthProvider } from './context/AuthContext';
import MainLayout from './components/layout/MainLayout';
import RequireAuth from './components/RequireAuth';
import HomePage from './pages/HomePage';
import LoginPage from './pages/LoginPage';
import NotFoundPage from './pages/NotFoundPage';
import { LoadingState } from './components/ui/StateBanner';

const ObservatoryPage = lazy(() => import('./pages/ObservatoryPage'));
const CommandCenterPage = lazy(() => import('./pages/CommandCenterPage'));
const BiasEnginePage = lazy(() => import('./pages/BiasEnginePage'));
const PsiVsPPage = lazy(() => import('./pages/PsiVsPPage'));
const FieldAuditPage = lazy(() => import('./pages/FieldAuditPage'));
const ResearchPage = lazy(() => import('./pages/ResearchPage'));
const DataMethodologyPage = lazy(() => import('./pages/DataMethodologyPage'));
const AboutPage = lazy(() => import('./pages/AboutPage'));
const ContactPage = lazy(() => import('./pages/ContactPage'));
const PrivacyPolicyPage = lazy(() => import('./pages/PrivacyPolicyPage'));
const TermsPage = lazy(() => import('./pages/TermsPage'));

function PageFallback() {
  return (
    <main className="gpi-page-container ui-interactive">
      <LoadingState message="Loading ecological intelligence view..." />
    </main>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <EcologicalDataProvider>
        <Suspense fallback={<PageFallback />}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<MainLayout />}>
              <Route path="/" element={<RequireAuth><HomePage /></RequireAuth>} />
              <Route path="/observatory" element={<RequireAuth><ObservatoryPage /></RequireAuth>} />
              <Route path="/command-center" element={<RequireAuth><CommandCenterPage /></RequireAuth>} />
              <Route path="/bias-engine" element={<RequireAuth><BiasEnginePage /></RequireAuth>} />
              <Route path="/psi-vs-p" element={<RequireAuth><PsiVsPPage /></RequireAuth>} />
              <Route path="/field-audit" element={<RequireAuth><FieldAuditPage /></RequireAuth>} />
              <Route path="/research" element={<RequireAuth><ResearchPage /></RequireAuth>} />
              <Route path="/data-methodology" element={<RequireAuth><DataMethodologyPage /></RequireAuth>} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/contact" element={<ContactPage />} />
              <Route path="/privacy-policy" element={<PrivacyPolicyPage />} />
              <Route path="/terms" element={<TermsPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </Suspense>
      </EcologicalDataProvider>
    </AuthProvider>
  );
}
