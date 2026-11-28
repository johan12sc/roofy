// Ce mois : qui a payé, qui a payé en partie, qui n'a rien payé
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { fetchMonth, reminderLink } from "../api";
import type { MonthLine, Statut } from "../api";
import { STATUTS, currentMonth, fcfa, formatDate, formatNumber, monthLabel } from "../format";
import { openExternal } from "../native";
import PaymentDialog from "../components/PaymentDialog";
import { Empty, LoadState, MonthSwitch, StatStrip, StatusBadge, attempt, useLoad } from "../components/ui";

type Filter = "tous" | Statut;

export default function MonthPage() {
  const [periode, setPeriode] = useState(currentMonth());
  const [filter, setFilter] = useState<Filter>("tous");
  const [building, setBuilding] = useState<number | "">("");
  const [paying, setPaying] = useState<{ leaseId?: number } | null>(null);
  const { data, error, loading, reload } = useLoad(() => fetchMonth(periode), [periode]);

  const buildings = useMemo(() => {
    const map = new Map<number, string>();
    data?.lignes.forEach((l) => map.set(l.building_id, l.building_nom));
    return [...map.entries()];
  }, [data]);

  const lines = (data?.lignes ?? []).filter(
    (l) => (filter === "tous" || l.statut === filter) && (building === "" || l.building_id === building)
  );
  const t = data?.totaux;
  const taux = t && t.attendu ? Math.round((t.encaisse * 100) / t.attendu) : null;

  const remind = (l: MonthLine) =>
    attempt(async () => {
      const link = await reminderLink(l.lease_id);
      await openExternal(link.url);
    });

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Loyers de {monthLabel(periode)}</h1>
          <p className="page-sub">Qui a payé, qui a payé en partie, qui n'a encore rien versé.</p>
        </div>
        <div className="head-actions">
          <MonthSwitch value={periode} onChange={setPeriode} />
          <button className="btn btn-primary" onClick={() => setPaying({})}>
            Encaisser un loyer
          </button>
        </div>
      </header>

      {t ? (
        <StatStrip
          items={[
            { label: "Attendu", value: fcfa(t.attendu), hint: `${data!.lignes.length} location(s)` },
            { label: "Encaissé", value: fcfa(t.encaisse), hint: taux === null ? "—" : `${taux} % du mois`, tone: "green" },
            { label: "Reste à encaisser", value: fcfa(t.reste), tone: t.reste ? "red" : undefined },
            { label: "Payés", value: String(t.nb_payes + t.nb_avance), hint: t.nb_avance ? `dont ${t.nb_avance} par l'avance` : undefined },
            { label: "Partiels", value: String(t.nb_partiels), tone: t.nb_partiels ? "amber" : undefined },
            { label: "Impayés", value: String(t.nb_impayes), tone: t.nb_impayes ? "red" : undefined, hint: t.nb_libres ? `${t.nb_libres} logement(s) libre(s)` : undefined },
          ]}
        />
      ) : null}

      {t && t.attendu > 0 ? (
        <div className="progress" aria-label={`Encaissé : ${taux} %`}>
          <span className="progress-paid" style={{ width: `${(t.encaisse * 100) / t.attendu}%` }} />
        </div>
      ) : null}

      <section>
        <div className="toolbar">
          <div className="segmented" role="group" aria-label="Filtrer par statut">
            {(["tous", "impaye", "partiel", "paye", "avance"] as Filter[]).map((f) => (
              <button key={f} className={filter === f ? "on" : ""} aria-pressed={filter === f} onClick={() => setFilter(f)}>
                {f === "tous" ? "Tous" : STATUTS[f]}
              </button>
            ))}
          </div>
          {buildings.length > 1 ? (
            <select className="input input-auto" value={building} onChange={(e) => setBuilding(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Tous les immeubles</option>
              {buildings.map(([id, nom]) => (
                <option key={id} value={id}>
                  {nom}
                </option>
              ))}
            </select>
          ) : null}
        </div>

        <LoadState loading={loading && !data} error={error} onRetry={reload} />
        {data && data.lignes.length === 0 ? (
          <Empty title={`Aucune location en ${monthLabel(periode)}`}>
            <p>Ajoutez vos immeubles et logements, puis installez un locataire dans chaque logement occupé.</p>
            <Link className="btn btn-primary" to="/immeubles">
              Ajouter un immeuble
            </Link>
          </Empty>
        ) : null}
        {data && data.lignes.length > 0 ? (
          <div className="table-wrap">
            <table className="table table-month">
              <caption className="table-caption">Montants en FCFA</caption>
              <thead>
                <tr>
                  <th>Logement</th>
                  <th>Locataire</th>
                  <th className="num">Loyer</th>
                  <th className="num">Versé</th>
                  <th className="num">Reste</th>
                  <th>Statut</th>
                  <th className="num" title="Loyers impayés des mois précédents">Arriérés</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {lines.map((l) => (
                  <tr key={l.lease_id}>
                    <td className="nowrap">
                      <strong>{l.logement}</strong>
                      <small className="cell-sub">{l.building_nom}</small>
                    </td>
                    <td>
                      <span className="nowrap">{l.tenant_nom}</span>
                      <small className="cell-sub">
                        {l.dernier_paiement ? `payé le ${formatDate(l.dernier_paiement)}` : "aucun paiement"}
                      </small>
                    </td>
                    <td className="num">{l.statut === "avance" ? "—" : formatNumber(l.loyer)}</td>
                    <td className="num">{l.paye ? formatNumber(l.paye) : "—"}</td>
                    <td className={l.reste ? "num tone-red" : "num"}>{l.reste ? formatNumber(l.reste) : "—"}</td>
                    <td>
                      <StatusBadge statut={l.statut} />
                    </td>
                    <td className={l.arrieres ? "num tone-red" : "num muted"}>{l.arrieres ? formatNumber(l.arrieres) : "—"}</td>
                    <td className="cell-actions">
                      {l.reste > 0 ? (
                        <button className="btn btn-primary btn-sm" onClick={() => setPaying({ leaseId: l.lease_id })}>
                          Encaisser
                        </button>
                      ) : null}
                      {l.reste > 0 || l.arrieres > 0 ? (
                        <button className="btn btn-ghost btn-sm" onClick={() => remind(l)} title="Ouvre WhatsApp avec un rappel poli">
                          Relancer
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))}
                {lines.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="muted center">
                      Aucune ligne pour ce filtre.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      {paying ? (
        <PaymentDialog periode={periode} leaseId={paying.leaseId} onClose={() => setPaying(null)} onSaved={reload} />
      ) : null}
    </div>
  );
}
