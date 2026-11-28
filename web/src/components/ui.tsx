// Petits éléments réutilisés partout : logo, période, interrupteur, modification sur place
import { useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api";

export function Logo({ to = "/", light = false }: { to?: string; light?: boolean }) {
  return (
    <Link to={to} className={light ? "logo logo-light" : "logo"} aria-label="Roofy, accueil">
      <svg viewBox="0 0 32 28" width="30" height="26" aria-hidden="true">
        <path d="M2 14 L16 3 L30 14" fill="none" stroke="currentColor" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
        <rect x="8" y="14" width="16" height="12" rx="3" fill="var(--caramel)" />
        <rect x="14" y="18" width="4" height="8" rx="1.5" fill="currentColor" />
      </svg>
      <span>Roofy</span>
    </Link>
  );
}

// Boutons 7 / 30 / 90 jours
export function PeriodSwitch({ value, onChange }: { value: number; onChange: (d: number) => void }) {
  return (
    <div className="segmented" role="group" aria-label="Période">
      {[7, 30, 90].map((d) => (
        <button key={d} className={d === value ? "on" : ""} onClick={() => onChange(d)} aria-pressed={d === value}>
          {d} jours
        </button>
      ))}
    </div>
  );
}

// Interrupteur « En ligne / Loué »
export function AvailabilitySwitch({
  on,
  onChange,
  disabled,
}: {
  on: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      className={on ? "switch on" : "switch"}
      disabled={disabled}
      onClick={() => onChange(!on)}
      title={on ? "Visible par les chercheurs. Cliquez pour le retirer." : "Retiré des recherches. Cliquez pour le remettre en ligne."}
    >
      <span className="switch-track" aria-hidden="true">
        <span className="switch-thumb" />
      </span>
      <span className="switch-label">{on ? "En ligne" : "Loué"}</span>
    </button>
  );
}

// Une ligne de chiffres séparés par des traits
export type Stat = { label: string; value: string; hint?: string };

export function StatStrip({ items }: { items: Stat[] }) {
  return (
    <dl className="stats">
      {items.map((s) => (
        <div key={s.label}>
          <dt>{s.label}</dt>
          <dd>{s.value}</dd>
          {s.hint ? <p>{s.hint}</p> : null}
        </div>
      ))}
    </dl>
  );
}

// Un texte que l'on modifie sur place : un clic, on change, Entrée pour enregistrer
export function InlineEdit({
  value,
  children,
  onSave,
  label,
  multiline = false,
  numeric = false,
  maxLength,
}: {
  value: string;
  children: ReactNode; // ce qui est affiché tant qu'on ne modifie pas
  onSave: (value: string) => Promise<void>;
  label: string;
  multiline?: boolean;
  numeric?: boolean;
  maxLength?: number;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (draft === null) {
    return (
      <button type="button" className="inline-edit" onClick={() => setDraft(value)} title={`Modifier ${label}`}>
        {children}
        <span className="inline-edit-hint">Modifier</span>
      </button>
    );
  }

  const cancel = () => {
    setDraft(null);
    setError(null);
  };
  const save = async () => {
    if (saving) return;
    if (draft.trim() === value.trim()) return cancel();
    setSaving(true);
    setError(null);
    try {
      await onSave(draft.trim());
      setDraft(null);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") cancel();
    if (e.key === "Enter" && (!multiline || e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      save();
    }
  };

  return (
    <span className={multiline ? "inline-form inline-form-block" : "inline-form"}>
      {multiline ? (
        <textarea
          className="input"
          rows={5}
          value={draft}
          maxLength={maxLength}
          aria-label={label}
          autoFocus
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKey}
        />
      ) : (
        <input
          className="input"
          value={draft}
          inputMode={numeric ? "numeric" : undefined}
          aria-label={label}
          autoFocus
          onChange={(e) => setDraft(numeric ? e.target.value.replace(/\D/g, "") : e.target.value)}
          onKeyDown={onKey}
        />
      )}
      <span className="inline-actions">
        <button type="button" className="btn btn-primary btn-sm" onClick={save} disabled={saving}>
          {saving ? "…" : "Enregistrer"}
        </button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={cancel} disabled={saving}>
          Annuler
        </button>
      </span>
      {error ? (
        <span className="field-error" role="alert">
          {error}
        </span>
      ) : null}
    </span>
  );
}
