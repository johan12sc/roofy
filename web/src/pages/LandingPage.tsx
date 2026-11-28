import { useEffect } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Logo } from "../components/ui";
import { API_URL } from "../config";

const FOLLOWED = [
  {
    title: "Les vues de chaque annonce",
    text: "Chaque ouverture est comptée, jour après jour. La même personne ne compte qu'une fois par demi-heure.",
  },
  {
    title: "Les favoris",
    text: "Vous voyez combien de chercheurs ont gardé chacun de vos biens.",
  },
  {
    title: "Les appels et les messages",
    text: "Un appui sur Appeler ou WhatsApp devient un contact. Vous savez quelle annonce fait sonner votre téléphone.",
  },
  {
    title: "Vos biens sur la carte",
    text: "Vous voyez dans quelles communes d'Abidjan vos biens se trouvent, et combien vous en avez dans chacune.",
  },
];

const STEPS = [
  {
    title: "Publiez votre bien",
    text: "Depuis ce site ou depuis l'application : photos, loyer, commune et quartier.",
  },
  {
    title: "Les chercheurs le trouvent",
    text: "Dans la liste des biens, ou en écrivant au chat Roofy, par exemple « 2 chambres salon à Cocody ».",
  },
  {
    title: "Vous suivez et gérez tout ici",
    text: "Changez un loyer, ajoutez des photos, ou retirez un bien une fois loué. Même numéro et même code que dans l'application.",
  },
];

export default function LandingPage() {
  const { user } = useAuth();
  const isOwner = user?.role === "proprietaire";
  const mainAction = isOwner
    ? { to: "/tableau-de-bord", label: "Ouvrir mon tableau de bord" }
    : { to: "/connexion", label: "Se connecter" };

  // Le serveur en ligne s'éteint quand personne ne l'utilise : on le réveille dès
  // l'arrivée sur la page, pour qu'il soit prêt quand le visiteur se connecte.
  useEffect(() => {
    fetch(`${API_URL}/health`).catch(() => undefined);
  }, []);

  return (
    <div className="landing">
      <header className="site-header">
        <Logo />
        <nav className="site-nav" aria-label="Sections">
          <a href="#suivi">Ce que vous suivez</a>
          <a href="#etapes">Comment ça marche</a>
        </nav>
        <Link to={mainAction.to} className="btn btn-primary">
          {isOwner ? "Mon tableau de bord" : "Se connecter"}
        </Link>
      </header>

      <section className="hero">
        <div className="hero-visual">
          <img src="/hero.jpg" alt="Immeuble à Abidjan" className="hero-image" />
        </div>
        <div className="hero-text">
          <p className="hero-kicker">Espace propriétaire</p>
          <h1>Sachez qui regarde vos logements, et qui vous appelle.</h1>
          <p className="hero-lead">
            Suivez les vues, les appels et les messages de vos annonces, et gérez vos biens depuis votre ordinateur.
          </p>
          <div className="hero-actions">
            <Link to={mainAction.to} className="btn btn-primary btn-lg">
              {mainAction.label}
            </Link>
          </div>
        </div>
      </section>

      <section className="info" id="suivi">
        <h2>Ce que vous suivez</h2>
        <ul className="info-list">
          {FOLLOWED.map((item) => (
            <li key={item.title}>
              <h3>{item.title}</h3>
              <p>{item.text}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="info" id="etapes">
        <h2>Comment ça marche</h2>
        <ol className="info-list info-steps">
          {STEPS.map((step, i) => (
            <li key={step.title}>
              <span className="info-num">{i + 1}</span>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="closing">
        <h2>Vos annonces vous attendent.</h2>
        <Link to={mainAction.to} className="btn btn-primary btn-lg">
          {mainAction.label}
        </Link>
      </section>

      <footer className="site-footer">
        <Logo />
        <p className="muted small">Location de logements à Abidjan.</p>
      </footer>
    </div>
  );
}
