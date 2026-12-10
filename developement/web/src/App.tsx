import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import AppShell from './components/AppShell';
import { Spinner } from './components/ui';
import Dashboard from './pages/Dashboard';

const NewDiagnosis = lazy(() => import('./pages/NewDiagnosis'));
const DiagnosisHistory = lazy(() => import('./pages/DiagnosisHistory'));
const DiagnosisResults = lazy(() => import('./pages/DiagnosisResults'));
const ModelInsights = lazy(() => import('./pages/ModelInsights'));
const ModelEvaluation = lazy(() => import('./pages/ModelEvaluation'));
const Settings = lazy(() => import('./pages/Settings'));
const NotFound = lazy(() => import('./pages/NotFound'));

export default function App() {
  return (
    <Suspense fallback={<Spinner label="Loading page" />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Dashboard />} />
          <Route path="diagnoses/new" element={<NewDiagnosis />} />
          <Route path="diagnoses" element={<DiagnosisHistory />} />
          <Route path="diagnoses/:id" element={<DiagnosisResults />} />
          <Route path="models" element={<ModelInsights />} />
          <Route path="models/evaluation" element={<ModelEvaluation />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
