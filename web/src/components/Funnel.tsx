// De la vue au contact : trois chiffres, et la part qui passe d'une étape à la suivante
import type { PropertyStats } from "../api";
import { formatNumber } from "../format";

function pct(part: number, whole: number): string {
  if (whole <= 0) return "—";
  return `${Math.round((part / whole) * 100)} %`;
}

export default function Funnel({ stats }: { stats: PropertyStats }) {
  const steps = [
    { label: "Ouvertures", hint: "Chaque fois qu'une annonce est ouverte", value: stats.views },
    { label: "Visiteurs", hint: "Personnes différentes", value: stats.unique_views },
    { label: "Contacts", hint: "Personnes qui ont appelé ou écrit", value: stats.unique_contacts },
  ];

  return (
    <>
      <ol className="funnel">
        {steps.map((s, i) => (
          <li key={s.label}>
            {i > 0 ? <span className="funnel-pass">{pct(s.value, steps[i - 1].value)}</span> : null}
            <div className="funnel-step">
              <strong>{formatNumber(s.value)}</strong>
              <span>{s.label}</span>
              <small>{s.hint}</small>
            </div>
          </li>
        ))}
      </ol>
      <p className="funnel-note">Chaque pourcentage est la part de l'étape précédente qui passe à la suivante.</p>
    </>
  );
}
