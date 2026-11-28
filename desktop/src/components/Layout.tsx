import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { formatPhone } from "../format";
import { Logo, Toasts } from "./ui";

const LINKS = [
  { to: "/", label: "Ce mois", end: true },
  { to: "/paiements", label: "Paiements et reçus" },
  { to: "/locataires", label: "Locataires" },
  { to: "/immeubles", label: "Immeubles et logements" },
  { to: "/rapports", label: "Rapports" },
  { to: "/reglages", label: "Réglages" },
];

export default function Layout() {
  const { user, signOut } = useAuth();
  return (
    <div className="app">
      <aside className="sidebar">
        <Logo />
        <nav className="side-nav" aria-label="Navigation">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}>
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="side-foot">
          <p className="side-user">{user?.full_name}</p>
          {user?.telephone ? <p className="side-phone">{formatPhone(user.telephone)}</p> : null}
          <button className="side-link" onClick={signOut}>
            Se déconnecter
          </button>
        </div>
      </aside>
      <main className="app-main">
        <Outlet />
      </main>
      <Toasts />
    </div>
  );
}
