// Paiements et reçus : chaque versement, son reçu, l'envoi WhatsApp
import { useState } from "react";
import { MODES, deletePayment, fetchPayments } from "../api";
import type { Payment } from "../api";
import { currentMonth, fcfa, formatDate, monthLabel } from "../format";
import PaymentDialog from "../components/PaymentDialog";
import ReceiptActions from "../components/ReceiptActions";
import { Empty, LoadState, MonthSwitch, attempt, useLoad } from "../components/ui";

export default function PaymentsPage() {
  const [periode, setPeriode] = useState(currentMonth());
  const [all, setAll] = useState(false);
  const [search, setSearch] = useState("");
  const [paying, setPaying] = useState(false);
  const { data, error, loading, reload } = useLoad(
    () => fetchPayments(all ? {} : { periode }),
    [periode, all]
  );

  const q = search.trim().toLowerCase();
  const rows = (data ?? []).filter(
    (p) => !q || `${p.tenant_nom} ${p.logement} ${p.numero_recu}`.toLowerCase().includes(q)
  );
  const total = rows.reduce((s, p) => s + p.montant, 0);

  const cancel = async (p: Payment) => {
    const ok = window.confirm(
      `Annuler le paiement de ${fcfa(p.montant)} de ${p.tenant_nom} (reçu ${p.numero_recu}) ?\n\n` +
        "Le reçu ne sera plus valable et son lien ne marchera plus."
    );
    if (!ok) return;
    if (await attempt(() => deletePayment(p.id), "Paiement annulé")) reload();
  };

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Paiements et reçus</h1>
          <p className="page-sub">Chaque versement a son reçu numéroté, à envoyer ou à imprimer.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setPaying(true)}>
          Encaisser un loyer
        </button>
      </header>

      <div className="toolbar">
        <div className="segmented" role="group">
          <button className={!all ? "on" : ""} onClick={() => setAll(false)} aria-pressed={!all}>
            Par mois
          </button>
          <button className={all ? "on" : ""} onClick={() => setAll(true)} aria-pressed={all}>
            Tous
          </button>
        </div>
        {!all ? <MonthSwitch value={periode} onChange={setPeriode} /> : null}
        <input
          className="input input-search"
          type="search"
          placeholder="Chercher un locataire, un logement, un n° de reçu"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <LoadState loading={loading && !data} error={error} onRetry={reload} />
      {data && rows.length === 0 ? (
        <Empty title={all ? "Aucun paiement enregistré" : `Aucun paiement pour ${monthLabel(periode)}`}>
          <p>Les paiements apparaissent ici dès que vous les encaissez.</p>
        </Empty>
      ) : null}
      {rows.length > 0 ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Reçu</th>
                <th>Date</th>
                <th>Locataire</th>
                <th>Mois payé</th>
                <th>Mode</th>
                <th className="num">Montant</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.numero_recu}</td>
                  <td>{formatDate(p.date_paiement)}</td>
                  <td>
                    <strong>{p.tenant_nom}</strong>
                    <small className="cell-sub">{p.logement}</small>
                  </td>
                  <td>
                    {monthLabel(p.periode)}
                    {p.reste_du_mois > 0 ? <small className="cell-sub tone-amber">reste {fcfa(p.reste_du_mois)}</small> : null}
                  </td>
                  <td>{MODES[p.mode]}</td>
                  <td className="num">
                    <strong>{fcfa(p.montant)}</strong>
                  </td>
                  <td className="cell-actions">
                    <ReceiptActions payment={p} />
                    <button className="btn btn-link-danger btn-sm" onClick={() => cancel(p)}>
                      Annuler
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={5}>
                  {rows.length} paiement(s)
                </td>
                <td className="num">
                  <strong>{fcfa(total)}</strong>
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      ) : null}

      {paying ? <PaymentDialog periode={periode} onClose={() => setPaying(false)} onSaved={reload} /> : null}
    </div>
  );
}
