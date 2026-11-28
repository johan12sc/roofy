import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { Logo } from "./ui";

export default function Layout() {
  const { user, signOut } = useAuth();

  return (
    <div className="app">
      <aside className="sidebar">
        <Logo to="/tableau-de-bord" />
        <nav className="side-nav" aria-label="Navigation">
          <NavLink to="/tableau-de-bord">Vue d'ensemble</NavLink>
          <NavLink to="/biens">Mes biens</NavLink>
          <NavLink to="/carte">Carte</NavLink>
        </nav>
        <div className="side-foot">
          <p className="side-user">{user?.full_name}</p>
          {user?.telephone ? <p className="side-phone">{user.telephone}</p> : null}
          <NavLink to="/" end className="side-link">
            Accueil du site
          </NavLink>
          <button className="side-link" onClick={signOut}>
            Se déconnecter
          </button>
        </div>
      </aside>
      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
