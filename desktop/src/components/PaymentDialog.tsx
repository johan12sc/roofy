// Encaisser un loyer : choisir la location, le mois et le montant.
// Après l'enregistrement, on propose tout de suite d'envoyer le reçu par WhatsApp.
import { useMemo, useState } from "react";
import { MODES, createPayment, fetchMonth } from "../api";
import type { Mode, MonthLine, Payment } from "../api";
import { fcfa, monthLabel, todayIso } from "../format";
import { Field, FormBody, Modal, MoneyInput, useLoad } from "./ui";
import ReceiptActions from "./ReceiptActions";

export default function PaymentDialog({
  periode: initialPeriode,
  leaseId,
  onClose,
  onSaved,
}: {
  periode: string;
  leaseId?: number;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [periode, setPeriode] = useState(initialPeriode);
  const [lease, setLease] = useState<number | "">(leaseId ?? "");
  const [montant, setMontant] = useState("");
  const [touched, setTouched] = useState(false);
  const [date, setDate] = useState(todayIso());
  const [mode, setMode] = useState<Mode>("especes");
  const [note, setNote] = useState("");
  const [saved, setSaved] = useState<Payment | null>(null);

  const month = useLoad(() => fetchMonth(periode), [periode]);
  const lines = month.data?.lignes ?? [];
  const line: MonthLine | undefined = useMemo(() => lines.find((l) => l.lease_id === lease), [lines, lease]);
  // Par défaut, on propose de payer ce qui reste pour ce mois
  const suggested = line ? String(line.reste || line.loyer || "") : "";
  const amount = touched ? montant : suggested;

  if (saved) {
    return (
      <Modal title="Paiement enregistré" onClose={onClose}>
        <div className="modal-body">
          <div className="receipt-done">
            <p className="receipt-amount">{fcfa(saved.montant)}</p>
            <p>
              {saved.tenant_nom} · {saved.logement} · loyer de {monthLabel(saved.periode)}
            </p>
            <p className="muted">Reçu n° {saved.numero_recu}</p>
            {saved.reste_du_mois > 0 ? (
              <p className="note-amber">Reste à payer pour ce mois : {fcfa(saved.reste_du_mois)}</p>
            ) : (
              <p className="note-green">Le mois est entièrement payé.</p>
            )}
          </div>
          <ReceiptActions payment={saved} big />
          <div className="form-actions">
            <button className="btn btn-ghost" onClick={onClose}>
              Fermer
            </button>
          </div>
        </div>
      </Modal>
    );
  }

  return (
    <Modal title="Encaisser un loyer" onClose={onClose}>
      <FormBody
        submitLabel="Enregistrer et créer le reçu"
        onCancel={onClose}
        onSubmit={async () => {
          if (!lease) throw new Error("Choisissez le locataire.");
          const value = Number(amount);
          if (!value) throw new Error("Indiquez le montant reçu.");
          const p = await createPayment({
            lease_id: lease,
            periode,
            montant: value,
            date_paiement: date,
            mode,
            note: note.trim() || null,
          });
          setSaved(p);
          onSaved();
        }}
      >
        <Field label="Mois payé">
          <input type="month" className="input" value={periode} onChange={(e) => e.target.value && setPeriode(e.target.value)} />
        </Field>
        <Field label="Date du paiement">
          <input type="date" className="input" value={date} max={todayIso()} onChange={(e) => setDate(e.target.value)} />
        </Field>
        <Field label="Locataire" wide>
          <select
            className="input"
            value={lease}
            onChange={(e) => {
              setLease(e.target.value ? Number(e.target.value) : "");
              setTouched(false);
            }}
          >
            <option value="">{month.loading ? "Chargement…" : "Choisir…"}</option>
            {lines.map((l) => (
              <option key={l.lease_id} value={l.lease_id}>
                {l.tenant_nom} · {l.building_nom} {l.logement}
                {l.statut === "paye" ? " (déjà payé)" : l.statut === "avance" ? " (couvert par l'avance)" : ` (reste ${fcfa(l.reste)})`}
              </option>
            ))}
          </select>
        </Field>
        {!month.loading && lines.length === 0 ? (
          <p className="field-wide muted">Aucune location en cours pour {monthLabel(periode)}.</p>
        ) : null}
        {line ? (
          <p className="field-wide lease-hint">
            Loyer {fcfa(line.loyer)} · déjà versé {fcfa(line.paye)}
            {line.arrieres > 0 ? <strong> · arriérés des mois précédents : {fcfa(line.arrieres)}</strong> : null}
          </p>
        ) : null}
        <Field label="Montant reçu" hint={line && line.reste > 0 && Number(amount) < line.reste ? "paiement partiel" : undefined} wide>
          <MoneyInput
            value={amount}
            onChange={(v) => {
              setTouched(true);
              setMontant(v);
            }}
          />
        </Field>
        <Field label="Mode de paiement" wide>
          <div className="segmented" role="radiogroup">
            {(Object.keys(MODES) as Mode[]).map((m) => (
              <button type="button" key={m} role="radio" aria-checked={mode === m} className={mode === m ? "on" : ""} onClick={() => setMode(m)}>
                {MODES[m]}
              </button>
            ))}
          </div>
        </Field>
        <Field label="Note" hint="facultatif, imprimée sur le reçu" wide>
          <input className="input" maxLength={255} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
      </FormBody>
    </Modal>
  );
}
