import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import MonthPage from "./pages/MonthPage";
import PaymentsPage from "./pages/PaymentsPage";
import BuildingsPage from "./pages/BuildingsPage";
import TenantsPage from "./pages/TenantsPage";
import ReportsPage from "./pages/ReportsPage";
import SettingsPage from "./pages/SettingsPage";

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <p className="boot">Chargement…</p>;
  if (!user) return <LoginPage />;

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<MonthPage />} />
        <Route path="paiements" element={<PaymentsPage />} />
        <Route path="immeubles" element={<BuildingsPage />} />
        <Route path="locataires" element={<TenantsPage />} />
        <Route path="rapports" element={<ReportsPage />} />
        <Route path="reglages" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
