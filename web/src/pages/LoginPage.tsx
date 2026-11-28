import { useState } from "react";
import type { SyntheticEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../auth";
import { Logo } from "../components/ui";

export default function LoginPage() {
  const { user, signIn } = useAuth();
  const [telephone, setTelephone] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to="/tableau-de-bord" replace />;

  const submit = async (e: SyntheticEvent) => {
    e.preventDefault();
    if (submitting) return;
    if (!telephone.trim()) return setError("Entrez votre numéro de téléphone.");
    if (code.length !== 4) return setError("Entrez votre code à 4 chiffres.");

    setSubmitting(true);
    setError(null);
    try {
      await signIn(telephone, code);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Une erreur est survenue.");
      setSubmitting(false);
    }
  };

  return (
    <div className="login">
      <aside className="login-side">
        <Logo light />
        <div className="login-scene">
          <img src="/hero.jpg" alt="Immeuble à Abidjan" className="login-image" />
        </div>
        <p className="login-quote">
          Vos annonces, leurs visites et les appels reçus, réunis au même endroit.
        </p>
      </aside>

      <main className="login-main">
        <Link to="/" className="back-link">
          Retour à l'accueil
        </Link>
        <form className="login-form" onSubmit={submit} noValidate>
          <h1>Connexion</h1>
          <p className="muted">Utilisez le numéro et le code à 4 chiffres de votre compte propriétaire Roofy.</p>

          <label className="field">
            <span>Numéro de téléphone</span>
            <input
              type="tel"
              value={telephone}
              onChange={(e) => setTelephone(e.target.value)}
              placeholder="Ex : 07 00 00 00 11"
              autoComplete="tel"
              autoFocus
            />
          </label>

          <label className="field">
            <span>Code à 4 chiffres</span>
            <input
              className="code-input"
              type="password"
              inputMode="numeric"
              maxLength={4}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 4))}
              placeholder="••••"
              autoComplete="current-password"
            />
          </label>

          {error ? (
            <p className="form-error" role="alert">
              {error}
            </p>
          ) : null}

          <button className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Connexion…" : "Se connecter"}
          </button>
          <p className="muted small login-help">
            Pas encore de compte ? Créez-le dans l'application mobile Roofy en choisissant « Propriétaire ».
          </p>
        </form>
      </main>
    </div>
  );
}
