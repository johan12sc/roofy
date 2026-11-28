// Petits éléments réutilisés partout
import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { errorMessage } from "../api";
import type { Statut } from "../api";
import { STATUTS, monthLabel, shiftMonth } from "../format";

export function Logo() {
  return (
    <span className="logo" aria-label="Roofy Gestion">
      <svg viewBox="0 0 32 28" width="28" height="24" aria-hidden="true">
        <path d="M2 14 L16 3 L30 14" fill="none" stroke="currentColor" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
        <rect x="8" y="14" width="16" height="12" rx="3" fill="#F28A1B" />
        <rect x="14" y="18" width="4" height="8" rx="1.5" fill="currentColor" />
      </svg>
      <span>
        Roofy <small>Gestion</small>
      </span>
    </span>
  );
}

// Charge des données et donne de quoi les recharger après une modification
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const counter = useRef(0);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(load, deps);
  const reload = useCallback(async () => {
    const id = ++counter.current;
    setLoading(true);
    try {
      const result = await run();
      if (id === counter.current) {
        setData(result);
        setError(null);
      }
    } catch (e) {
      if (id === counter.current) setError(errorMessage(e));
    } finally {
      if (id === counter.current) setLoading(false);
    }
  }, [run]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, error, loading, reload };
}

// --- Messages éphémères (« Paiement enregistré ») -----------------------------------------
type Toast = { id: number; text: string; kind: "ok" | "error" };
let listeners: ((t: Toast[]) => void)[] = [];
let toasts: Toast[] = [];
let nextId = 1;

export function notify(text: string, kind: "ok" | "error" = "ok") {
  const toast = { id: nextId++, text, kind };
  toasts = [...toasts, toast];
  listeners.forEach((l) => l(toasts));
  setTimeout(() => {
    toasts = toasts.filter((t) => t.id !== toast.id);
    listeners.forEach((l) => l(toasts));
  }, kind === "error" ? 6000 : 3500);
}

export function Toasts() {
  const [items, setItems] = useState<Toast[]>(toasts);
  useEffect(() => {
    listeners.push(setItems);
    return () => {
      listeners = listeners.filter((l) => l !== setItems);
    };
  }, []);
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <p key={t.id} className={`toast toast-${t.kind}`}>
          {t.text}
        </p>
      ))}
    </div>
  );
}

// Lance une action et affiche l'erreur éventuelle dans un message
export async function attempt<T>(action: () => Promise<T>, success?: string): Promise<T | null> {
  try {
    const result = await action();
    if (success) notify(success);
    return result;
  } catch (e) {
    notify(errorMessage(e), "error");
    return null;
  }
}

// --- Fenêtre par-dessus la page -----------------------------------------------------------
export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      className={wide ? "modal modal-wide" : "modal"}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      aria-label={title}
    >
      <header className="modal-head">
        <h2>{title}</h2>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Fermer">
          ×
        </button>
      </header>
      {children}
    </dialog>
  );
}

// Formulaire avec bouton d'envoi, état « Enregistrement… » et erreur affichée
export function FormBody({
  onSubmit,
  submitLabel,
  onCancel,
  children,
  danger,
}: {
  onSubmit: () => Promise<void>;
  submitLabel: string;
  onCancel: () => void;
  children: ReactNode;
  danger?: ReactNode;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await onSubmit();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="modal-body" onSubmit={submit} noValidate>
      <div className="form-grid">{children}</div>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      <div className="form-actions">
        {danger}
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          Annuler
        </button>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Enregistrement…" : submitLabel}
        </button>
      </div>
    </form>
  );
}

export function Field({
  label,
  hint,
  wide,
  children,
}: {
  label: string;
  hint?: string;
  wide?: boolean;
  children: ReactNode;
}) {
  return (
    <label className={wide ? "field field-wide" : "field"}>
      <span>
        {label}
        {hint ? <em>{hint}</em> : null}
      </span>
      {children}
    </label>
  );
}

export function StatusBadge({ statut }: { statut: Statut }) {
  return <span className={`badge badge-${statut}`}>{STATUTS[statut]}</span>;
}

export type Stat = { label: string; value: string; hint?: string; tone?: "green" | "red" | "amber" };
export function StatStrip({ items }: { items: Stat[] }) {
  return (
    <dl className="stats" style={{ gridTemplateColumns: `repeat(${items.length}, 1fr)` }}>
      {items.map((s) => (
        <div key={s.label}>
          <dt>{s.label}</dt>
          <dd className={s.tone ? `tone-${s.tone}` : undefined}>{s.value}</dd>
          {s.hint ? <p>{s.hint}</p> : null}
        </div>
      ))}
    </dl>
  );
}

// ‹ novembre 2026 ›
export function MonthSwitch({ value, onChange }: { value: string; onChange: (p: string) => void }) {
  return (
    <div className="month-switch">
      <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(shiftMonth(value, -1))} aria-label="Mois précédent">
        ‹
      </button>
      <input
        type="month"
        className="input"
        value={value}
        onChange={(e) => e.target.value && onChange(e.target.value)}
        aria-label="Mois"
      />
      <span className="month-label">{monthLabel(value)}</span>
      <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(shiftMonth(value, 1))} aria-label="Mois suivant">
        ›
      </button>
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <strong>{title}</strong>
      {children}
    </div>
  );
}

export function LoadState({ loading, error, onRetry }: { loading: boolean; error: string | null; onRetry: () => void }) {
  if (error) {
    return (
      <div className="empty">
        <strong>Les données n'ont pas pu être chargées</strong>
        <p>{error}</p>
        <button className="btn btn-ghost" onClick={onRetry}>
          Réessayer
        </button>
      </div>
    );
  }
  return loading ? <p className="loading">Chargement…</p> : null;
}

// Champ de montant : n'accepte que des chiffres, affiche les milliers séparés
export function MoneyInput({
  value,
  onChange,
  id,
  autoFocus,
}: {
  value: string;
  onChange: (v: string) => void;
  id?: string;
  autoFocus?: boolean;
}) {
  const shown = value ? value.replace(/\B(?=(\d{3})+(?!\d))/g, " ") : "";
  return (
    <div className="money">
      <input
        id={id}
        className="input"
        inputMode="numeric"
        autoFocus={autoFocus}
        value={shown}
        onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 10))}
      />
      <span>FCFA</span>
    </div>
  );
}
