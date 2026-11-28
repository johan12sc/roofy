import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import MapPage from "./pages/MapPage";
import PropertiesPage from "./pages/PropertiesPage";
import PropertyFormPage from "./pages/PropertyFormPage";
import PropertyStatsPage from "./pages/PropertyStatsPage";

// Pages du tableau de bord : réservées aux propriétaires connectés
function RequireOwner() {
  const { user, loading, signOut } = useAuth();

  if (loading) return <p className="center-note">Chargement…</p>;
  if (!user) return <Navigate to="/connexion" replace />;
  if (user.role !== "proprietaire") {
    return (
      <div className="center-note">
        <h1>Ce tableau de bord est réservé aux propriétaires</h1>
        <p>Votre compte est un compte chercheur. Utilisez l'application mobile pour trouver un logement.</p>
        <button className="btn btn-primary" onClick={signOut}>
          Se déconnecter
        </button>
      </div>
    );
  }
  return <Layout />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/connexion" element={<LoginPage />} />
      <Route path="/login" element={<Navigate to="/connexion" replace />} />
      <Route element={<RequireOwner />}>
        <Route path="/tableau-de-bord" element={<DashboardPage />} />
        <Route path="/biens" element={<PropertiesPage />} />
        <Route path="/biens/nouveau" element={<PropertyFormPage key="nouveau" />} />
        <Route path="/biens/:id/modifier" element={<PropertyFormPage key="modifier" />} />
        <Route path="/biens/:id" element={<PropertyStatsPage />} />
        <Route path="/carte" element={<MapPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
