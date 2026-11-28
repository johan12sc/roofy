import { useState } from "react";
import type { FormEvent } from "react";
import { API_URL, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Logo } from "../components/ui";

export default function LoginPage() {
  const { signIn } = useAuth();
  const [telephone, setTelephone] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!telephone.trim()) return setError("Entrez votre numéro de téléphone.");
    if (!/^\d{4}$/.test(code)) return setError("Le code fait 4 chiffres.");
    setBusy(true);
    setError(null);
    try {
      await signIn(telephone, code);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <section className="login-side">
        <Logo />
        <div>
          <h1>Vos loyers, sans cahier.</h1>
          <ul className="login-points">
            <li>Voyez en un coup d'œil qui a payé et qui est en retard.</li>
            <li>Enregistrez un paiement, même en plusieurs fois.</li>
            <li>Envoyez le reçu signé par WhatsApp en un clic.</li>
          </ul>
        </div>
        <p className="login-foot">Même compte que l'application Roofy et le site propriétaire.</p>
      </section>
      <section className="login-main">
        <form className="login-form" onSubmit={submit} noValidate>
          <h2>Connexion</h2>
          <p className="muted">Avec votre numéro et votre code à 4 chiffres.</p>
          <label className="field">
            <span>Numéro de téléphone</span>
            <input
              className="input input-lg"
              type="tel"
              autoComplete="tel"
              autoFocus
              placeholder="07 00 00 00 00"
              value={telephone}
              onChange={(e) => setTelephone(e.target.value)}
            />
          </label>
          <label className="field">
            <span>Code</span>
            <input
              className="input input-lg code-input"
              type="password"
              inputMode="numeric"
              maxLength={4}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            />
          </label>
          {error ? <p className="form-error" role="alert">{error}</p> : null}
          <button className="btn btn-primary btn-block" disabled={busy}>
            {busy ? "Connexion…" : "Se connecter"}
          </button>
          <p className="muted small server-note">Serveur : {API_URL}</p>
        </form>
      </section>
    </div>
  );
}
